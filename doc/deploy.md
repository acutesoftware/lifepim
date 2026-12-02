# LifePIM Desktop deployment

This deployment is for one trusted owner on one Windows desktop. Its browser
UI stays local. The production deploy also supports Pocket from the private LAN.

## Install

From the repository root:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m playwright install chromium
```

Chromium is needed only for rendered web clipping and browser-based PDF
features. The rest of LifePIM continues to work if the browser install is
omitted; those features report an error.

Set a persistent random Flask secret, then reopen the terminal:

```bat
setx LIFEPIM_SECRET_KEY "replace-with-a-long-random-value"
```

The secret signs login sessions and CSRF tokens. Keep it out of Git and include
it in the private recovery record. Changing it safely invalidates existing
sessions.

Create the initial owner account if required:

```bat
.venv\Scripts\python.exe scripts\create_admin.py
```

## Start

Run:

```bat
src\RUN_DESKTOP.BAT
```

Then browse to `http://127.0.0.1:9741`. The launcher sets production mode,
binds Waitress to loopback, does not start Caddy, and refuses a non-loopback
`LIFEPIM_HOST`. Debug and the Flask reloader are disabled.

Optional overrides are limited to a different port or loopback spelling:

```bat
set LIFEPIM_HOST=127.0.0.1
set LIFEPIM_PORT=9741
src\RUN_DESKTOP.BAT
```

Keep Waitress on loopback. See `doc/network.md` for listener verification.

## Feature flags

Public notes, Pocket and logger APIs default to disabled. The production batch
enables Pocket and keeps public notes and the logger API disabled.

## Deploy production with Pocket sync

The desktop must have `192.168.1.99` on a trusted Private Windows network.
Use the Windows account that owns the existing Caddy CA in
`%APPDATA%\Caddy\pki\authorities\local`. The deploy uses the installed
`C:\apps\caddy\caddy_windows_amd64.exe`.

Run this once in administrator PowerShell from the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\prod\pocket_https.ps1 Firewall
```

Then run `src\DEPLOY_PROD.BAT` as your normal user. Open the desktop browser
at `http://127.0.0.1:9741/notes/`. In Pocket, enter `192.168.1.99` and sign
in with your LifePIM username and password. The batch verifies the local login
page, Pocket HTTPS with the existing CA, and rejection of unauthenticated sync
and LAN access to the browser UI.

## Updates and checks

After updating source:

```bat
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m compileall -q src tests
.venv\Scripts\python.exe -m unittest tests.test_local_security tests.test_caddy_lan_hosts
```

## Data safety

Do not run `src\init_database.py` against a live data directory unless a full
rebuild is intended. Back up and test restore according to
`doc/user_guide_backup.md` before application or schema upgrades.
