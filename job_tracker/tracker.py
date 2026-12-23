from collections import Counter
from datetime import datetime, timezone

from . import ai_extractor, choices, notion_client, scraper

# Starting values for a new row. Role, company, type and location come from the job page;
# job site comes from -j or the URL, and is left unset if neither says.
DEFAULT_ROW = {
    "role": "",
    "company_name": "",
    "priority": "Normal",
    "type": "",
    "application-link": "",
    "location": "",
    "job-site": None,
    "notes": "",
    "status": "Applied",
}

STALE_AFTER_DAYS_DEFAULT = 14


def build_row(url, properties, text=None):
    """A Notion row for the job at `url`. Reads the page with Selenium unless its text is given
    (the browser extension sends the text of the page you're on)."""
    row = dict(DEFAULT_ROW)
    row["date"] = datetime.now().astimezone(timezone.utc).isoformat()
    row["application-link"] = choices.normalize_url(url)

    if text is None:
        text = scraper.get_page_text(url)
    if text == "Access Denied":
        return None

    ai_query_response = ai_extractor.extract_job_details(text)
    if ai_query_response is None:
        print("No response from AI. Run script again.")
        return None

    row["role"] = ai_query_response.role
    # The AI may write "Full time" or "full-time"; anything that isn't a known type is left unset
    row["type"] = choices.match_choice(ai_query_response.type, choices.TYPES) or ""
    row["location"] = ai_query_response.location
    row["company_name"] = ai_query_response.company_name
    row["job-site"] = choices.guess_job_site(url)

    for part in properties:
        # Split on the first colon only, so values like "notes:call at 3:00pm" are kept whole
        key, sep, value = part.partition(":")
        if sep and key in row and value != "":
            row[key] = value

    validate_row(row)
    return row


def validate_row(row):
    """Checks option values against the Notion database's options, fixing case and spacing.

    Raises choices.InvalidChoice for a status, priority or type Notion would reject. Job sites
    not in the list are allowed (Notion adds them as new options) but known ones get their exact spelling.
    """
    row["status"] = choices.require_choice(row["status"], choices.STATUSES, "Status")
    row["priority"] = choices.require_choice(row["priority"], choices.PRIORITIES, "Priority")
    if row["type"]:
        row["type"] = choices.require_choice(row["type"], choices.TYPES, "Type")
    if row["job-site"]:
        row["job-site"] = choices.match_choice(row["job-site"], choices.JOB_SITES) or row["job-site"]


def add_application(url, properties):
    if url == "":
        return
    existing = notion_client.find_by_url(url, choices.normalize_url(url))
    if existing:
        print(f"Skipping — {len(existing)} existing application(s) already tracked for this URL.")
        return
    row = build_row(url, properties)
    if row is None:
        return
    notion_client.create_page(row)


# Statuses that mean "not sent yet": tracking the job as Applied moves it forward from these
NOT_YET_APPLIED = {"Not started", "In progress"}


def track_from_browser(url, text, status="Applied"):
    """Adds the job the browser extension is showing, or reports that it's already tracked.

    Returns a dict for the extension: result is "added", "updated" (an existing "In progress" job
    moved to Applied) or "duplicate", plus the role, company, status and Notion page link.
    """
    status = choices.require_choice(status, choices.STATUSES, "Status")
    existing = notion_client.find_by_url(url, choices.normalize_url(url))
    if existing:
        page = existing[0]
        current = notion_client.parse_page(page)
        result = {"role": current["role"], "company": current["company_name"], "status": current["status"],
                  "notionUrl": page.get("url")}
        if status == "Applied" and current["status"] in NOT_YET_APPLIED:
            notion_client.update_status(page["id"], "Applied", datetime.now(timezone.utc).isoformat())
            return {**result, "result": "updated", "status": "Applied"}
        return {**result, "result": "duplicate"}

    row = build_row(url, [f"status:{status}"], text=text)
    if row is None:
        raise ValueError("Couldn't read the job details from this page.")
    page = notion_client.create_page(row)
    return {"result": "added", "role": row["role"], "company": row["company_name"], "status": row["status"],
            "notionUrl": (page or {}).get("url")}


def _is_stale(application, stale_after_days):
    if application["status"] != "Applied" or not application["date"]:
        return False
    sent = datetime.fromisoformat(application["date"])
    if sent.tzinfo is None:
        sent = sent.replace(tzinfo=timezone.utc)
    age_days = (datetime.now(timezone.utc) - sent).days
    return age_days >= stale_after_days


def summarize_applications(stale_after_days=STALE_AFTER_DAYS_DEFAULT):
    applications = [notion_client.parse_page(page) for page in notion_client.get_pages()]

    print(f"Total applications: {len(applications)}")
    status_counts = Counter(application["status"] or "(no status)" for application in applications)
    for status, count in status_counts.most_common():
        print(f"  {status}: {count}")

    stale = [application for application in applications if _is_stale(application, stale_after_days)]
    if stale:
        print(f"\nApplied {stale_after_days}+ days ago with no status update ({len(stale)}):")
        for application in stale:
            print(f"  - {application['company_name']} — {application['role']} ({application['application-link']})")

    return applications
