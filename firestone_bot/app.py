"""Wires settings, GUI, game context and runner together."""

from __future__ import annotations

import logging
import math
import os
import shutil
import subprocess
import sys
import threading
import time

from firestone_bot import logfile
from firestone_bot.gui.main_window import MainWindow
from firestone_bot.platform.dpi import set_dpi_aware
from firestone_bot.settings import Settings

# The bot side (numpy, mss, pynput, features) is imported in _late_init(), after the window is
# on screen, so the user gets a window as early as possible.

log = logging.getLogger("firestone_bot.app")


def base_dir() -> str:
    """Directory holding settings.ini (see firestone_bot.paths.data_dir)."""
    from firestone_bot.paths import data_dir

    return data_dir()


class App:
    def __init__(self, autostart: bool = False) -> None:
        self.autostart = autostart
        self.dpi_mode = set_dpi_aware()
        self.base = base_dir()
        self.settings = Settings.load(os.path.join(self.base, "settings.ini"))
        self.game = None
        self.runner = None
        self.window = MainWindow(
            self.settings,
            on_start=self.start,
            on_stop=self.stop,
            on_dry_run=self.dry_run,
            on_self_test=self.self_test,
            on_exit=self.exit,
            is_running=lambda: self.runner is not None and self.runner.running,
            base_dir=self.base,
        )
        self.window.on_game_runtime = self.game_runtime_snapshot
        self._hotkey_listener = None
        self._guard = None  # inputguard.InputGuard, created in _late_init
        self._overlay = None
        self._exit_heartbeat = False  # queued at exit, sent before the process ends
        self._banners_stop_event: threading.Event | None = None
        self._update: dict = {"release": None, "payload": None, "busy": False, "last": 0.0}
        self.window.on_check_updates = lambda: self.check_updates(manual=True)
        self.window.on_install_update = self.install_update
        self.window.on_rollback_update = self.rollback_update
        self.window.on_import_settings = self.import_settings
        self._close_splash()
        # Screenshot / test helpers: open the GUI on a given page or appearance.
        if page := os.environ.get("FIRESTONE_GUI_PAGE"):
            self.window.show_page(page)
        if look := os.environ.get("FIRESTONE_GUI_APPEARANCE"):
            self.window.set_appearance(look)

    def game_runtime_snapshot(self) -> dict:
        """Read process age and the restart clock without focusing or changing the game.

        The running bot caches its restart interval at the start of a run. Its fallback
        clock is meaningful only during that run; an idle application must not present
        time since an old bot restart as the game's age.
        """
        import psutil

        from firestone_bot.platform import process

        uptime = None
        game_running = None
        try:
            game_process = process.find_game_process()
            game_running = game_process is not None
            if game_process is not None:
                uptime = process.game_uptime_s(game_process)
        except (psutil.Error, OSError):
            log.debug("game runtime could not be read", exc_info=True)
        observed_at = time.monotonic()
        runner = self.runner
        if runner is not None and runner.running:
            timing = runner.restart_timing_snapshot(uptime, observed_at)
        else:
            try:
                interval = float(self.settings.get("RestartGameTime") or 0) * 3600
            except (ValueError, TypeError):
                interval = None
            timing = {
                "restart_elapsed_s": uptime,
                "restart_interval_s": interval,
                "restart_source": "game" if uptime is not None else "unavailable",
            }
        # Invalid legacy values remain untouched and are displayed as unavailable.
        for key in ("restart_elapsed_s", "restart_interval_s"):
            value = timing[key]
            if value is not None and not math.isfinite(value):
                timing[key] = None
        if timing["restart_elapsed_s"] is None:
            timing["restart_source"] = "unavailable"
        return {
            "game_uptime_s": uptime,
            "game_running": game_running,
            "restart_enabled": self.settings.flag("RestartGame"),
            "restart_test": self.settings.flag("RestartGameTest"),
            "observed_at": observed_at,
            **timing,
        }

    # -- startup --------------------------------------------------------------------------
    @staticmethod
    def _close_splash() -> None:
        """Close the PyInstaller splash (present only in the packaged build)."""
        if sys.platform == "darwin":
            return  # no Splash on macOS; importing pyi_splash there logs a KeyError traceback
        try:
            import pyi_splash  # type: ignore[import-not-found]
        except ImportError:
            return  # no splash outside the frozen build
        try:
            pyi_splash.close()
        except Exception:
            log.debug("splash close failed", exc_info=True)

    def _mac_permissions_guide(self) -> None:
        """First-run help on macOS: name the missing permissions, trigger the system prompts
        and open the right pane of System Settings (owner request 2026-09-06)."""
        from tkinter import messagebox

        from firestone_bot.platform.mac import permissions

        missing = permissions.missing()
        if not missing:
            return
        names = " and ".join(missing)
        messagebox.showinfo(
            "macOS permissions",
            f"Firestone Bot needs {names}.\n\n"
            "System Settings > Privacy & Security opens next: enable Firestone Bot (or the "
            "terminal app that runs it) under each of these entries, then restart the bot.\n\n"
            "Screen Recording lets the bot read the game screen; Accessibility lets it move "
            "the mouse and type.",
            parent=self.window.root,
        )
        if "Screen Recording" in missing:
            permissions.request_screen_recording()  # system prompt, once per app
        if "Accessibility" in missing:
            permissions.accessibility_granted(prompt=True)
        permissions.open_settings_pane(missing[0])

    def _startup_dialogs(self) -> None:
        """One after the other (each is modal): move to Applications (macOS), settings import,
        macOS permissions. Runs BEFORE the bot side is wired, so the game is not brought to
        the front (hiding the dialog) until the user has answered."""
        if sys.platform == "darwin" and self._offer_move_to_applications():
            return  # relaunching from /Applications
        try:
            if not os.path.exists(self.settings.path):
                self._offer_settings_import()
            if sys.platform == "darwin":
                self._mac_permissions_guide()
        except Exception:  # a dialog must never keep the bot side from being wired
            log.exception("start-up dialog failed")
        self.window.root.after(50, self._late_init)
        if self.autostart:
            self.window.root.after(1100, self.start)

    def _offer_move_to_applications(self) -> bool:
        """First launch of the bundle from Downloads or elsewhere: offer to move it into
        /Applications (or ~/Applications when that is not writable) and relaunch it from
        there. Asked once; "No" is remembered in gui_state.json. Returns True when the bot is
        exiting to relaunch."""
        from tkinter import messagebox

        from firestone_bot import paths

        bundle = paths.bundle_path()
        if bundle is None or paths.in_applications(bundle):
            return False
        if self.window.gui_state.get("keep_outside_applications"):
            return False
        if not messagebox.askyesno(
            "Move to Applications?",
            "FirestoneBot is running from\n"
            f"{os.path.dirname(bundle)}\n\nMove it to the Applications folder and restart "
            "it from there? Your settings live in\n"
            f"{self.base}\nwhatever the app's location.",
            parent=self.window.root,
        ):
            self.window.gui_state["keep_outside_applications"] = True
            self.window._write_state()
            return False
        # A quarantined bundle runs translocated (read-only mount): copy it from where it
        # runs, then remove the copy the user launched (its original location) when allowed.
        origin = paths.original_bundle_path(bundle) if paths.is_translocated(bundle) else None
        for folder in paths.applications_dirs():
            dest = os.path.join(folder, os.path.basename(bundle))
            try:
                os.makedirs(folder, exist_ok=True)
                if os.path.exists(dest):
                    if not messagebox.askyesno(
                        "Replace?",
                        f"{dest} already exists. Replace it with this copy?",
                        parent=self.window.root,
                    ):
                        return False
                    shutil.rmtree(dest)
                if origin or paths.is_translocated(bundle):
                    shutil.copytree(bundle, dest, symlinks=True)
                else:
                    shutil.move(bundle, dest)
            except OSError as e:
                log.info("cannot move the bundle to %s: %s", folder, e)
                shutil.rmtree(dest, ignore_errors=True)
                continue
            log.info("bundle installed in %s (from %s)", dest, origin or bundle)
            leftover = None
            if origin and os.path.isdir(origin):
                try:
                    shutil.rmtree(origin)
                except OSError as e:
                    log.info("original bundle %s left in place: %s", origin, e)
                    leftover = origin
            if leftover:
                messagebox.showinfo(
                    "Moved to Applications",
                    f"FirestoneBot is now in {folder}. The copy in\n{os.path.dirname(leftover)}\n"
                    "could not be removed (macOS folder permission): delete it yourself.",
                    parent=self.window.root,
                )
            subprocess.Popen(["open", "-n", dest], start_new_session=True)
            self.window.request_exit()
            return True
        messagebox.showwarning(
            "Move failed",
            "Could not move the app into Applications; keep using it from here.",
            parent=self.window.root,
        )
        return False

    # -- user files (settings.ini next to the bot) -------------------------------------------
    def _offer_settings_import(self) -> None:
        """No settings.ini in the data folder (fresh manual download): look for one in the
        usual places and offer to copy it, never moving or overwriting anything. On macOS
        only the folder holding the .app is looked at, and only when that folder is not a
        protected one (Desktop, Documents, Downloads: reading them would trigger a privacy
        prompt); Workshop > Files & app imports from anywhere on an explicit click."""
        from tkinter import messagebox

        from firestone_bot import userfiles

        try:
            found = userfiles.find_candidates(self.base)
        except Exception:
            log.exception("settings search failed")
            found = []
        if not found:
            log.info("no settings.ini next to the bot and none found nearby")
            return
        best = found[0]
        more = f"\n\n({len(found) - 1} other folder(s) found; Workshop > Files & app imports any.)"
        if not messagebox.askyesno(
            "Import your settings?",
            "There is no settings.ini next to this bot, so defaults are in use.\n\n"
            f"Found one in:\n{best.label}\n\nCopy it here (with MapStartState.ini and "
            "gui_state.json when present)? The old folder is left untouched."
            + (more if len(found) > 1 else ""),
            parent=self.window.root,
        ):
            return
        self._import_from(best.folder)

    def import_settings(self) -> None:
        """Workshop > Files & app: pick a folder and copy the user files from it."""
        from tkinter import filedialog

        folder = filedialog.askdirectory(
            title="Folder holding your settings.ini", parent=self.window.root
        )
        if folder:
            self._import_from(folder)

    def _import_from(self, folder: str) -> None:
        from tkinter import messagebox

        from firestone_bot import userfiles

        try:
            copied, skipped = userfiles.import_user_files(folder, self.base)
        except Exception as e:
            log.exception("import from %s failed", folder)
            messagebox.showerror("Import failed", str(e), parent=self.window.root)
            return
        log.info("imported %s from %s (skipped %s)", copied, folder, skipped)
        if not copied:
            messagebox.showinfo(
                "Nothing imported",
                "No settings.ini in that folder"
                if not skipped
                else f"Already present here, not overwritten: {', '.join(skipped)}",
                parent=self.window.root,
            )
            return
        if "settings.ini" in copied:
            try:
                self.window.binder.reload()
            except Exception:
                log.exception("reload after import failed")
        text = f"Copied {', '.join(copied)} from {folder}."
        if skipped:
            text += f"\nAlready here, kept as is: {', '.join(skipped)}."
        if "gui_state.json" in copied:
            text += "\nWindow layout applies at next start."
        messagebox.showinfo("Settings imported", text, parent=self.window.root)

    def _late_init(self) -> None:
        """Import and wire the bot side once the window is on screen."""
        if self.runner is not None:
            return
        from firestone_bot.game import Game
        from firestone_bot.platform import input as inp
        from firestone_bot.runner import Runner

        inp.prepare()  # macOS: pynput layout lookups on the Tk (main) thread, see mac/pynput_fix
        self.game = Game(self.settings, status_cb=self._status)
        self.game.click_hook = self._overlay_avoid
        self.game.map_state_path = os.path.join(self.base, "MapStartState.ini")
        self.runner = Runner(self.settings, self.game)
        self.runner.on_finished = lambda: self.window.root.after(0, self._run_finished)
        self.window.on_env_restored = self._raise_window
        self._install_hotkey()
        self._install_guard()
        self.window.root.after(100, self.present)
        self.window.root.after(2000, self._update_cleanup)
        self.window.root.after(2500, self._announce_previous)
        self.window.root.after(2800, self._privacy_notice)
        self.window.root.after(3000, lambda: self._auto_check_updates(first=True))
        self.window.root.after(60_000, self._update_tick)

    def _run_finished(self) -> None:
        self._overlay_stop()
        self._banners_stop()
        if self._guard is not None:
            self._guard.disarm()
        self.window.root.after(150, self.present)

    def present(self) -> None:
        """While the bot is idle: game window in front (restored if minimised), then the bot
        window on top of it, so the user sees both."""
        if self.runner is not None and self.runner.running:
            return
        from firestone_bot.platform.window import GameWindowNotFound, activate, find_game_window

        try:
            activate(find_game_window())
        except GameWindowNotFound:
            pass
        root = self.window.root
        root.after(120, self._raise_window)

    def _raise_window(self) -> None:
        root = self.window.root
        try:
            if root.state() == "iconic":
                root.deiconify()
            root.lift()
            root.attributes("-topmost", True)
            root.after(400, lambda: root.attributes("-topmost", False))
            root.focus_force()
        except Exception:
            log.debug("raise window failed", exc_info=True)

    # -- callbacks --------------------------------------------------------------------------
    def _status(self, text: str) -> None:
        self.window.post_status(text)
        if self._overlay is not None:
            rect = self.game.window.client if self.game is not None and self.game.window else None
            self.window.post_call(lambda: self._overlay_update(text, rect))

    # -- activity overlay over the game (gui/overlay.py) ------------------------------------
    def _overlay_update(self, text: str, rect) -> None:
        if self._overlay is None:
            return
        if rect is not None:
            self._overlay.set_game_rect(rect)
        self._overlay.push(text)

    def _overlay_avoid(self, sx: int, sy: int) -> None:
        """Bot thread, before a click: when the overlay sits over the target pixel, hide it and
        wait until it is gone (belt and braces over the click-through window flags, which the
        owner saw fail on the research claim button under the panel, 2026-09-06)."""
        ov = self._overlay
        if ov is None or ov.click_through or not ov.covers(sx, sy):
            return
        done = threading.Event()

        def hide() -> None:
            try:
                ov.hide_briefly()
            finally:
                done.set()

        self.window.post_call(hide)
        done.wait(0.5)
        time.sleep(0.25)  # let the window server actually remove the panel before the click
        log.info("overlay hidden for a click under it at (%s, %s)", sx, sy)

    def _overlay_start(self) -> None:
        if not self.settings.flag("Overlay"):
            return
        if self._overlay is None:
            from firestone_bot.gui.overlay import GameOverlay

            self._overlay = GameOverlay(self.window.root)
        self._overlay.lines.clear()
        try:
            self._overlay.show()
        except Exception:
            log.exception("overlay failed to show")
            self._overlay = None

    def _overlay_stop(self) -> None:
        if self._overlay is not None:
            self._overlay.hide()

    def start(self) -> None:
        self._late_init()
        if self.runner.running:
            return
        self.game.dry_run = False
        self._overlay_start()
        if self._guard is not None and self.settings.flag("MouseGuard"):
            self._guard.arm()
        self._banners_start()
        self._game_in_front()  # before the first capture of the run
        self.runner.start()
        self.window.set_bot_state("running")

    def _game_in_front(self) -> None:
        """Tk thread: the game window in front of the bot's for the run (the idle
        presentation keeps the bot window on top; the worker thread cannot always take
        the foreground away from it, 2026-09-07)."""
        from firestone_bot.platform.window import GameWindowNotFound, activate, find_game_window

        try:
            self.window.root.attributes("-topmost", False)
            activate(find_game_window())
            self.window.root.lower()
        except GameWindowNotFound:
            pass
        except Exception:
            log.debug("game in front failed", exc_info=True)

    def dry_run(self) -> None:
        self._late_init()
        if self.runner.running:
            return
        self.game.dry_run = True
        self._overlay_start()
        self.runner.start()
        self.window.set_bot_state("dry run (no input)")

    def stop(self) -> None:
        if self.runner is None:
            return
        self.runner.stop()
        self.window.set_bot_state("stopping...")

    def exit(self) -> None:
        """Called on the Tk thread from the window's exit path, before settings are flushed:
        stop the runner and wait briefly so the bot thread's own settings.save() is over."""
        if self.runner is None:
            if self._hotkey_listener:
                self._hotkey_listener.stop()
            return
        self.runner.stop()
        # only queued (the heartbeat thread sends it); run() gives it 2 s after mainloop
        self.game.heartbeat("Exit Bot", is_stop=True, important=True)
        self._exit_heartbeat = True
        t = self.runner.thread
        if t and t.is_alive():
            t.join(timeout=3)
        if self._hotkey_listener:
            self._hotkey_listener.stop()

    def self_test(self, restore: bool = False) -> dict[str, str]:
        from firestone_bot import report
        from firestone_bot.platform import capture, process
        from firestone_bot.platform.window import GameWindowNotFound, activate, find_game_window

        out = {"dpi": self.dpi_mode}
        if sys.platform == "darwin":
            from firestone_bot.platform.mac import permissions

            missing = permissions.missing()
            if missing:
                out["window"] = (
                    "macOS permission missing: "
                    + ", ".join(missing)
                    + f" ({permissions.SETTINGS_HINT})"
                )
                out.update(platform="-", client="-", scale="-", capture="-", input="-")
                return out
        try:
            win = find_game_window()
        except GameWindowNotFound:
            if process.find_game_process() is None:
                installs = ", ".join(process.installed_platforms()) or "none found"
                out.update(
                    window=f"game not running (installs: {installs}); START launches it",
                    platform="-",
                    client="-",
                    scale="-",
                    capture="-",
                )
            else:
                out.update(
                    window="game starting (no window yet)",
                    platform="-",
                    client="-",
                    scale="-",
                    capture="-",
                )
            return out
        restored = False
        if win.client.w == 0 and restore:  # minimised: bring it back to run the checks
            activate(win)
            time.sleep(0.6)
            win = find_game_window()
            restored = True
        if win.client.w == 0 or win.client.h == 0:
            out.update(
                window="game window minimised (Re-check restores it; START does too)"
                if not restore
                else "game window minimised and could not be restored",
                platform=process.detect_platform(win.exe),
                client="-",
                scale="-",
                capture="-",
            )
            return out
        if sys.platform == "darwin":
            from firestone_bot.platform.window import pixels_per_point

            out["dpi"] = (
                f"macOS, {pixels_per_point():g} px per point (capture in pixels, input in points)"
            )
        out.update(report.window_fields(win))
        t0 = time.perf_counter()
        try:
            img = capture.grab(win.client)
            out["capture"] = (
                f"OK {img.shape[1]}x{img.shape[0]} in {1000 * (time.perf_counter() - t0):.0f} ms"
            )
        except Exception as e:  # noqa: BLE001
            out["capture"] = f"FAILED: {e}"
        out["input"] = (
            "pynput CGEvent, Accessibility granted (move test happens in the dry run trace)"
            if sys.platform == "darwin"
            else "pynput SendInput (move test happens in the dry run trace)"
        )
        # in the log when it changes: a report sent after the game closed still has it
        report.note_environment(out)
        if restored:
            out["window"] += " (restored from minimised)"
        return out

    # -- self-update (firestone_bot.update) --------------------------------------------------
    UPDATE_CHECK_INTERVAL_S = 24 * 3600

    def _update_cleanup(self) -> None:
        """Remove the staging dir a previous update left next to the install."""
        from firestone_bot import update

        threading.Thread(target=update.cleanup, name="update-cleanup", daemon=True).start()

    def _announce_previous(self) -> None:
        """Right after an update: say that the old version is one click away."""
        from firestone_bot import update

        marker = update.previous_marker()
        if not marker or marker.get("replaced_by") != update.__version__:
            return
        self.window.show_update(
            f"Updated to {update.__version__}. Version {marker.get('version')} is kept: "
            "Workshop > Files & app restores it in one click.",
            None,
        )
        self.window.root.after(30_000, lambda: self.window.show_update("", None))

    def rollback_update(self) -> None:
        """Workshop > Files & app: swap FirestoneBot.previous back in and restart."""
        from tkinter import messagebox

        from firestone_bot import update

        if self.runner is not None and self.runner.running:
            messagebox.showinfo(
                "Restore", "Stop the bot first, then restore.", parent=self.window.root
            )
            return
        prev = update.previous_version()
        if prev is None:
            messagebox.showinfo("Restore", "No previous version is kept.", parent=self.window.root)
            return
        if not messagebox.askyesno(
            "Restore previous version",
            f"Go back to version {prev}? The bot closes, the program files are swapped back "
            f"(your settings.ini stays), and version {update.__version__} is kept in its place "
            "so you can return to it the same way.",
            parent=self.window.root,
        ):
            return
        try:
            update.rollback()
        except Exception as e:
            log.exception("rollback failed")
            messagebox.showerror("Restore failed", str(e), parent=self.window.root)
            return
        self.window.request_exit()

    def _update_tick(self) -> None:
        if time.monotonic() - self._update["last"] > self.UPDATE_CHECK_INTERVAL_S:
            self._auto_check_updates()
        self.window.root.after(60_000, self._update_tick)

    PRIVACY_SEEN = "privacy_notice_shown"  # gui_state.json: the notice was closed once
    PRIVACY_GRACE_MS = 60_000  # until then, the start-up check waits this long after the notice

    def _auto_check_updates(self, first: bool = False) -> None:
        """The start-up (`first`) and daily checks; Workshop > Files & app > Check for updates
        automatically turns them off (the button still checks). While the privacy notice has
        never been closed, the start-up check waits PRIVACY_GRACE_MS: the policy is shown, and
        the switch can be turned off, before anything goes out by itself."""
        if not self.settings.flag("AutoUpdateCheck"):
            return
        if first and not self.window.gui_state.get(self.PRIVACY_SEEN):
            self._update["last"] = time.monotonic()  # the daily tick waits as well
            self.window.root.after(self.PRIVACY_GRACE_MS, self._auto_check_updates)
            return
        self.check_updates()

    def _privacy_notice(self) -> None:
        """What the bot sends, in the top banner with a button to the privacy policy, until the
        user closes it once (gui_state.json). SignPath's terms ask for the policy to be shown
        at installation, and the zip has none. It waits behind an update notice and never
        blocks: an unattended --start run goes on, and the notice is there when someone looks."""
        from firestone_bot.gui.help_text import PRIVACY_NOTICE

        win = self.window
        if not win.gui_state.get(self.PRIVACY_SEEN):
            win.show_notice(PRIVACY_NOTICE, "Privacy policy", win.open_privacy, self.PRIVACY_SEEN)

    def check_updates(self, manual: bool = False) -> None:
        """Query GitHub on a worker thread; show the banner when a newer release exists."""
        from firestone_bot import update

        if self._update["busy"]:
            return
        self._update["last"] = time.monotonic()
        win = self.window

        def worker():
            try:
                rel = update.check_latest()
            except update.UpdateError as e:
                msg = str(e)
                log.info("update check: %s", msg)
                if manual:
                    win.post_call(lambda: win.show_update(f"Update check failed: {msg}", None))
                return
            if update.is_newer(rel.version):
                self._update["release"] = rel
                self._update["payload"] = None
                frozen = update.install_target() is not None
                text = f"Version {rel.version} is available (you run {update.__version__})."
                if not frozen:
                    text += " Running from source: update with git pull."
                win.post_call(
                    lambda: win.show_update(
                        text, "Update" if frozen else "Open releases page", "warn"
                    )
                )
            elif manual:
                win.post_call(
                    lambda: win.show_update(
                        f"You run the latest version ({update.__version__}).", None, "ok"
                    )
                )
                win.root.after(8000, lambda: win.show_update("", None))

        threading.Thread(target=worker, name="update-check", daemon=True).start()

    def install_update(self) -> None:
        """Download + verify on a worker thread, then ask before swapping and restarting."""
        import webbrowser
        from tkinter import messagebox

        from firestone_bot import update

        rel = self._update["release"]
        if rel is None or self._update["busy"]:
            return
        if self._update["payload"] is not None:
            self._ask_install()  # already downloaded: the banner button installs
            return
        target = update.install_target()
        if target is None:
            webbrowser.open(rel.page)
            return
        if self.runner is not None and self.runner.running:
            messagebox.showinfo(
                "Update", "Stop the bot first, then update.", parent=self.window.root
            )
            return
        from firestone_bot.gui.update_dialog import UpdateDialog

        UpdateDialog(
            self.window.root,
            title="Update available",
            headline=f"Version {rel.version} is available",
            subtitle=f"You run {update.__version__}. The download is verified (SHA256) and "
            "the bot asks again before installing.",
            notes=rel.notes,
            buttons=[
                ("Download", self._download_update, True),
                ("Release page", lambda: webbrowser.open(rel.page), False),
                ("Later", None, False),
            ],
        )

    def _download_update(self) -> None:
        """Download + verify on a worker thread, then offer to install."""
        from firestone_bot import update

        rel = self._update["release"]
        if rel is None or self._update["busy"]:
            return
        target = update.install_target()
        self._update["busy"] = True
        win = self.window

        def worker():
            nonlocal rel
            try:
                if not (rel.asset_url and rel.checksums_url):
                    # read before this system's archive was there (the macOS one can join a
                    # release later than the others): ask GitHub again
                    rel = self._update["release"] = update.check_latest()
                tmp = os.path.join(update.staging_dir(target), "download")
                win.post_call(lambda: win.show_update(f"Downloading {rel.version}…", None))

                def progress(done, total):
                    pct = f" {100 * done // total} %" if total else f" {done // 1_000_000} MB"
                    win.post_call(lambda: win.show_update(f"Downloading {rel.version}…{pct}", None))

                archive = update.download(rel, tmp, progress)
                win.post_call(lambda: win.show_update("Checksum OK, unpacking…", None))
                payload = update.extract(archive, os.path.join(update.staging_dir(target), "new"))
                self._update["payload"] = payload
                win.post_call(self._ask_install)
            except Exception as e:
                msg = str(e)
                log.exception("update failed")
                win.post_call(lambda: win.show_update(f"Update failed: {msg}", "Retry", "err"))
            finally:
                self._update["busy"] = False

        threading.Thread(target=worker, name="update-download", daemon=True).start()

    def _ask_install(self) -> None:
        """The archive is unpacked: green banner and a modal to install now or later."""
        from firestone_bot.gui.update_dialog import UpdateDialog

        rel = self._update["release"]
        self.window.show_update(
            f"Version {rel.version} is downloaded and verified.", "Install and restart", "ok"
        )
        UpdateDialog(
            self.window.root,
            title="Install update",
            headline=f"Install version {rel.version}?",
            subtitle="The bot closes, the new version replaces the program files (your "
            "settings.ini and counters stay) and starts again. The current version is kept "
            "for a one-click rollback (Workshop > Files & app).",
            notes=rel.notes,
            buttons=[("Install and restart", self._install_now, True), ("Later", None, False)],
        )

    def _install_now(self) -> None:
        from firestone_bot import update

        rel, payload = self._update["release"], self._update["payload"]
        if self.runner is not None and self.runner.running:
            self.window.show_update(
                "Stop the bot first, then install.", "Install and restart", "warn"
            )
            return
        try:
            update.apply(payload, new_version=rel.version)
        except Exception as e:
            log.exception("update apply failed")
            self.window.show_update(f"Update failed: {e}", "Retry", "err")
            return
        self.window.request_exit()

    # -- macOS notification banners: closed while the bot runs (they sit under its clicks) ---
    def _banners_start(self) -> None:
        if sys.platform != "darwin" or not self.settings.flag("CloseNotifications"):
            return
        if self._banners_stop_event is not None:
            return
        from firestone_bot.platform.mac import notifications

        stop = threading.Event()
        self._banners_stop_event = stop

        def worker() -> None:
            while not stop.wait(1.0):
                try:
                    if notifications.close_banners():
                        self.window.post_status("Closed a notification banner over the game")
                except Exception:
                    log.debug("banner check failed", exc_info=True)

        threading.Thread(target=worker, name="banner-closer", daemon=True).start()

    def _banners_stop(self) -> None:
        if self._banners_stop_event is not None:
            self._banners_stop_event.set()
            self._banners_stop_event = None

    # -- Win+Esc exit hotkey (AHK ~*#$Esc) ---------------------------------------------------
    # -- input guard: pause when the user takes the mouse (inputguard.py) --------------------
    def _install_guard(self) -> None:
        if self._guard is not None:
            return
        from firestone_bot.inputguard import InputGuard

        guard = InputGuard(self._on_user_input)
        if not guard.start():
            self.window.post_status("Mouse guard unavailable (input listeners failed to start)")
            return
        self._guard = guard
        self.game.guard_check = guard.check
        self.game.input_pending = guard.pending

    def _on_user_input(self, guard) -> str:
        """Bot thread: show the pause pop-up on the Tk thread, wait for its decision."""
        done = threading.Event()
        decision = {"value": "restart"}

        def decide(value: str) -> None:
            decision["value"] = value
            done.set()

        def open_dialog() -> None:
            from firestone_bot.gui.pause_dialog import PauseDialog

            try:
                PauseDialog(self.window.root, guard, decide)
            except Exception:
                log.exception("pause dialog failed")
                decide("restart")

        self.window.post_call(open_dialog)
        while not done.wait(0.2):
            if self.game.stop_event.is_set():  # Stop pressed meanwhile: let sleep() unwind
                self.window.post_call(self._close_pause_dialogs)
                return "continue"
        if decision["value"] == "stop":
            # same path as the Stop button: the stop event makes the bot's next wait raise
            # BotStopped, so "continue" simply lets the guard hand control back to sleep()
            self.window.post_call(self.stop)
            self.game.stop_event.wait(2)
            return "continue"
        return decision["value"]

    def _close_pause_dialogs(self) -> None:
        for w in self.window.root.winfo_children():
            if w.winfo_class() == "Toplevel" and w.title() == "Firestone bot paused":
                w.destroy()

    def _install_hotkey(self) -> None:
        if self._hotkey_listener is not None:
            return
        try:
            from pynput import keyboard
        except Exception:  # noqa: BLE001
            return
        pressed: set = set()

        def on_press(key):
            pressed.add(key)
            if key == keyboard.Key.esc and (
                keyboard.Key.cmd in pressed
                or keyboard.Key.cmd_l in pressed
                or keyboard.Key.cmd_r in pressed
            ):
                self.window.request_exit()

        def on_release(key):
            pressed.discard(key)

        self._hotkey_listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        self._hotkey_listener.daemon = True
        self._hotkey_listener.start()

    def run(self) -> None:
        # start-up dialogs shortly after the first frame, then the bot side (game to front);
        # START / DRY RUN also wire it on demand
        self.window.root.after(400, self._startup_dialogs)
        self.window.run()
        if self._exit_heartbeat:
            from firestone_bot.features import heartbeat

            heartbeat.flush(2.0)


