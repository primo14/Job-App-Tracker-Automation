"""The `add-job` command (installed by `pip install -e .`), also run by `python3 main.py`."""
import argparse
import sys

from . import choices, config

# Flag -> row key, for the optional details of a new application
DETAIL_FLAGS = [
    ("-s", "--status", "status", f"Status. One of: {', '.join(choices.STATUSES)}. Default: Applied."),
    ("-r", "--role", "role", "Role name (normally read from the job page)."),
    ("-l", "--location", "location", "Location (normally read from the job page)."),
    ("-p", "--priority", "priority", f"Priority. One of: {', '.join(choices.PRIORITIES)}. Default: Normal."),
    ("-t", "--type", "type", f"Job type. One of: {', '.join(choices.TYPES)} (normally read from the job page)."),
    ("-j", "--job-site", "job-site", f"Where you found the job, e.g. {', '.join(choices.JOB_SITES)} (guessed from the URL when possible)."),
    ("-n", "--notes", "notes", "Notes."),
]


def build_parser():
    parser = argparse.ArgumentParser(
        prog="add-job",
        description="Add a job application to your Notion tracker, or summarize the tracker.",
        epilog='Example: add-job https://jobs.example.com/123 -s Applied -p High -n "Referred by Sam"',
    )
    parser.add_argument("url", nargs="?", default="", help="The application link")
    parser.add_argument("properties", nargs="*", help=argparse.SUPPRESS)  # old "PropName:PropValue" form
    parser.add_argument("-a", "--add", dest="add_url", metavar="URL", help="The application link (same as giving it directly)")
    for short, long, key, help_text in DETAIL_FLAGS:
        parser.add_argument(short, long, dest=key.replace("-", "_"), metavar=key.upper().replace("-", "_"), help=help_text)
    parser.add_argument("--list", action="store_true", help="Print a summary of tracked applications instead of adding one")
    parser.add_argument("--stale-after", type=int, default=14, metavar="DAYS",
                        help="With --list, flag 'Applied' applications with no update after this many days (default: 14)")
    parser.add_argument("--connect-browser", metavar="EXTENSION_ID",
                        help="Let the Job App Autofill extension add jobs (the popup shows this command with its ID)")
    return parser


def connect_browser(extension_id):
    from .native_host import connect_browsers

    try:
        written = connect_browsers(extension_id)
    except ValueError as err:
        return _fail(str(err))
    for browser, path in written:
        print(f"Connected {browser} ({path})")
    print("Reopen the extension's popup to start tracking jobs from the browser.")
    return 0


def _fail(message):
    print(f"add-job: {message}", file=sys.stderr)
    return 1


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    url = args.add_url or args.url

    if args.connect_browser:
        return connect_browser(args.connect_browser)
    if not args.list and not url:
        parser.print_help()
        return 1
    if url and not url.startswith(("http://", "https://")):
        return _fail(f"'{url}' doesn't look like a link. It should start with https://")

    needed = ["Notion_API_KEY", "Database_Id"] + ([] if args.list else ["OPENAI_API_KEY"])
    missing = config.missing_settings(*needed)
    if missing:
        return _fail(f"missing {', '.join(missing)} in the .env file (see .env.example)")

    # Imported here so the checks above run before any API client is set up
    from .notion_client import NotionError
    from .tracker import add_application, summarize_applications

    try:
        if args.list:
            summarize_applications(stale_after_days=args.stale_after)
            return 0
        properties = list(args.properties)
        for _, _, key, _ in DETAIL_FLAGS:
            value = getattr(args, key.replace("-", "_"))
            if value:
                properties.append(f"{key}:{value}")
        add_application(url, properties)
        return 0
    except (choices.InvalidChoice, NotionError) as err:
        return _fail(str(err))


if __name__ == "__main__":
    sys.exit(main())
