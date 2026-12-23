from unittest.mock import patch

import pytest

from job_tracker import scraper


@patch("job_tracker.scraper.webdriver.Chrome")
def test_runs_headless_and_quits(mock_chrome):
    driver = mock_chrome.return_value
    driver.page_source = "<html><body><h1>Engineer</h1><p>Acme</p></body></html>"

    assert scraper.get_page_text("https://example.com/job") == "Engineer Acme"

    options = mock_chrome.call_args.kwargs["options"]
    assert "--headless=new" in options.arguments
    assert not any(arg.startswith("--remote-debugging-port") for arg in options.arguments)
    driver.quit.assert_called_once()


@patch("job_tracker.scraper.webdriver.Chrome")
def test_quits_even_when_page_fails(mock_chrome):
    driver = mock_chrome.return_value
    driver.get.side_effect = RuntimeError("timed out")

    with pytest.raises(RuntimeError):
        scraper.get_page_text("https://example.com/job")
    driver.quit.assert_called_once()
