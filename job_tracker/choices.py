"""Allowed values for the Notion database's option properties, and helpers to check them.

These match the Notion template. If you rename or add options in your database, update them here.
"""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

STATUSES = ["Not started", "Applied", "In progress", "Responded", "Rejected", "Dropped", "Interviewing Stage"]
PRIORITIES = ["High", "Normal", "Low"]
TYPES = ["Internship", "Contract", "Part-time", "Full-time"]
JOB_SITES = ["Indeed", "NewGrad-jobs", "Otta", "Handshake", "Google Jobs"]

# Job site guessed from the application URL's host, when -j isn't given
JOB_SITE_HOSTS = {
    "indeed.com": "Indeed",
    "newgrad-jobs.com": "NewGrad-jobs",
    "otta.com": "Otta",
    "joinhandshake.com": "Handshake",
}

# Query parameters that only track where a click came from. Removing them means the same job
# reached from two places is recognized as one application. Parameters that identify the job
# (e.g. Greenhouse's gh_jid) are kept.
TRACKING_PARAMS = re.compile(
    r"^(utm_.*|gclid|fbclid|msclkid|mc_cid|mc_eid|ref|referrer|refid|src|source|trk|trackingid|"
    r"gh_src|lever-source|lever-origin|jr_id)$",
    re.IGNORECASE,
)


class InvalidChoice(ValueError):
    pass


def _simplify(text):
    return re.sub(r"[\s_-]+", "", str(text)).lower()


def match_choice(value, choices):
    """The option from `choices` matching `value`, ignoring case, spaces and hyphens ("full time" -> "Full-time")."""
    wanted = _simplify(value)
    return next((choice for choice in choices if _simplify(choice) == wanted), None)


def require_choice(value, choices, field):
    """Like match_choice, but raises InvalidChoice with a readable message when nothing matches."""
    choice = match_choice(value, choices)
    if choice is None:
        raise InvalidChoice(f"{field} '{value}' isn't one of: {', '.join(choices)}")
    return choice


def guess_job_site(url):
    host = (urlsplit(url).hostname or "").lower()
    for domain, site in JOB_SITE_HOSTS.items():
        if host == domain or host.endswith("." + domain):
            return site
    # Google's job search results, not Google's own careers site
    if (host == "google.com" or host.endswith(".google.com")) and "jobs" in urlsplit(url).query:
        return "Google Jobs"
    return None


def normalize_url(url):
    """The URL without tracking parameters, fragment or trailing slash, with a lowercase scheme and host.

    The application form's own page (".../apply" on Workday and Lever, ".../application" on Ashby)
    becomes the job's page, so filling the form and tracking the posting count as one application.
    """
    parts = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not TRACKING_PARAMS.match(k)])
    path = re.sub(r"/(apply|application)(/.*)?$", "", parts.path.rstrip("/"), flags=re.IGNORECASE)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, query, ""))
