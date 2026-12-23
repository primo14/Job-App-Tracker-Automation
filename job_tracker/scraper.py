from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from . import config


def get_page_text(url):
    options = Options()
    # Selenium 4.10+ ignores `options.headless = True`, so the flag is passed to the browser directly
    options.add_argument("--headless=new")
    if config.BROWSER_PATH:
        options.binary_location = config.BROWSER_PATH
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")

    # Selenium finds or downloads the ChromeDriver matching the browser above (Chrome, Chromium or Brave).
    # webdriver-manager, used before, only recognizes Google Chrome and fell back to an old driver otherwise.
    driver = webdriver.Chrome(options=options)
    try:
        driver.get(url)
        soup = BeautifulSoup(driver.page_source, "html.parser")
    finally:
        # quit() (not close()) also ends the ChromeDriver process, so none are left running
        driver.quit()
    return soup.get_text(separator=" ", strip=True)
