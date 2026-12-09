# running_rights_of_way

How many footpaths? How many?

How much of each public right of way in Bradford I've covered on Polar runs, walks and hikes, shown on a map in a marimo notebook.

## Data

- Rights of way: [rowmaps](http://www.rowmaps.com) GPX files and Bradford Council's [non-definitive public paths](https://spatialdata-cbmdc.hub.arcgis.com/search?q=rights%20of%20way) GeoJSON, in `data/external/rights-of-way/`.
- Activities: the Polar AccessLink API, cached as JSON in `data/raw/polar/activities/`.
- Paths that can't be used: `config/inaccessible_rights_of_way.toml`.

Contains Ordnance Survey data © Crown copyright and database right 2025. Released under the Open Government Licence.

The rights of way files are committed in `data/external/rights-of-way/`. The rowmaps GPX files carry their full licence and attribution statement, which must stay with them.

## Setup

These steps are written for Windows. Mac and Linux differences are noted where they matter. Every command below is typed into a terminal: on Windows, open the Start menu, search for **PowerShell** and open it.

### 1. Install uv

[uv](https://docs.astral.sh/uv/) installs Python and everything else this project needs, so you don't need to install Python yourself.

On Windows, paste this into PowerShell and press Enter:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

On Mac or Linux:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then **close the terminal and open a new one**, so it can find uv. Check it worked:

```powershell
uv --version
```

If that prints a version number, you're ready.

### 2. Get the project

Either download it from GitHub (the green **Code** button, then **Download ZIP**, then unzip it), or if you use git:

```powershell
git clone https://github.com/jhawk101/running_rights_of_way.git
```

Then move the terminal into the project folder. For example, if you unzipped it into Downloads:

```powershell
cd $HOME\Downloads\running_rights_of_way
```

Every command from here on must be run from inside this folder.

### 3. Install the project

```powershell
uv sync
```

The first time, this downloads Python and the project's libraries, which can take a few minutes.

### 4. Register with Polar to get a client ID and secret

The project reads your activities from Polar's API. Polar needs to know which app is asking, so you register this project once as your own "client". This is free and only takes a few minutes.

1. Go to [admin.polaraccesslink.com](https://admin.polaraccesslink.com) and sign in with the same email and password you use for Polar Flow.
2. Create a new client. Polar asks for some details about your app; these are only for your own use, so something simple is fine:
   - **Application name:** anything, such as `My rights of way map`.
   - **Website, organisation, contact details:** your own name and email are fine.
   - **Authorization callback domain / redirect URL:** enter exactly `http://localhost`. This must match, or logging in later will fail.
3. Accept the terms and save. Polar then shows you a **Client ID** and a **Client secret**. Keep this page open, or copy both somewhere safe now.

Treat the client secret like a password: don't share it, post it online or commit it to git.

### 5. Put your Polar details in a `.env` file

The project reads your client ID and secret from a file called `.env` in the project folder. Make it from the example file:

```powershell
Copy-Item .env.example .env
notepad .env
```

(On Mac or Linux: `cp .env.example .env`, then open `.env` in any text editor.)

Notepad opens a file that looks like this:

```text
POLAR_CLIENT_ID=your-client-id
POLAR_CLIENT_SECRET=your-client-secret
```

Replace `your-client-id` and `your-client-secret` with the values from Polar. Don't add spaces or quote marks around them. Save and close Notepad.

### 6. Log in to Polar (once)

```powershell
uv run running_rights_of_way auth
```

This prints a long link.

1. Copy the link (select it and right-click, or press Ctrl+C) and open it in your web browser.
2. Sign in to Polar if asked, and approve access.
3. Your browser then goes to a page starting `http://localhost/?code=...` that says it **can't be reached**. That's expected.
4. Copy the **whole address** from the browser's address bar.
5. Go back to the terminal, paste it (right-click, or Ctrl+V) and press Enter. **Nothing appears on screen while you paste**, because the address contains a one-time code; it's still there.

When it says `Polar token saved`, you're logged in. The login is kept in `data/raw/polar/token.json`, so you won't need to do this again. The code in the address only works once and expires quickly: if this step fails, run the command again and get a fresh link.

### 7. Download your activities

```powershell
uv run running_rights_of_way sync
```

This downloads your runs, walks and hikes that have GPS. Run it again whenever you want to fetch new ones; it only downloads what it doesn't already have.

The first run can hit Polar's limit on how many requests you can make. If it says so, wait 15 minutes and run the same command again: what it already downloaded is kept.

### 8. Open the map

```powershell
uv run marimo edit notebooks/20261207-running-rights-of-way-jh.py
```

This opens the map in your web browser. To stop it, go back to the terminal and press Ctrl+C.

## Development

- `uv run pre-commit install` once, to set up the git hooks (`make install` does this and `uv sync` together).
- `make test` runs the tests.
- `make check` runs pre-commit (ruff, uv lock) and deptry.
