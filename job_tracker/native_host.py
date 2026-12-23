"""Lets the Job App Autofill browser extension add jobs to the tracker.

The browser starts this program (`job-tracker-host`, installed by `pip install -e .`) whenever the
extension sends a message, using Chrome's "native messaging": one JSON message in on stdin, one
reply out on stdout, each prefixed with its length. `add-job --connect-browser` registers it.

Messages:
  {"action": "ping"}                                          -> {"ok": true, "missing": [...]}
  {"action": "track", "url": ..., "text": ..., "status": ...} -> {"ok": true, "result": "added", ...}
Errors come back as {"ok": false, "error": "..."}.
"""
import contextlib
import json
import platform
import re
import struct
import sys
from pathlib import Path

HOST_NAME = "com.jobtracker.native"
HOST_COMMAND = "job-tracker-host"
REQUIRED_SETTINGS = ["Notion_API_KEY", "Database_Id", "OPENAI_API_KEY"]
MAX_TEXT_CHARS = 200_000  # the extension trims page text well below this; this only guards against bad input

# Where each browser looks for native messaging hosts, per user. Only folders of installed browsers are used.
_MAC = Path.home() / "Library" / "Application Support"
_LINUX = Path.home() / ".config"
BROWSER_FOLDERS = {
    "Darwin": {
        "Google Chrome": _MAC / "Google" / "Chrome",
        "Google Chrome Beta": _MAC / "Google" / "Chrome Beta",
        "Chromium": _MAC / "Chromium",
        "Brave": _MAC / "BraveSoftware" / "Brave-Browser",
        "Brave Beta": _MAC / "BraveSoftware" / "Brave-Browser-Beta",
        "Microsoft Edge": _MAC / "Microsoft Edge",
    },
    "Linux": {
        "Google Chrome": _LINUX / "google-chrome",
        "Google Chrome Beta": _LINUX / "google-chrome-beta",
        "Chromium": _LINUX / "chromium",
        "Brave": _LINUX / "BraveSoftware" / "Brave-Browser",
        "Brave Beta": _LINUX / "BraveSoftware" / "Brave-Browser-Beta",
        "Microsoft Edge": _LINUX / "microsoft-edge",
    },
}


# ---- Messages ----

def read_message(stream):
    header = stream.read(4)
    if len(header) < 4:
        return None
    (length,) = struct.unpack("<I", header)
    return json.loads(stream.read(length).decode("utf-8"))


def write_message(stream, message):
    data = json.dumps(message).encode("utf-8")
    stream.write(struct.pack("<I", len(data)) + data)
    stream.flush()


def handle(message):
    from . import config

    action = (message or {}).get("action")
    missing = config.missing_settings(*REQUIRED_SETTINGS)
    if action == "ping":
        return {"ok": not missing, "missing": missing}
    if action != "track":
        return {"ok": False, "error": f"Unknown action: {action!r}"}
    if missing:
        return {"ok": False, "error": f"The tracker's .env file is missing {', '.join(missing)}."}

    url = str(message.get("url") or "")
    if not url.startswith(("http://", "https://")):
        return {"ok": False, "error": "This page has no web address to track."}
    text = str(message.get("text") or "")[:MAX_TEXT_CHARS]

    from . import choices, notion_client, tracker
    try:
        return {"ok": True, **tracker.track_from_browser(url, text, message.get("status") or "Applied")}
    except (choices.InvalidChoice, notion_client.NotionError, ValueError) as err:
        return {"ok": False, "error": str(err)}


def main():
    stdout = sys.stdout.buffer
    # stdout carries the reply, so anything the tracker prints goes to stderr (the browser's log) instead
    with contextlib.redirect_stdout(sys.stderr):
        try:
            reply = handle(read_message(sys.stdin.buffer))
        except Exception as err:  # always answer, so the extension shows the problem instead of hanging
            reply = {"ok": False, "error": f"Tracker error: {err}"}
    write_message(stdout, reply)
    return 0


# ---- Registering with browsers ----

def host_manifest(extension_id, command_path):
    return {
        "name": HOST_NAME,
        "description": "Job App Tracker: adds jobs from the Job App Autofill extension to Notion",
        "path": str(command_path),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{extension_id}/"],
    }


def host_command_path():
    """The `job-tracker-host` program next to this Python, i.e. in the project's virtual environment."""
    return Path(sys.executable).parent / HOST_COMMAND


def connect_browsers(extension_id, folders=None):
    """Registers the host for the extension in every installed browser. Returns [(browser, manifest path)]."""
    if not re.fullmatch(r"[a-p]{32}", extension_id or ""):
        raise ValueError(f"'{extension_id}' isn't an extension ID. Copy it from the extension's popup "
                         "(32 letters, a to p).")
    command = host_command_path()
    if not command.exists():
        raise ValueError(f"{command} doesn't exist. Run `pip install -e .` in the tracker folder first.")
    if folders is None:
        folders = {name: path for name, path in BROWSER_FOLDERS.get(platform.system(), {}).items() if path.is_dir()}
        if not folders:
            raise ValueError("No supported browser (Chrome, Chromium, Brave or Edge) was found for this user.")

    written = []
    for browser, folder in folders.items():
        target = Path(folder) / "NativeMessagingHosts" / f"{HOST_NAME}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(host_manifest(extension_id, command), indent=2) + "\n")
        written.append((browser, target))
    return written


if __name__ == "__main__":
    sys.exit(main())