def main(autostart: bool = False) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logfile.handler(base_dir())],  # one file a day, 7 days kept
    )
    _log_launch_context()
    # old captures go at start too, not only when a new one is written
    from firestone_bot.game import prune_diagnostics

    prune_diagnostics(os.path.join(base_dir(), "diagnostics"))
    app = App(autostart=autostart)
    _start_stall_watchdog(app)
    app.run()
    return 0


STALL_AFTER_S = 8.0  # the UI thread ticks every 150 ms; Windows says "Not Responding" at 5 s


def _start_stall_watchdog(app: App) -> None:
    """Write the stack of every thread to the log when the window stops responding.

    Several users reported the 0.3.23 launcher as "Not Responding" right after it opened
    (2026-09-15), on machines where it could not be reproduced; a hang leaves nothing in the
    log, so the next one must describe itself: whatever the UI thread is stuck in, and what
    the other threads were doing, dumped once, then again every minute while it lasts."""
    import threading
    import traceback

    def watch() -> None:
        reported = 0.0
        while True:
            time.sleep(1.0)
            stalled = time.monotonic() - app.window.last_tick
            if stalled < STALL_AFTER_S or time.monotonic() - reported < 60:
                continue
            reported = time.monotonic()
            names = {t.ident: t.name for t in threading.enumerate()}
            lines = [f"UI thread silent for {stalled:.0f} s; stacks of every thread:"]
            for ident, frame in sys._current_frames().items():
                lines.append(f"--- thread {names.get(ident, '?')} ({ident})")
                lines.extend(line.rstrip() for line in traceback.format_stack(frame))
            log.error("\n".join(lines))

    threading.Thread(target=watch, name="stall-watchdog", daemon=True).start()


def _log_launch_context() -> None:
    """One line saying who started the bot: after a silent end it is the first question (a
    night run started from the Claude app ended with that app's update, 2026-09-11)."""
    try:
        import psutil

        chain = []
        parent = psutil.Process().parent()
        while parent is not None and len(chain) < 4:
            chain.append(parent.name())
            parent = parent.parent()
        how = "detached from its launcher" if "--detached" in sys.argv else "in place"
        # a launcher that returns at once (Start-Process, a script) is gone by now
        who = " <- ".join(chain) or f"a program that already exited (pid {os.getppid()})"
        log.info("started by %s (%s)", who, how)
    except Exception:  # informational only
        log.debug("launch context unavailable", exc_info=True)
