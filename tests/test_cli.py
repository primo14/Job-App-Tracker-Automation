from unittest.mock import patch

from job_tracker import cli


@patch("job_tracker.tracker.add_application")
def test_flags_become_properties(mock_add):
    code = cli.main(["https://example.com/job/1", "-s", "Interviewing Stage", "-p", "High", "-n", "call at 3:00pm"])

    assert code == 0
    mock_add.assert_called_once_with(
        "https://example.com/job/1", ["status:Interviewing Stage", "priority:High", "notes:call at 3:00pm"])


@patch("job_tracker.tracker.add_application")
def test_old_dash_a_form_still_works(mock_add):
    assert cli.main(["-a", "https://example.com/job/1", "-j", "Indeed"]) == 0
    mock_add.assert_called_once_with("https://example.com/job/1", ["job-site:Indeed"])


@patch("job_tracker.tracker.add_application")
def test_old_property_form_still_works(mock_add):
    assert cli.main(["https://example.com/job/1", "status:Applied", "notes:"]) == 0
    mock_add.assert_called_once_with("https://example.com/job/1", ["status:Applied", "notes:"])


@patch("job_tracker.tracker.summarize_applications")
def test_list(mock_summary):
    assert cli.main(["--list", "--stale-after", "7"]) == 0
    mock_summary.assert_called_once_with(stale_after_days=7)


def test_no_url_shows_help_and_fails(capsys):
    assert cli.main([]) == 1
    assert "usage: add-job" in capsys.readouterr().out


def test_rejects_non_link(capsys):
    assert cli.main(["example.com/job"]) == 1
    assert "doesn't look like a link" in capsys.readouterr().err


def test_missing_settings_are_named(capsys, monkeypatch):
    monkeypatch.setattr("job_tracker.config.NOTION_API_KEY", None)
    monkeypatch.delenv("OPENAI_API_KEY")
    assert cli.main(["https://example.com/job/1"]) == 1
    assert "missing Notion_API_KEY, OPENAI_API_KEY in the .env file" in capsys.readouterr().err


def test_list_does_not_need_openai_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    with patch("job_tracker.tracker.summarize_applications"):
        assert cli.main(["--list"]) == 0


@patch("job_tracker.tracker.add_application")
def test_invalid_option_is_a_readable_error(mock_add, capsys):
    from job_tracker.choices import InvalidChoice
    mock_add.side_effect = InvalidChoice("Status 'Applyed' isn't one of: Applied")
    assert cli.main(["https://example.com/job/1", "-s", "Applyed"]) == 1
    assert "add-job: Status 'Applyed' isn't one of: Applied" in capsys.readouterr().err
