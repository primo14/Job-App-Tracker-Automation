# Job Application Tracker Automation

This project automates the process of tracking job applications using the Notion API. It allows you to input job application details and automatically updates a Notion database with the provided information.

## Features

- Input job application details via the command line.
- Uses AI to obtain info needed to fill tracker from the application URL.
- Update a Notion database with job application details.
- Skips duplicate entries when the same application URL is submitted twice.
- `--list` prints a status breakdown and flags stale "Applied" applications with no response.
  
#### Notion Database:

![screenshot-2025-01-08-22-12-45](https://github.com/user-attachments/assets/16c6f080-808b-4c9b-bbaa-b707873866a7)

Add and set up notion database with my template: 
https://www.notion.so/primo99/Job-Automation-Tracker-Template-175fd2b697e080e491d1cc76e9c8f74c?pvs=4

Make sure you reflect any changes to your database in the code!

## Prerequisites

- Python 3.9 or higher
- Google Chrome, Chromium, or Brave installed (the matching ChromeDriver is downloaded automatically)
- Notion API key
- Notion database ID
- OpenAI API key

## Installation

1. Clone the repository:
   
    ```sh
    git clone https://github.com/primo14/Job-App-Tracker-Automation.git
    cd Job-App-Tracker-Automation
    ```
    
2. Create a virtual environment and install the project. This also creates the `add-job` command:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   pip install -e .
   ```

3. Create a .env file in the project directory (copy `.env.example` as a starting point) and fill in your keys:

    ```sh
   cp .env.example .env
   ```

    ```sh
   Notion_API_KEY="your_notion_api_key"
   OPENAI_API_KEY="your_openai_api_key"
   Database_Id="your_notion_database_id"
   ```

   `Browser_Executable_Path` is optional. Set it if you don't have Google Chrome installed
   or want to use another Chromium-based browser, e.g. on a Mac with Brave:

    ```sh
   Browser_Executable_Path="/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
   ```

   Selenium downloads the ChromeDriver version that matches your browser automatically.
   The `.env` file is always read from the project folder, so `add-job` works from any directory.

4. (Optional) Make `add-job` available in every terminal without activating the virtual environment,
   by linking it into a folder on your `$PATH`:

   ```sh
   mkdir -p ~/.local/bin
   ln -sf "$PWD/.venv/bin/add-job" ~/.local/bin/add-job
   ```

   If `~/.local/bin` isn't on your `$PATH` yet, add it (use `~/.bashrc` instead on Linux with bash):

   ```sh
   echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
   source ~/.zshrc
   ```

## Adding jobs from the browser

The [Job App Autofill](../job-app-autofill) browser extension can add the job you're looking at, using the
page already open in your browser (no Selenium). Its popup has a **Track this job** button, which saves the
job as Applied, and an **Add to my job tracker when filling** option, which saves it as In progress when you
click **Fill this page**. Clicking **Track this job** later moves an In progress job to Applied. Duplicates
are skipped either way.

To connect them, open the extension's popup. It shows a command with the extension's ID; run it from this folder:

```sh
.venv/bin/add-job --connect-browser <extension-id>
```

This registers the tracker with each Chromium-based browser for your user (Chrome, Chromium, Brave, Edge).
The browser then starts `.venv/bin/job-tracker-host` when the extension needs it. Your keys stay in `.env`.
Run the command again if you move this folder or recreate `.venv`.

**On a Mac, if this folder is in Desktop, Documents or Downloads:** macOS stops programs your browser
starts from reading those folders until you allow it, and the popup reports that the tracker didn't answer.
Allow it when macOS asks, or in **System Settings > Privacy & Security > Files and Folders** (the entry may be
your browser or Python). Moving this folder elsewhere, e.g. `~/Projects`, avoids this.

## Usage

```sh
add-job <application-url> [-s status] [-r role] [-l location] [-p priority] [-t type] [-j job-site] [-n notes]
```

Examples:

```sh
add-job https://boards.greenhouse.io/acme/jobs/123
add-job https://jobs.lever.co/acme/abc -s "Not started" -p High -n "Referred by Sam, call at 3:00pm"
```

`python3 main.py ...` takes the same arguments if you haven't installed the command. The older
`add-job -a <url>` form and `"PropName:PropValue"` arguments still work.

| Option | Meaning |
|---|---|
| `-s` | Status: `Not started`, `Applied` (default), `In progress`, `Responded`, `Rejected`, `Dropped`, `Interviewing Stage` |
| `-p` | Priority: `High`, `Normal` (default), `Low` |
| `-t` | Type: `Internship`, `Contract`, `Part-time`, `Full-time` (normally read from the job page) |
| `-r`, `-l` | Role and location (normally read from the job page) |
| `-j` | Job site, e.g. `Indeed`, `NewGrad-jobs`, `Otta`, `Handshake`, `Google Jobs`. Guessed from the URL for those sites; otherwise left empty |
| `-n` | Notes |

Status, priority and type are checked before anything is sent to Notion. Capitalization and
spacing don't matter (`-s applied`, `-t "full time"`), and a typo gets a message listing the valid options.
If your Notion database uses different options, update them in `job_tracker/choices.py`.

Duplicates are skipped: a URL is recognized as already tracked even if it differs only in
tracking parameters such as `utm_source` or `jr_id`. Links are saved without those parameters.

#### Summary view

Print a status breakdown of everything in the tracker, and flag "Applied" applications
that haven't had a status update in a while (14 days by default):

```sh
add-job --list
add-job --list --stale-after 7
```
