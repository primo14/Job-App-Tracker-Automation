import io
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from job_tracker import native_host, tracker
from job_tracker.ai_extractor import JobRow

ROOT = Path(__file__).resolve().parent.parent
EXTENSION_ID = "abcdefghijklmnopabcdefghijklmnop"


def _frame(message):
    data = json.dumps(message).encode()
    return struct.pack("<I", len(data)) + data


def _unframe(data):
    (length,) = struct.unpack("<I", data[:4])
    return json.loads(data[4:4 + length])


def test_message_round_trip():
    stream = io.BytesIO()
    native_host.write_message(stream, {"ok": True, "text": "café"})
    stream.seek(0)
    assert native_host.read_message(stream) == {"ok": True, "text": "café"}


def test_host_process_answers_ping_like_the_browser_expects():
    # Run as a separate program, the way the browser starts it, with settings from the environment
    env = {**os.environ, "Notion_API_KEY": "k", "Database_Id": "d", "OPENAI_API_KEY": "o"}
    done = subprocess.run([sys.executable, "-m", "job_tracker.native_host"], input=_frame({"action": "ping"}),
                          capture_output=True, cwd="/", env={**env, "PYTHONPATH": str(ROOT)}, timeout=60)
    assert _unframe(done.stdout) == {"ok": True, "missing": []}


def test_host_reply_is_not_corrupted_by_tracker_output(capsys):
    # create_page prints; that must not end up in the reply stream
    with patch("job_tracker.native_host.read_message", return_value={"action": "track", "url": "https://x.com/j", "text": "t"}), \
         patch("job_tracker.tracker.track_from_browser", side_effect=lambda *a: print("Page added!") or {"result": "added"}), \
         patch("sys.stdout", new=io.TextIOWrapper(io.BytesIO())) as fake_stdout:
        native_host.main()
        fake_stdout.flush()
        raw = fake_stdout.buffer.getvalue()
    assert _unframe(raw) == {"ok": True, "result": "added"}


def test_ping_reports_missing_settings(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    assert native_host.handle({"action": "ping"}) == {"ok": False, "missing": ["OPENAI_API_KEY"]}


def test_track_needs_a_web_address():
    assert native_host.handle({"action": "track", "url": "chrome://newtab", "text": ""}) == {
        "ok": False, "error": "This page has no web address to track."}


def test_track_errors_are_readable():
    with patch("job_tracker.tracker.track_from_browser", side_effect=ValueError("Couldn't read the job details from this page.")):
        reply = native_host.handle({"action": "track", "url": "https://x.com/j", "text": "t"})
    assert reply == {"ok": False, "error": "Couldn't read the job details from this page."}


def test_unexpected_errors_still_get_a_reply():
    with patch("job_tracker.native_host.read_message", side_effect=RuntimeError("boom")), \
         patch("sys.stdout", new=io.TextIOWrapper(io.BytesIO())) as fake_stdout:
        native_host.main()
        fake_stdout.flush()
        assert _unframe(fake_stdout.buffer.getvalue()) == {"ok": False, "error": "Tracker error: boom"}


# ---- track_from_browser ----

def _existing_page(status):
    return {"id": "page-1", "url": "https://notion.so/page-1", "properties": {
        "Role Name": {"title": [{"plain_text": "Engineer"}]}, "Company": {"rich_text": [{"plain_text": "Acme"}]},
        "Status": {"status": {"name": status}}}}


@patch("job_tracker.tracker.ai_extractor")
@patch("job_tracker.tracker.scraper")
@patch("job_tracker.tracker.notion_client.create_page", return_value={"url": "https://notion.so/new"})
@patch("job_tracker.tracker.notion_client.find_by_url", return_value=[])
def test_track_adds_new_job_from_page_text_without_selenium(_find, create, scraper, ai):
    ai.extract_job_details.return_value = JobRow(role="Engineer", company_name="Acme", type="Full-time", location="NYC")

    result = tracker.track_from_browser("https://jobs.gem.com/acme/1?jr_id=9", "Engineer at Acme ...", "In progress")

    scraper.get_page_text.assert_not_called()
    ai.extract_job_details.assert_called_once_with("Engineer at Acme ...")
    row = create.call_args.args[0]
    assert row["status"] == "In progress" and row["application-link"] == "https://jobs.gem.com/acme/1"
    assert result == {"result": "added", "role": "Engineer", "company": "Acme", "status": "In progress",
                      "notionUrl": "https://notion.so/new"}


@patch("job_tracker.tracker.notion_client.update_status")
@patch("job_tracker.tracker.notion_client.find_by_url", return_value=[_existing_page("In progress")])
def test_track_as_applied_moves_in_progress_job_forward(_find, update):
    result = tracker.track_from_browser("https://x.com/j", "text", "Applied")

    assert update.call_args.args[:2] == ("page-1", "Applied")
    assert result["result"] == "updated" and result["status"] == "Applied"


@pytest.mark.parametrize("current, status", [("Interviewing Stage", "Applied"), ("Applied", "In progress"),
                                             ("In progress", "In progress")])
@patch("job_tracker.tracker.notion_client.update_status")
@patch("job_tracker.tracker.notion_client.find_by_url")
def test_track_leaves_other_existing_jobs_alone(find, update, current, status):
    find.return_value = [_existing_page(current)]

    result = tracker.track_from_browser("https://x.com/j", "text", status)

    update.assert_not_called()
    assert result == {"result": "duplicate", "role": "Engineer", "company": "Acme", "status": current,
                      "notionUrl": "https://notion.so/page-1"}


# ---- Registering with browsers ----

def test_connect_browsers_writes_host_manifest(tmp_path):
    written = native_host.connect_browsers(EXTENSION_ID, folders={"Brave Beta": tmp_path})

    assert written == [("Brave Beta", tmp_path / "NativeMessagingHosts" / "com.jobtracker.native.json")]
    manifest = json.loads(written[0][1].read_text())
    assert manifest["name"] == "com.jobtracker.native"
    assert manifest["type"] == "stdio"
    assert manifest["allowed_origins"] == [f"chrome-extension://{EXTENSION_ID}/"]
    assert Path(manifest["path"]).name == "job-tracker-host"


def test_connect_browsers_rejects_bad_id(tmp_path):
    with pytest.raises(ValueError, match="isn't an extension ID"):
        native_host.connect_browsers("not-an-id", folders={"Chrome": tmp_path})
