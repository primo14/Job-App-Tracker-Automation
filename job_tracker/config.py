import os
from pathlib import Path

from dotenv import load_dotenv

# The project's .env, wherever the tracker is run from (the browser starts it from another folder)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

NOTION_API_KEY = os.getenv("Notion_API_KEY")
DATABASE_ID = os.getenv("Database_Id")
# Optional: only needed to point Selenium at a non-default Chrome/Chromium/Brave binary.
# Selenium downloads the ChromeDriver that matches it automatically.
BROWSER_PATH = os.getenv("Browser_Executable_Path")


def missing_settings(*names):
    """The given settings (as named in .env) that are empty or not set."""
    values = {
        "Notion_API_KEY": NOTION_API_KEY,
        "Database_Id": DATABASE_ID,
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
    }
    return [name for name in names if not values.get(name)]
