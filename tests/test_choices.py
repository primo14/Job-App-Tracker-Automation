import pytest

from job_tracker import choices


@pytest.mark.parametrize("value, expected", [
    ("full time", "Full-time"), ("FULL-TIME", "Full-time"), ("parttime", "Part-time"),
    ("internship", "Internship"), ("Freelance", None),
])
def test_match_choice(value, expected):
    assert choices.match_choice(value, choices.TYPES) == expected


def test_require_choice_message_lists_options():
    with pytest.raises(choices.InvalidChoice, match="Priority 'Urgent' isn't one of: High, Normal, Low"):
        choices.require_choice("Urgent", choices.PRIORITIES, "Priority")


@pytest.mark.parametrize("url, expected", [
    ("https://www.indeed.com/viewjob?jk=1", "Indeed"),
    ("https://newgrad-jobs.com/jobs/2", "NewGrad-jobs"),
    ("https://app.otta.com/jobs/3", "Otta"),
    ("https://app.joinhandshake.com/jobs/4", "Handshake"),
    ("https://www.google.com/search?q=engineer&ibp=htl;jobs", "Google Jobs"),
    ("https://www.google.com/about/careers/applications/jobs/results/5", None),
    ("https://boards.greenhouse.io/acme/jobs/6", None),
    ("https://notindeed.com/job", None),
])
def test_guess_job_site(url, expected):
    assert choices.guess_job_site(url) == expected


@pytest.mark.parametrize("url, expected", [
    ("https://jobs.gem.com/acme/abc?jr_id=6a74", "https://jobs.gem.com/acme/abc"),
    ("https://Example.com/job/1/?utm_source=li&utm_medium=x#apply", "https://example.com/job/1"),
    ("https://boards.greenhouse.io/acme?gh_jid=123&gh_src=abc", "https://boards.greenhouse.io/acme?gh_jid=123"),
    ("https://jobs.lever.co/acme/xyz?lever-source=LinkedIn", "https://jobs.lever.co/acme/xyz"),
    ("https://www.indeed.com/viewjob?jk=abc", "https://www.indeed.com/viewjob?jk=abc"),
    ("https://acme.wd5.myworkdayjobs.com/en-US/careers/job/NYC/Engineer_R123/apply/applyManually",
     "https://acme.wd5.myworkdayjobs.com/en-US/careers/job/NYC/Engineer_R123"),
    ("https://jobs.lever.co/acme/1234-abcd/apply?lever-source=LinkedIn", "https://jobs.lever.co/acme/1234-abcd"),
    ("https://jobs.ashbyhq.com/acme/5678/application", "https://jobs.ashbyhq.com/acme/5678"),
    ("https://example.com/careers/applying-tips", "https://example.com/careers/applying-tips"),
])
def test_normalize_url(url, expected):
    assert choices.normalize_url(url) == expected
