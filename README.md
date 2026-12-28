![Hermes Agent + Blood Browser](assets/banner.png)

# Hermes Blood Plugins

Two small plugins that let [Hermes Agent](https://github.com/NousResearch/hermes-agent) use
[Blood Browser](https://github.com/context-dot-dev/blood-browser) (MIT, one binary, headless) as:

- **`web/blood`**: the backend of `web_extract` (read a page as Markdown). Local, free, no API key.
- **`browser/blood`**: the engine behind Hermes' browser tool (click, type, log in, screenshot).
  Hermes starts one Blood server per browser session and stops it when the session closes.

Everything runs on your machine. No account, no key, no monthly quota.

## Which setup do I need?

| Your system | Read pages (`web_extract`) | Drive a browser (click, log in) |
|---|---|---|
| Linux (x64 / arm64) | yes (tested on x64) | yes (tested on x64) |
| Windows, no WSL | yes (Windows build) | no, Hermes keeps Chromium |
| Windows + WSL2 | yes (Windows build) | yes (Linux build inside WSL) |
| macOS (Apple Silicon) | should work, **untested** | should work, **untested** |

Why WSL on Windows: Blood's Windows build is experimental and has no CDP server (the protocol
Hermes uses to drive a browser). The Linux build has it, and WSL2 forwards its port to Windows.

## Quick install: let your coding agent do it

Paste this into your coding agent (Claude Code, Codex, Hermes itself, ...) on the machine where
Hermes runs. It picks your case, installs, enables and tests everything, then reports back.

```text
Set up Blood Browser as a local backend for my Hermes Agent, using the repo
https://github.com/SamueleBassoli/hermes-blood-plugins (clone it to a temp folder, delete it at the end).

Rules:
- Use only the files and steps in that repo's README.md. Do not invent other config keys.
- Never hand-edit Hermes' config.yaml: use `hermes config set` and `hermes plugins enable`.
- Verify every binary with the checksum step the install scripts already do. Stop if it fails.
- Install nothing else. If something is missing (WSL, Hermes, curl), stop and tell me.

Steps:
1. Find my HERMES_HOME (env var HERMES_HOME, else ~/.hermes on Linux/macOS,
   %LOCALAPPDATA%\hermes on Windows; if I use a profile, ask me which one).
2. Detect my case from the README table: Linux, Windows without WSL, Windows + WSL2, macOS.
   On Windows, check WSL2 with `wsl -l -v` (version 2, a default distro).
3. Install the plugins with `hermes plugins install` exactly as in README step 1
   (the browser plugin only if my case supports the browser tool).
4. Install the Blood binary with the matching script from scripts/ (on Windows + WSL: the
   Windows script for web_extract AND the Linux script inside WSL for the browser tool).
5. Enable and select exactly as in README step 3.
6. Run both test_provider.py files with the Python Hermes uses (README step 4). Both must print "ok".
7. Live check: read https://news.ycombinator.com with web_extract, and (if enabled) log in to
   https://quotes.toscrape.com/login with demo/demo using the browser tool.
8. Delete the temp clone. Report: what you installed and where, what each test printed,
   and the rollback commands from the README.
```

Prefer doing it by hand? Follow the steps below.

## Install

`$HERMES_HOME` below is `~/.hermes` on Linux/macOS and `%LOCALAPPDATA%\hermes` on Windows
(or your profile folder, e.g. `...\hermes\profiles\<name>`).

### 1. Install the plugins

```bash
hermes plugins install SamueleBassoli/hermes-blood-plugins#plugins/web/blood --no-enable
hermes plugins install SamueleBassoli/hermes-blood-plugins#plugins/browser/blood --no-enable   # skip on Windows without WSL
```

They land in `$HERMES_HOME/plugins/web-blood/` and `$HERMES_HOME/plugins/browser-blood/`.

### 2. Install the Blood binary (checksum-verified)

- **Linux / macOS / inside WSL:** `bash scripts/install-blood.sh` → `~/.local/bin/blood-browser`
  (macOS: Apple Silicon only, untested).
- **Windows (for `web_extract`):**
  `powershell -ExecutionPolicy Bypass -File scripts\install-blood-windows.ps1 -HermesHome <your HERMES_HOME>`
  → `<HERMES_HOME>\tools\blood-browser\blood-browser.exe`.
- **Windows + WSL (for the browser tool):** run the Linux script inside your default WSL distro
  (from a clone of this repo): `wsl -e bash scripts/install-blood.sh`.

### 3. Enable and select

```bash
hermes plugins enable web-blood
hermes config set web.extract_backend blood

# only where the browser row above says "yes"
hermes plugins enable browser-blood
hermes config set browser.cloud_provider blood
```

Search stays on your current search backend (e.g. DuckDuckGo): Blood only reads pages.

Optional, to keep page reading fully local: when the extract backend fails, Hermes by default
sends the URL to free public cloud endpoints (Exa, Parallel, Firecrawl). Turn that off with:

```bash
hermes config set web.keyless_fallback false
```

The trade-off: a page Blood can't read returns an error instead of cloud-fetched text.

### 4. Check

Run both tests with the Python that Hermes itself uses. Each prints `ok`; the browser test
starts and stops Blood once. Recent Hermes installs (Linux and Windows) ship their own Python
in `tools/` and have no `venv` folder:

```bash
# Linux / macOS
A=~/.hermes/hermes-agent; PY=$(ls -d ~/.hermes/tools/python-*/bin/python3 | tail -1)
for t in web-blood browser-blood; do
  $PY -I -c "import sys,runpy; sys.path.insert(0,'$A'); import hermes_bootstrap; runpy.run_path(sys.argv[1], run_name='__main__')" \
      $HERMES_HOME/plugins/$t/test_provider.py
done
```

```powershell
# Windows (PowerShell). $HH = your HERMES_HOME, e.g. "$env:LOCALAPPDATA\hermes"
$HH = "$env:LOCALAPPDATA\hermes"
$A  = "$env:LOCALAPPDATA\hermes\hermes-agent"
$PY = (Get-ChildItem "$env:LOCALAPPDATA\hermes\tools\python-*\python.exe" | Select-Object -Last 1).FullName
foreach ($t in "web-blood", "browser-blood") {
  & $PY -I -c "import sys,runpy; sys.path.insert(0, r'$A'); import hermes_bootstrap; runpy.run_path(sys.argv[1], run_name='__main__')" "$HH\plugins\$t\test_provider.py"
}
```

Older installs that still have a `venv` folder inside the Hermes install can simply run
`./venv/bin/python <test_provider.py>` (Windows: `.\venv\Scripts\python.exe`).

Then ask Hermes to read a page and to log in to
`https://quotes.toscrape.com/login` (user `demo`, password `demo`).

## Rollback

```bash
hermes config set web.extract_backend ''
hermes config set browser.cloud_provider local
hermes plugins disable web-blood
hermes plugins disable browser-blood
hermes config set web.keyless_fallback true   # only if you turned it off
```

## Settings

- `BLOOD_BROWSER_BIN`: path to the binary (inside WSL on Windows). Default: auto-detect.
- If Blood fails to start, Hermes falls back to its local Chromium on its own.
  Private/LAN URLs always go to local Chromium (Hermes' hybrid routing).

## Known limits (Blood 0.1.10, December 2026)

- Young project (first release December 2026). Pin a version; update with the install scripts.
- The browser tool's "page loaded" signal can fire early on Blood: give dynamic pages 1-2 s.
- WSL has few fonts: emoji and CJK text render as boxes in screenshots.
- Markdown output keeps menus and cookie banners; it is the whole page, not just the article.
- No residential proxies, no CAPTCHA solving. Sites with heavy bot protection can still block it.

## License

MIT for the plugins and scripts in this repo. Blood Browser is MIT by context.dev.
