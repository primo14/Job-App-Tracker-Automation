import json

import requests

from . import config



def _headers():
    # Built per request rather than at import, so a missing key gives a clear message instead of a crash
    return {
        "Authorization": f"Bearer {config.NOTION_API_KEY}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28",
    }


class NotionError(RuntimeError):
    pass


def _check(response):
    """Returns the response's JSON, or raises NotionError with Notion's own explanation."""
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code != 200:
        message = data.get("message") or response.text or f"HTTP {response.status_code}"
        raise NotionError(f"Notion rejected the request ({response.status_code}): {message}")
    return data


def get_pages(num_pages=None):
    url = f"https://api.notion.com/v1/databases/{config.DATABASE_ID}/query"
    get_all = num_pages is None
    page_size = 100 if get_all else num_pages
    payload = {"page_size": page_size}
    data = _check(requests.post(url, json=payload, headers=_headers()))
    results = data["results"]
    while data["has_more"] and get_all:
        payload = {"page_size": page_size, "start_cursor": data["next_cursor"]}
        data = _check(requests.post(url, json=payload, headers=_headers()))
        results.extend(data["results"])
    return results


def find_by_url(*urls):
    """Pages whose Application Link equals any of the given URLs (e.g. as typed, and without tracking parameters)."""
    query_url = f"https://api.notion.com/v1/databases/{config.DATABASE_ID}/query"
    filters = [{"property": "Application Link", "url": {"equals": url}} for url in dict.fromkeys(urls)]
    payload = {"filter": filters[0] if len(filters) == 1 else {"or": filters}}
    return _check(requests.post(query_url, json=payload, headers=_headers())).get("results", [])


def _extract_title(prop):
    items = prop.get("title") or []
    return items[0]["plain_text"] if items else ""


def _extract_rich_text(prop):
    items = prop.get("rich_text") or []
    return items[0]["plain_text"] if items else ""


def _extract_status(prop):
    status = prop.get("status")
    return status["name"] if status else ""


def _extract_select(prop):
    select = prop.get("select")
    return select["name"] if select else ""


def _extract_date(prop):
    date = prop.get("date")
    return date["start"] if date else None


def parse_page(page):
    props = page.get("properties", {})
    return {
        "role": _extract_title(props.get("Role Name", {})),
        "company_name": _extract_rich_text(props.get("Company", {})),
        "status": _extract_status(props.get("Status", {})),
        "priority": _extract_status(props.get("Priority", {})),
        "date": _extract_date(props.get("Sent Date", {})),
        "application-link": props.get("Application Link", {}).get("url"),
        "job-site": _extract_select(props.get("Job site", {})),
    }


def build_properties(row):
    data = {
        "Role Name": {"title": [{"text": {"content": row["role"]}}]},
        "Company": {"type": "rich_text", "rich_text": [{"text": {"content": row["company_name"]}}]},
        "Status": {"type": "status", "status": {"name": row["status"]}},
        "Sent Date": {"type": "date", "date": {"start": row.get("date")}},
        "Priority": {"type": "status", "status": {"name": row["priority"]}},
        "Type": {"type": "multi_select", "multi_select": [{"name": row["type"]}]},
        "Application Link": {"type": "url", "url": row["application-link"]},
        "Location": {"type": "rich_text", "rich_text": [{"text": {"content": row["location"]}}]},
        "Job site": {"type": "select", "select": {"name": row["job-site"]}},
        "Notes": {"type": "rich_text", "rich_text": [{"text": {"content": row["notes"]}}]},
    }
    if data["Status"]["status"]["name"] == "Not started" or data["Status"]["status"]["name"] == "In progress":
        data.pop("Sent Date", None)
        row.pop("date", None)
    # Leave unknown values empty in Notion rather than sending blanks
    if not row.get("type"):
        data.pop("Type")
    if not row.get("job-site"):
        data.pop("Job site")
    return data


def create_page(row):
    properties = build_properties(row)
    print(json.dumps(row, indent=2))
    url = "https://api.notion.com/v1/pages"
    payload = {"parent": {"database_id": config.DATABASE_ID}, "properties": properties}
    page = _check(requests.post(url, json=payload, headers=_headers()))
    print("Page added successfully!")
    return page


def update_status(page_id, status, sent_date=None):
    """Changes an existing application's status, and its Sent Date if given."""
    properties = {"Status": {"type": "status", "status": {"name": status}}}
    if sent_date:
        properties["Sent Date"] = {"type": "date", "date": {"start": sent_date}}
    url = f"https://api.notion.com/v1/pages/{page_id}"
    return _check(requests.patch(url, json={"properties": properties}, headers=_headers()))
