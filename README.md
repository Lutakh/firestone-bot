# Firestone Bot

Automation bot for Firestone Idle RPG (Steam and Epic builds), written in Python 3.12. It is a
behaviour-for-behaviour port of Deaeth85's AutoHotkey Firestone Bot, which GeSpot1 also worked
on: same features, same `settings.ini`, same screen-reading approach (pixel probes and
simulated input, no memory reading, no network calls to the game). Free and open source under
the MIT license, with their agreement (see [License](#license)).

## Requirements

- Windows 10/11 (Steam or Epic version of the game) or macOS 13+ (Steam version; see the
  macOS section below).
- Reference setup: 1920x1080 monitor, 100 % DPI, game windowed and maximized, taskbar at the
  bottom, game language English. Both main-screen layouts are supported: the classic one and
  the "new adventure style" (heroes row at the bottom); the style is detected on the main
  screen at each cycle (Workshop > Game setup > Interface style forces one). The Game checks
  panel on Camp reports the detected window, client size, scale and aspect. Any window with the
  reference aspect (1920:1009) maps exactly; 16:9 windows and fullscreen use per-widget anchors
  and are still being validated.
- Do not move or zoom the world map.
- The bot owns mouse and keyboard while it runs: the Unity client reads the real cursor, so
  the PC cannot be used for something else at the same time (see
  `docs/PYTHON_REWORK_PLAN.md` section 8 for the planned browser-based alternative).

## Install (packaged build)

Download `FirestoneBot-windows.zip` from the Releases page, unzip anywhere and run
`FirestoneBot.exe`. Put your existing `settings.ini` next to it (or start from
`settings.ini.example`). Settings are also editable in the GUI.

The executable is not code-signed: Windows SmartScreen shows "Windows protected your PC" the
first time; click "More info", then "Run anyway".

**Uninstall**: close the bot and delete its folder (its settings, log, captures and the
version kept by the last update are inside), and a `FirestoneBot.update` folder next to it if
an update was interrupted. On macOS, delete `FirestoneBot.app` and
`~/Library/Application Support/FirestoneBot`. The bot adds no registry key, service or
start-up entry. Leftovers: an update or restore that could not swap the files leaves its
`firestone-update-*` script in the temp folder (`%TEMP%` on Windows). On Windows, undo the
antivirus steps below if you took them: the folder exclusion (Exclusions > Add or remove
exclusions > the folder > Remove) and, if you allowed the file, its entry under Allowed
threats (Don't allow). On macOS, the Screen Recording and Accessibility permissions stay after
the app is deleted: remove FirestoneBot from those lists in System Settings > Privacy &
Security (the minus button), or run `tccutil reset All com.lutakh.firestone-bot`.

### Antivirus warnings (Windows Defender)

Microsoft Defender sometimes blocks the download or quarantines `FirestoneBot.exe`, for
example as `Trojan:Win32/Bearfoos.B!ml` ("This program is dangerous and executes commands from
an attacker"); another release can get another name ending in `!ml`. This is a false positive:

- `!ml` marks a machine-learning verdict, not a match with known malware: the model scores
  what the file looks like. The bot is an unsigned program from a small project, packaged with
  PyInstaller (a small launcher with Python and the bot's code compressed behind it, a packaging
  malware authors use too), and it reads the screen, clicks, presses keys and downloads its own
  updates: all traits such models weigh. Each release is also a new file that nobody has run
  yet, so it starts without any reputation.
- The release archives are built by GitHub Actions from the public code of this repository,
  and each release publishes their checksums.

**Check the file first.** Each release has a `SHA256SUMS.txt` with the SHA-256 of every
archive (the release page also shows each archive's sha256) and, after 0.3.34, of the
`FirestoneBot.exe` inside the Windows zip. In PowerShell, in the folder holding the file:

```powershell
Get-FileHash .\FirestoneBot-windows.zip
Get-FileHash .\FirestoneBot.exe
```

`Hash` must equal the value on that file's line of `SHA256SUMS.txt` (upper or lower case does
not matter). If it differs, delete the file and download the release again from this
project's Releases page; do not run it. The notes of the releases after 0.3.34 also link the
VirusTotal report of their `FirestoneBot.exe`: what some 70 antivirus engines say of that
exact file (Microsoft's engine there can disagree with Defender on your PC: VirusTotal's
engines are not always set up like the installed products).

**Restore and allow it** (a quarantined file can only be checked once restored: check it as
above before running it, and delete it if the hash differs):

1. Windows Security > Virus & threat protection > Protection history.
2. Open the entry whose affected item is the bot's zip or `FirestoneBot.exe`, then Actions >
   Restore (or Allow on device, depending on the entry).
3. If it is caught again at each update, give the bot a folder of its own and exclude that
   folder only. The in-app update downloads and unpacks the new version into a
   `FirestoneBot.update` folder next to the bot's folder, not inside it, so excluding the bot's
   folder alone does not cover the update: keep the bot in, for example,
   `C:\Games\FirestoneBot\FirestoneBot-windows` and exclude `C:\Games\FirestoneBot` (Virus &
   threat protection settings > Manage settings > Exclusions > Add or remove exclusions > Add
   an exclusion > Folder). Never exclude a whole drive or your Downloads folder.

**Report it to Microsoft.** Each report helps clear the file for every player:

1. Open <https://www.microsoft.com/en-us/wdsi/filesubmission> and choose "Home customer"
   (signing in is optional; it lets you follow the analysis).
2. Product: Microsoft Defender Antivirus (Windows 11 or Windows 10). File: `FirestoneBot.exe`
   alone, not the zip. "What do you believe this file is?": Incorrectly detected as
   malware/malicious. Detection name: the one Windows Security shows (such as
   `Trojan:Win32/Bearfoos.B!ml`).
3. In the comments, give the bot's version, this repository's address and the SHA-256 you
   checked.

When Microsoft has cleared the file (its e-mail says so), drop the cached verdict and update
Defender from a Command Prompt run as administrator:

```bat
cd /d "%ProgramFiles%\Windows Defender"
MpCmdRun.exe -RemoveDefinitions -DynamicSignatures
MpCmdRun.exe -SignatureUpdate
```

Running from source (below) involves no exe at all.

## Run from source

```bash
python -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python -m firestone_bot
```

`settings.ini` and `MapStartState.ini` are read from the current directory (from the exe's
directory in the packaged build).

## macOS

Ported on 2026-09-05 (Apple silicon MacBook Pro, macOS 26, Retina 1512x982 pt at 2x, Steam
build). What differs from Windows:

- **Game settings**: in the game's Settings > Graphics turn **Fullscreen OFF**. The macOS
  fullscreen Space letterboxes the 16:9 canvas with black bars and hides the menu bar; the
  bot copes (bars are measured and removed) but a normal window zoomed to the visible screen
  (menu bar and Dock showing) is the reference setup on the Mac.
- **Permissions** (System Settings > Privacy & Security), both required:
  - *Screen Recording*: without it macOS hands the bot a capture of the wallpaper only and
    every probe misses.
  - *Accessibility*: mouse and keyboard events (pynput) and un-minimising / resizing the game
    window go through it.

  Grant them to `FirestoneBot.app` when you use the bundle, or to the terminal application
  (Terminal, iTerm...) that runs the bot from source: macOS attributes the permissions to
  the application that launched the process. The Camp's Game checks says which
  one is missing. macOS shows the prompts the first time; a newly granted Screen Recording
  permission needs the bot to be restarted.
- **Retina**: the bot works in physical pixels (captures are 2x), the mouse is driven in
  points; the Environment card shows the factor. Captures are colour-matched to sRGB (the
  raw screen is Display P3), so the atlas colours apply unchanged.
- **Exit hotkey**: Cmd+Esc (Win+Esc on Windows).
- **pynput on macOS 26**: the keyboard layout lookups pynput makes assert the main thread
  (SIGTRAP otherwise), so the bot computes them once on the Tk thread at start-up
  (`platform/mac/pynput_fix.py`). If a Python GUI process ever crashes, macOS then shows a
  "Python quit unexpectedly while reopening windows" alert at every Tk start-up and the
  window never appears until it is answered; disable that restoration once with
  `defaults write org.python.python ApplePersistenceIgnoreState -bool YES`.
- **Epic** has no macOS client: only Steam is looked up and launched (`steam://rungameid/`).
- The game keeps a 16:9 canvas on the Mac, so the per-widget anchors of the 16:9 layout are
  used (validated live: main screen, mail, hero upgrades, one full cycle).

Run from source (Python 3.12 from Homebrew, with Tk):

```bash
brew install python@3.12 python-tk@3.12
python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m firestone_bot
```

or double-click `firestone-bot-mac.command` (creates `.venv` on first use). Build the bundle
with `.venv/bin/python -m firestone_bot.tools.build_exe`: `dist/FirestoneBot.app`, signed with
the project's certificate when this Mac has its keychain (`tools/mac_codesign.py`), ad-hoc
otherwise; not notarised either way (see the step-by-step below for the Gatekeeper warning). `settings.ini` is read
from the current directory when run from source and from
`~/Library/Application Support/FirestoneBot` when the bundle is launched (see the
step-by-step below).

### macOS: install from a release (step by step)

1. Download `FirestoneBot-macos.zip` from the
   [releases page](https://github.com/Lutakh/firestone-bot/releases/latest) and unzip it (it can
   join a new release some time after the Windows archive; when an update said it was missing,
   press "Check for updates now" before trying again).
   At its first start the app offers to move itself into the Applications folder; say yes.
   Its files (`settings.ini`, `MapStartState.ini`, `gui_state.json`, the log, the kept
   previous version) live in `~/Library/Application Support/FirestoneBot`, a folder the app
   can use without any permission (Workshop > Files & app > Open folder shows it). Already have a
   `settings.ini` from an older version or from Windows? Workshop > Files & app > "Import settings
   from another folder…" copies it there (picking a folder in Documents or Downloads makes
   macOS ask once for access to that folder; that is the only time the bot touches them).
2. Double-click `FirestoneBot.app`. macOS refuses: *"Apple could not verify FirestoneBot.app
   is free of malware"* with **Move to Trash** / **Done**. Click **Done** (never Move to
   Trash). The app is signed with the project's own certificate but not notarised by Apple,
   which needs a paid developer account; the warning is expected.
3. Open **System Settings > Privacy & Security**, scroll down to the *Security* section: a
   line says *"FirestoneBot.app was blocked to protect your Mac"* with an **Open Anyway**
   button. Click it, confirm with your password or Touch ID, and answer **Open** to the
   last prompt. (On macOS 14 and earlier, right-click > Open on the app does the same.)

   If the app still does not appear afterwards (no window, no error: macOS sometimes keeps
   the quarantine flag), clear the flag once from Terminal, adapting the path, then launch
   the app again:

   ```bash
   xattr -dr com.apple.quarantine ~/Documents/FirestoneBot/FirestoneBot.app
   ```

4. Launch the app again. It names the permissions that are missing, triggers the system
   prompts and opens System Settings on the right pane. Enable FirestoneBot under
   **Screen Recording** and **Accessibility**, then quit and relaunch the bot (macOS applies
   Screen Recording at the next start). The Camp's Game checks keeps saying which
   one is still missing.
5. In the game: Settings > Graphics > **Fullscreen OFF**, window zoomed (green button),
   Steam only (no Epic client on macOS).
6. Start the bot from Camp. Cmd+Esc stops it. The bot never reads Desktop,
   Documents, Downloads, Music or Pictures on its own: if macOS asks for one of those, the
   request comes from a folder you picked in an import dialog. Updates arrive in the application
   banner (see Updates below) and keep the same signature, so the permissions are not asked
   again; a manually downloaded new version goes through steps 2 and 3 again.

### macOS: testing a build before its release

Every push to `python-rework` builds the three archives in GitHub Actions, without a tag or a
release: open the latest run of the *build* workflow on
[the Actions page](https://github.com/Lutakh/firestone-bot/actions/workflows/build.yml?query=branch%3Apython-rework)
(signed in to GitHub) and download the `FirestoneBot-macos.zip` artifact (a zip wrapping the
zip; `gh run download <run id> -R Lutakh/firestone-bot -n FirestoneBot-macos.zip` unwraps it).
A run without that artifact found no free Mac machine: take an earlier one.
That bundle is signed with the project's certificate like a release, so the Screen Recording
and Accessibility grants carry over. Or build it from a clone:
`git pull --rebase origin python-rework`, `.venv/bin/pip install -e '.[dev]'`,
`.venv/bin/python -m firestone_bot.tools.build_exe` (never `mac_codesign create` for that: a
new certificate loses the grants).

Install it by replacing the bundle, never by copying onto it (a merged bundle breaks the
signature): quit the bot, keep the installed one aside, then
`mv /Applications/FirestoneBot.app ~/FirestoneBot-kept.app && ditto <new>/FirestoneBot.app /Applications/FirestoneBot.app`.
A browser download is quarantined: steps 2 and 3 below apply again. Settings stay in
`~/Library/Application Support/FirestoneBot`. A test build carries the number of the last
release, so the updater offers nothing until a newer release exists, and "Restore previous
version" restores what the last in-app update kept, not the bundle you set aside: go back by
moving that one into place again.

### Sharing your own macOS build

Build it (`python -m firestone_bot.tools.build_exe`) and zip `dist/FirestoneBot.app` (zip keeps the
signature; do not copy the bare folder through a cloud drive). The other person follows the
steps above. The CI bundle is signed with the project's self-signed certificate ("Firestone
Bot", see `tools/mac_codesign.py`) so the identity, and with it the Screen Recording /
Accessibility grants, stays the same across updates; an ad-hoc local build (no certificate)
would ask for them again after each update.

## Updates

The bot checks the project's GitHub releases at start-up and once a day (public API, no
account), unless Workshop > Files & app > **Check for updates automatically** is off (then only
**Check for updates now** looks). When a newer version exists an orange banner across the top
of the window says
"Version X is available" with an **Update** button that opens the release notes; **Download**
fetches the archive for the current OS, its
SHA256 checked against the release's `SHA256SUMS.txt`, unpacked next to the install, and
the banner turns green and a last dialog offers **Install and restart**: the bot closes, a
small script moves the program files aside
(renamed, never deleted first), puts the new ones in place and relaunches the bot. Only the
program files move: the `.app` on macOS, `FirestoneBot.exe` + `_internal/` on Windows
(`FirestoneBot` + `_internal/` on Linux), so `settings.ini`, `MapStartState.ini`,
`gui_state.json` and the log, which sit next to the exe, are never touched. Workshop > Files & app >
Application updates has a "Check for updates now" button. Running from source only gets the
notification (update with `git pull`). Nothing is downloaded or installed without a click.

**Going back.** The version you had before the update is kept next to the install as
`FirestoneBot.previous` (the exact one that was running, whatever its number, with its
version recorded in `FirestoneBot.previous.json`). Workshop > Files & app then shows
"Restore previous version (X)": one click, a confirmation, and the bot swaps the program
files back and restarts; the newer version takes the `.previous` place, so the same button
brings it back again. Each update replaces the kept copy, so exactly one older version is
kept at a time (a full build, about the size of the install).

**Downloaded a release by hand?** Unzip it anywhere and start it. Without a `settings.ini`
next to the exe the bot runs with defaults and, at start-up, looks for a settings.ini of a
previous bot folder around the new one and in Desktop / Downloads / Documents; it offers to
copy it (with `MapStartState.ini` and `gui_state.json`), leaving the old folder untouched
and never overwriting a file already there. Workshop > Files & app > "Import settings from another
folder…" does the same for any folder you pick.

Releasing: bump `__version__` in `firestone_bot/__init__.py` (and `pyproject.toml`), create an
annotated tag whose message is the changelog, `git tag -a vX.Y.Z --cleanup=verbatim -F notes.md`
(without `--cleanup=verbatim` git drops the `## Heading` lines as comments), push the tag;
CI builds the Windows zip, the Linux tarball and the macOS zip, writes `SHA256SUMS.txt` (the
archives and the Windows `FirestoneBot.exe`) and
attaches everything to the GitHub release with the tag message as body (the tag must equal
`v` + `__version__`). The bot falls back to the tag annotation when a release has no body.
The release does not wait for the macOS zip: GitHub is often short of Mac machines (a job that
none took within 15 minutes is cancelled) and the run asks for one up to four times in a row,
then adds the zip and its line of `SHA256SUMS.txt` to the release. When the four tries failed,
"Re-run failed jobs" on the tag's run asks again and adds the zip the same way; never push the
tag of a published release again for that. A cancelled try keeps the run from being green even
when a later one added the zip: look at the release's files first.
The Windows build compiles PyInstaller's bootloader from source (the version pinned in
`pyproject.toml`) and gives the exe a version resource (`firestone_bot/tools/win_version.py`).
Another job of the run, `virustotal`, which neither the archives nor the release wait for,
gives that exe to VirusTotal (`firestone_bot/tools/virustotal.py`, repository secret
`VT_API_KEY`, the key of a free VirusTotal account) and waits for the analysis, a few minutes:
the run summary lists the engines that flag it, an annotation warns when one does, and on a
tag the job then adds the report's link to the release notes. Before announcing a release,
open that link or the summary of the tag's run: the branch's run of the same commit builds
and scans another exe (every build is a new file). After a release, submit its
`FirestoneBot.exe` to Microsoft as a software developer (same page as above) if Defender or
VirusTotal flags it: each release is a new file.
`python -m firestone_bot --start` starts the bot as soon as the window is up. On Windows the
packaged `FirestoneBot.exe --start` first re-creates itself through WMI, outside the job of
the program that launched it (an IDE, an assistant app, a terminal): those programs end what
they started when they close or update, which ended a night run on 2026-09-11. The log's
first line says who started the bot (`started by ... (detached from its launcher)`).

## Click timing (fast / safe)

The AHK bot hovered every button for 1 s before clicking and waited a fixed 1-1.5 s after
each click, plus 1.5-2 s per MsgBox. Workshop > Run behavior > **Click timing** (`Timing`):

- **Fast** (default): 150 ms hover, and after a click the bot polls the screen (a coarse
  thumbnail of the game client, resolution independent) and goes on as soon as enough of it
  has changed, plus a 250 ms settle. The old fixed delay stays the upper bound, so a click
  that changes nothing costs exactly what it used to and a slow game gets the same patience
  as before. MsgBox delays become a 300 ms line in the Activity log.
- **Safe**: the exact AutoHotkey timings, for a setup where the fast mode misses.

Each cycle ends with a "Cycle sections" line (main screen, town, guild, map, heroes) and the
time the fast timing saved, to see where a cycle spends its time. Dry runs keep the safe
timings. Feature code uses `g.tap(point, settle_ms)` for the move / hover / click / wait
sequence. Screens with the standard orange close button (shop, character window, map,
town and its buildings, guild map) are waited for explicitly through that button's probe
(`DIALOG_CLOSE_X`, up to 4 s: patience for a slow game): `g.open_screen()` clicks a
main-screen icon, and when the screen does not come up, goes back to the main screen and
clicks again; T and M are pressed again when the town or the map does not appear.
`big_close` reads the X of the top layer by its look (an orange ring around a cream cross,
`vision/close_x.py`) in the top-right part of the game picture, out to the window's corner,
and clicks it where it shows: since the December 2026 game update the Arena of Kings closes
by its X only, an X that follows the 16:9 picture while the window's corner point missed it
on most window shapes. With no X in view it clicks the corner point (the classic main
screen's gear). Bag, events, battle pass and tavern keep their close button elsewhere and
have their own entry probes (the orange ring of that button); the mailbox of that update
(a Claim, a rewards popup and a bin per mail) is read by its look (`vision/mailbox.py`).
A probe must match twice 100 ms apart:
a dialog scaling in can match for a single frame. The polling loops that wait for the game
(scarab counter and Play button, arena battle, crystal pickaxe counter) check every 250 ms
instead of every second.
Mouse-wheel scrolls send their notches 50 ms apart instead of 200 (a 35-notch scroll takes
2 s instead of 7). Modules with a main-screen indicator (event bell, battle-pass bell, shop
dot) were already skipped when it is off.
The Battle pass and Events buttons belong to the bottom bar, which the game centres like the
hero bar: their points and bell probes carry a centre-bottom anchor (on a 16:9 client they
sit 64 px left of a left-anchored guess, so neither was claimed on macOS until 2026-09-08).
Quests are gated by the red bell on the Quests tab of the character page, not by the badge
of the first icon under the avatar, whose meaning depends on the account. Research uses the
tree of the current library: the two slot panels at the bottom read as running (orange
"Speed up"), finished (green button, claimed) or empty; an empty slot gets the rightmost
node whose popup offers the green "Research" button, page 2 first; the gem buttons
("Complete instantly", "Speed up") are never clicked. Buttons inside centred dialogs
(chest dialog, event pages...) carry the centre anchor explicitly: the thirds rule
puts a button in the outer thirds on a screen edge, 64 px off on a 16:9 client.

## Lost screens: a step is skipped, never the cycle

Every feature of a cycle (events, shop, each town building, guild, map, heroes) runs as
one step. When its screen does not show after the click and one retry (network lag, a
leftover dialog, an unlock animation such as a new war machine in the garage), or when
the step fails, the bot logs it, keeps a capture in the diagnostics folder
(`step-<name>.png`; the folder keeps the 3 newest of a kind, 60 files and 50 MB at most,
none older than 7 days), closes what is open, goes back to the main screen (and reopens the
town for a town building) and carries on with the next step. Stop, the mouse-guard
pause and a game window that cannot be brought to the front (below) still unwind the whole
cycle. Features verify their entry screen with the dialog's
close button; the shop, engineer and arena log what they are about to do before they
click, so the log reads in the order things happen.

## Mouse guard (pause when you use the mouse)

While the bot runs, any mouse movement, click, wheel or key press that is not the bot's own
pauses it at once (Workshop > Input & notifications, on by default; not in dry runs). A pop-up offers
**Start a new cycle** (the bot closes what is open, gets back to the main screen by itself
and starts from the beginning), **Continue the cycle** (the pointer goes back where the
bot left it and the cycle resumes exactly where it stopped) or **Stop the bot** (same as the
Stop button). Without an answer a new cycle
starts after 30 s; every new movement restarts the countdown. The bot's own events are
recognised by timing (within 250 ms of a bot action) and position (the pointer still where
the bot put it). The `injected` flag of the Windows input hook only confirms a hardware
event as the user's; it cannot exclude events, because a remote desktop (Parsec, RDP)
injects the user's mouse exactly like the bot does. macOS flags synthetic events too, so a
test script can stand in for the user; `FIRESTONE_GUARD_IGNORE_INJECTED_FLAG=1` ignores the
flag altogether (test hook).

### Game window not in front (Windows)

The bot sends a click or a key only while the game window is the foreground window (on
2026-10-25 a game that could not be brought to the front got seven hours of clicks and T
presses sent to whatever window was in front). Before every event it checks; when the game
is not in front, the mouse guard looks at your own activity first, then the bot tries to
bring the game forward three times, half a second apart. If that fails nothing is sent: the
activity line says "Paused: the game window is not in front ..." and names what is in front
by its program (`.exe`) and window class, never by its title; a coarse capture of the game
area goes to the diagnostics folder (`game-not-in-front.png`, about 240 pixels wide: the
shape and light of what covers the game, no readable text); after 30 s an important heartbeat goes
out (when heartbeats are on). The bot tries again every 5 s and goes on by itself, with a new
cycle, as soon as the game is in front: close or answer the window it named, or bring the
game forward yourself. Stop works at any time and a game that closed meanwhile is relaunched
by the next cycle. A game restart that falls due meanwhile (scheduled, or asked for by a
feature) is done right away only when the game itself is what is in front (a hung game, a
dialog of the game); otherwise it is done once the game is in front again, since a restart
would not remove the other window and the start button of a relaunched game is only clicked
while the game is in front. For the same reason a relaunched game whose start screen waits
behind another program's window is waited for, not closed as a failed launch. macOS and
Linux: unchanged.

### macOS notification banners

Banners (Calendar, Messages...) appear in the top-right corner of the screen, exactly where
the game's close buttons and the settings gear sit, and the bot clicked them by mistake.
While a run is in progress the bot now dismisses every banner within a second (Workshop >
Input & notifications > "Close notification banners", on by default). It uses the Accessibility
permission it already has to perform the banner's own Close action, so the notification
stays in Notification Center. Nothing happens on Windows and Linux.

## World-map missions

The bot finds the missions on the map by the duration label drawn under every mission icon
(bold white digits with a dark outline: "27:36", "4:57", "2:15:35") in the current screen
capture and clicks only those icons, top to bottom, so nothing is clicked in the void. The
label, not the icon, is the cue because the icon changes with the mission and pulses. Labels
close to the top or bottom edge fall outside the capture: when idle troops remain after the
visible missions, the map is dragged down (north revealed) then up (south revealed) and
searched again, and it is put back in place with the alignment below before the bot leaves.
When such a search is cut short by the mouse guard's pause or the game window leaving the
front, the bot tries to bring the game back to the front and drag the map back itself. When
the game cannot be brought to the front, or after a Stop (then nothing more is sent), the map
stays down and the next alignment drags it up to find its title and puts it back. The labels'
size follows the scale the map is drawn at: the window's size and the way the game sized the
map when it started, which the alignment measures (except on a window made taller than 16:9
after the game started, below). Measured on macOS in the new-adventure style (five out of five
icons on the reference capture) and on the Windows reference client (1920x1009). Smaller
windows read their thinner labels with lower thresholds: on real captures of the owner's map
(2026-10-31, the window resized while the game ran), 9 or 10 of its 10 missions are found at
clients of 1600x900, 1440x900, 1920x823, 1366x768 and 1280x720, 8 at 1280x1024, and nothing
on the empty map at any of those sizes. The map is the same in both interface styles.

On a game window under 706 px tall (its client: the bot compares 0.7 with the client's
height against 1009 px, which the map's measured scale never exceeds), the bot clicks a fixed
list of 78 mission points instead (the AutoHotkey bot's, plus a few measured since), in the
order of five mission categories ("2 Squad", "War", "Medium", "Short", "Leftover"), placed by
the map's measured scale. That covers a maximised window on a screen 768 px tall or less
(1366x768 or 1280x720: about 697 px once the taskbar and the title bar are taken; 0.7 is a
safety margin there, the labels are probably still readable) and smaller windows, 1152x648 or
1024x576 for instance. That was the "coordinates mode", a setting and the default up to 0.3.36 (its
point placement was checked on one icon in a window resized to 1280x720; it was never run end
to end at a small size); it misses the missions the list does not cover (they come at random
from a pool) and clicks where no mission is, so it is only the fallback (the owner's decision,
2026-10-31). The Activity log says once a run which way the bot took and why, for example
"Map: the window is too small for the labels (height 0.691 of the reference, under 0.7);
missions are clicked from the fixed list". No setting chooses the way: an older `settings.ini` keeps its `MapMode`
and `Priority1`..`Priority5` lines; the bot ignores them.

The mission windows a click opens (start, in progress, Mission Rewards) are read by their
look, at any screen shape: the bot finds the window's frame, its buttons and their colours,
and clicks the buttons where they are. It presses a Start only beside a "Complete instantly"
that shows its gem price, or beside "Free" (a mission of 3 minutes at most, like an event's
mystery missions once the account's bonuses shorten them: it is started, then finished for
free at the next visit; the orange button of a start window is never pressed), a speed-up only
in the free layout (grey Cancel, no price), a Mission Rewards' Okay only when no gem shows in
its row, and closes anything else (by its X, else beside it). Something it does not recognise
is closed, never clicked through; a window
that stays open stops the map for that visit. The diagnostics folder then holds a picture of
it (mission-popup-stuck.png, mission-popup-unread.png, mission-start-unpriced.png): please
send a report with it.

## World-map alignment

The missions are looked for on the map at its default zoom and position: a zoomed or dragged
map hides missions beyond the edges of the screen, the drags that reveal its north and south
edges start from there, the missions already clicked are remembered by their place on the
map (`MapStartState.ini`), and the fallback's fixed points are valid only there. Before the
missions are looked for the bot checks both: the knob of the zoom slider (bottom right) must
sit at the left end, otherwise the wheel is scrolled down over the map until it is; and the
"World of Alandria" title is looked for around its reference place
(`vision/map_landmark.json`, recorded with `python -m firestone_bot.tools.map_landmark` on a
map in its default state). A moved map is dragged back on open sea by the measured offset (a
drag keeps the map offset even after closing and reopening it). The title also tells the
scale the game drew the map at (fitted to the width of a 16:9 window it started on, or at
the scale of its canvas), which sizes the labels and places the fixed points; which of the
two is used depends on the window's height only. The check runs again after a search that moved the map, and once when a
full search starts nothing while troops are idle. Lines "Map: zoomed in..." / "Map: moved by
(dx, dy) px, dragging it back" show in the Activity log when a correction happens. When the
title is not found, the map is dragged up once by the length of the search's drag (a search
beyond the north edge whose drag back never came leaves the title under the bottom HUD, out
of sight) and looked at again; still not found, that drag is undone and "Map: landmark not
found" leaves the map alone (a popup or a panel over the title). The drag up is then not
tried again in the run, unless a search may have left the map down since. When no dialog's X
shows at the top right (the map did not open and the main screen is there), nothing is
dragged: "Map: the map is not open, alignment skipped". A window made taller than 16:9 after
the game started shows the map at the window's height, centred, where the title is not found
either: the first alignment of each run drags the map up and back once to look for it, then
leaves it as it is; there the labels are sized at the canvas scale, smaller than the map
(0.714 for 1.015 at 1280x1024), and are still found (10, 10 and 8 of 10 at 1440x900,
1600x1000 and 1280x1024).

## Activity overlay over the game

While the bot runs, its last activity lines ("Account level 36", "Engineer: needs account
level 50 (now 36), skipped", "Restarting the game"...) are drawn in a small translucent
panel over the bottom-left of the game window, the equivalent of the AHK MsgBoxes without
their delays. The panel ignores the mouse (clicks go through to the game) and is left out of
the bot's own captures: Windows uses `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`
(Windows 10 2004+; older versions show the panel to captures, so it is placed on the top
edge of the client where no probe looks) and macOS `NSWindowSharingNone`, both verified to
hide the panel from the capture path the bot uses (macOS, 2026-09-06). Linux has no such
exclusion: the panel sits on the top edge and needs a compositor for transparency. Workshop > Input & notifications >
Overlay switches it off (`Overlay=0`).

## Account progress (locked features)

A new account has features locked behind its level: engineer and arena at 50, scarab game
at 60, emblem chests of the exotic merchant at 65, alchemist at 120, oracle at 200; in the
guild, hero awakening and the arcane crystal at 50 (the crystal also needs guild level 5)
and the chaos rift at 100. The bot reads the account level on the avatar at every cycle
start and the guild level on the guild map, and skips a locked feature with a line in the
activity log ("Engineer: needs account level 50 (now 36), skipped") instead of opening its
"reach level N" popup. Your options are untouched: the feature runs as soon as the account
qualifies. Once the account reaches 200 (everything unlocked) and the guild level 5, the
reads stop. Numbers are read with a small template matcher on the game's font
(`vision/digits.py`, templates from `tools/digit_templates.py`), independent of the screen
resolution; an unreadable number never disables anything, it is only logged. Levels are kept
in `progress.json` next to `settings.ini`. Not being in a guild shows no level banner: the
bot then says so and runs the guild features as before (they fail harmlessly).

## GUI

The native window uses a horizontal navigation bar and persistent Start bot / Dry run /
Stop commands. **Skin**, at the end of the header after **Workshop**, switches between **Fieldbook**
(ivory and forest green), **Retro** (charcoal, parchment and amber), and **Futuristic**
(blue and cyan). All three skins share the same layout, controls and live settings.
A skin change preserves the active session, selected editor, pending saves and journal.
The launcher always opens Camp. The saved skin, display mode and editor selections are
retained, and switching skins keeps the current page open.

| Page | What lives there |
|---|---|
| Camp | Compact overview of session state and activity, last completed cycle, daily quotas, account/guild levels, environment checks and persistent cycle statistics |
| Automations | Action library with Collect, Develop, Expeditions and Trade filters; one settings editor at a time, related actions and actual availability rules |
| Journal | Real activity log, follow latest, copy all, clear view and open log file; the buffer survives skin changes |
| Workshop | Run behavior, game setup/restart, input, heartbeat, legacy compatibility, files/import, appearance, daily counters, cycle statistics, updates and help |

Automations contains every supported action: rewards, mail, chests/gifts, heroes, guardians,
oracle/blessings, engineer/war machines, alchemy, research, awakening, personal tree,
map missions, campaign, guild visits, chaos, crystal, arena, scarab, tavern and merchant.
The map editor includes icon/shortcut opening and the configurable shortcut key.
Settings belonging to a disabled parent remain saved. Legacy talent values are read-only.

- **Search launcher**: the shared field above Camp Session finds settings, actions, live
  counters and help across every page. Search by name, INI key or related words: `update`
  brings up **Check for updates now** in Workshop. Selecting a result opens the page,
  scrolls to its control and briefly highlights it; commands still require a click.
  Ctrl+K focuses search, Up/Down select a result, Enter opens it and Esc closes results.
- **Game uptime** (Camp > Game checks): the age of the running game process, refreshed
  every five seconds while idle or running, with a ticking display between observations.
  The restart status uses that same age and the running bot's cached restart interval.
  If process age is unreadable, the actual bot fallback timer is identified separately;
  a stopped bot never reuses a previous run's timer. Missing or stale readings are labeled.
  Restart thresholds are checked at the next cycle, so reaching one does not interrupt
  an action in progress.
- **Auto-save**: every change is written into the live settings object immediately (the bot
  reads it at call time) and `settings.ini` is saved 750 ms later; the status strip shows
  `Saved HH:MM:SS`. While the bot runs the save is deferred (`Change active, saved when the
  bot stops`) so the GUI never races the bot's own counter writes; this also applies to
  Ctrl+S / Save now. On exit the bot is stopped first, then the pending changes are written.
- **Positive switches**: every switch reads "ON = the bot does it". For the AHK "skip" keys
  (`Beer`, `Scarab`, `NoGuild`, `NoEng`, `Pickaxes`, `Alch`, `Dust`, `DragonBlood`, `Research`,
  `SkipOracle`, `NoHero`) the interface keeps their stored polarity internally. The file keeps the AHK keys and values, so it stays compatible with the AutoHotkey bot.
- **Unknown values** found in `settings.ini` (a legacy `GuardianTrain=Vermilion`, an
  unexpected chest rarity, an invalid chaos-rift upgrade order) are shown as `(unknown) value`
  with a warning and are never rewritten until you pick something else.
- **Game launch**: START (and every cycle start) launches the game through Steam or Epic when
  it is not running (Workshop > Game setup, auto-detected by default) and restores it when it
  is minimised; the Camp check does the same instead of reporting an error.
- **Daily limits** (Automations editors): tavern tokens, chaos hits, scarab plays and arcane
  crystal hits per game day (defaults 0 / 10 / 10 / 5, 0 = no limit); each is done in one
  visit and then skipped until the daily shop's free box is claimable again. Tavern plays,
  chaos hits and crystal hits are counted only when the game's counter goes down.
- **Guardian enlightenment** (Automations > Guardian enlightenment, off by default): strange
  dust spent on the guardian chosen for training, within up to three limits, the strictest
  winning: enlightenments per day (default 3), strange dust per day and a reserve of dust
  always kept (0 = no limit / none). Large budgets use the x5 / x10 / x20 multiplier; the
  button's cost is checked before each multiplier and every click is counted by the dust
  counter.
- **Decorated Heroes event**: the switch completes the event's daily challenges and claims its
  stars; the bot turns it off by itself once the event is no longer in the events list.
  "Turn Decorated Heroes on when the event starts" (off by default) lets the bot turn it on
  too, when the event's card becomes active.
- **Christmas event** (the game's Frostfire Festival, in December): "Christmas event: open the
  daily gift" (on by default) opens the event's free gift of the day. The bot finds the event in
  the events list by itself, so there is nothing to turn on or off with it (with "Claim basic
  events" off, the list is opened for it a few times a day, all year, while an event has a bell);
  its offers paid with real money are never touched. Off, the event is left to you. Two things
  stay yours to do, each before its event ends: claim the avatar for gifts opened on 7 different
  days ("Milestone" on the event's page), and exchange the candies of the Winter festival, the
  season's other event.
- **Research priorities** (Automations > Research): up to five firestone researches the bot
  starts first, wherever they sit in the tree; one that is not unlocked yet gets a research of
  the column before it. "Research something else" (on by default) keeps the old choice when no
  priority can start. Boxes are recognised by their icon and placed in the tree's layout.
- **Meteorite research** (Automations > Meteorite research, off by default): meteorites spent on
  up to five priorities, never below the meteorites to keep; a locked priority gets its parent
  first; each purchase is checked on the meteorite counter.
- **Per-action switches**: every action the bot performs has its own switch (section
  `[Actions]` of `settings.ini`, all ON by default): guardian visit/evolve/training/chaos
  upgrades, beer tokens, artifact, Pharaoh's token, rituals, engineer tools, alchemy collection,
  guild expedition, map missions, campaign, mail deletion, Oracle's gifts, mystery boxes,
  battle pass rewards.
- **Dry run** (session bar) runs one full cycle with mouse and keyboard disabled and
  logs every probe and click, to check the setup without touching the game.
- **Safety cap** (Workshop > Run behavior): 3 by default; 0 disables the cap. The original has loops
  that wait forever for a screen change (arena battle, liberation mission, hero upgrades,
  main-menu finder); a cap of N stops such a loop after N iterations. The arena battle wait
  counts 20 s per iteration and stops after 3 minutes at most, even at 0.
- **Send report** (bottom bar, next to Dry run): sends the maintainer a zip of the bot's
  logs (newest 8 MB of text, the user folder written `~`), the newest screenshots of
  `diagnostics/` (a box leaves them out), the settings without `DiscordID` and `ClientID`,
  and the last environment the bot logged (game window, store, scale, style: an
  `Environment:` line written when it changes and once a day, so it is there even when the
  game was closed before the click). 20 MB at most, uploaded to the maintainer's server
  (docs/REPORT_API.md) with the bot's client ID; the Discord ID goes with it only when its
  box is ticked (ticked by default when the heartbeat is on). The player gets a report ID
  to give on Discord; when the upload fails, Save as file keeps the zip.
- **Heartbeat** (Workshop): off by default. Sends progress messages to the maintainer's log
  server only when the toggle is on AND a Discord ID is set. The bot never waits for the
  server: messages are sent in the background, and when the server is slow or down they
  are dropped (5 min without trying after a failed send) instead of slowing the clicks.
- `gui_state.json` (next to `settings.ini`) stores window geometry, navigation/editor selection,
  skin and appearance. Geometry, editor selections, skin and appearance are restored on
  the next start; the opening page is always Camp. The file is safe to delete.
- Journal shows the bot's log stream (`firestone-bot.log` at INFO level); status
  lines posted without a log entry are added to it too. The log file holds one day: at
  midnight it becomes `firestone-bot.log.YYYY-MM-DD`, and the files of the 7 previous days the
  bot ran are kept besides it.
- Shortcuts: Win+Esc exits (global; Cmd+Esc on macOS), F5 re-checks the environment, Ctrl+S saves now,
  Ctrl+1..4 switch pages, Ctrl+5 opens Skin, Ctrl+K focuses search, Ctrl+Q exits.

## Tools

| Command | Purpose |
|---|---|
| `python -m firestone_bot.tools.capture_tool --out captures/x.png` | lossless capture of the game client + metadata |
| `python -m firestone_bot.tools.measure_reference` | window geometry, canvas scale |
| `python -m firestone_bot.tools.probe_check captures/x.png` | replay atlas probes on a capture |
| `python -m firestone_bot.tools.smoke_test --move 56,777` | find window, probe, move the mouse |
| `python -m firestone_bot.tools.run_feature check_mail [--dry-run --fast]` | run one feature module |
| `python -m firestone_bot.tools.dry_run [--live --cycles N]` | one full cycle, input disabled (or live) |
| `python -m firestone_bot.tools.window_tool --client 1280x720` | resize the game window for tests (pixels; on macOS through the Accessibility API) |
| `FIRESTONE_GUI_PAGE=automations python -m firestone_bot` | open the GUI on a given page (`camp`, `automations`, `journal`, `workshop`; old page names remain aliases); `FIRESTONE_GUI_APPEARANCE=light|dark|system` overrides the theme (screenshots) |

## Development

`ruff check .`, `pytest -q`, `python -m firestone_bot.tools.build_exe` (keeps the user files
next to the exe; on macOS it replaces `dist/FirestoneBot.app` and signs it). GitHub Actions
runs the tests and builds the Windows ZIP, the Linux tarball and the macOS ZIP on every push
(downloadable from the run's artifacts, with the VirusTotal verdict on the Windows exe in the
run summary); tagged `v*` releases get the archives attached. Plan, progress and
measurements: `docs/`; code signing: `docs/CODE_SIGNING.md`.

## Icon

The exe, the `.app` and the bot window share one icon, `assets/icon-256.png` (the owner's
bot icon, deliberately different from the game's so the two are told apart in the taskbar).
`assets/icon.ico` and `assets/icon.icns` are generated from it by
`python -m firestone_bot.tools.make_icons` (needs Pillow, development only). Windows caches
exe icons: after an icon change, `ie4uinit.exe -show` or a log-off refreshes the desktop
shortcut.

## Privacy

The bot reads the screen where the game window is (whatever covers the game at that moment,
a notification or another window, is read and captured too) and sends clicks and keys to the
game. What it sees stays on your computer, in the bot's folder (on macOS in
`~/Library/Application Support/FirestoneBot`): the log, one file per day the bot ran, today's
and those of the 7 previous days kept; the `diagnostics/` captures, deleted after 7 days (when
the bot starts or saves a new one); and a few captures of a screen it could not read
(`account-level-miss.png`, `guild-banner-miss.png`, `hero-mode-*.png`), each replaced by the
next one of its name. It never talks to the game's servers. It connects to:

- **GitHub** (`api.github.com`; downloads from `github.com`, which sends them on to its file
  host): at start-up and once a day it asks GitHub's public API for the latest release, with
  no account and nothing about you (GitHub sees your IP address, as any website does:
  [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement));
  Workshop > Files & app > **Check for updates automatically** turns that off, and **Check
  for updates now** still looks when you click it. A new version is downloaded only when you
  click **Download**, and installed only when you click **Install and restart**.
- **The maintainer's server** `fs-bot-logs.lutak.ovh`, in two cases you choose:
  - the **heartbeat** (Workshop), off by default: once you turn it on and enter your Discord
    ID, the bot sends that Discord ID, its `ClientID` (in `settings.ini`: the date and time it
    was first needed and a random number; it moves with that file, so imported settings keep
    it) and its progress messages (what it did, game restarts, pauses, errors);
  - **Send report** (bottom bar), only when you click it: a zip of the logs (your user folder
    written `~`), the recent captures of the game area (with whatever covered it then) unless
    you untick them, your settings without `DiscordID` and `ClientID`, the bot's version, your
    system and game window details and the note you type, sent with the `ClientID`, and with
    your Discord ID only when its box is ticked.

  The reports stay on the server, readable by the maintainer only, and are deleted after 30
  days. Like any website, the server sees the IP address of each connection: it keeps the
  address a report came from (or a hash of it) with that report, and counts reports per
  address to limit them. The server passes the important heartbeat messages on to Discord
  with your Discord ID, and tells the maintainer on Discord about each report (its ID,
  version, platform, size, the `ClientID`, your note and, when you sent it, your Discord ID);
  that part goes through Discord ([Discord's privacy policy](https://discord.com/privacy)).

Nothing else: no telemetry, no analytics, no advertising. The bot shows this policy in short in
a banner at the top of its window from its first start until you close it once (until then,
the start-up update check waits a minute after the banner appears, time to turn it off), and
in Workshop > Help > Privacy; the heartbeat card and the Send report dialog link to it.

## License

MIT: see [LICENSE](LICENSE). The bot started as a port of Deaeth85's AutoHotkey Firestone Bot,
which GeSpot1 also contributed to; both agreed to this Python bot being published under the
MIT license. The license covers this branch (the Python bot); the AutoHotkey bot on the
`main` branch has no license file.

Firestone Idle RPG and its artwork belong to Holyday Studios; this project is not affiliated
with or endorsed by them. The captures in `tests/fixtures` are screenshots of the game, kept
for the tests.
