"""The main cycle: literal port of MainScript() in firestone-bot.ahk.

Runs in a worker thread; the GUI (or the CLI) owns the stop event. Timers (arena every 6 h,
game restart every RestartGameTime hours) and the end-of-cycle delay are reproduced as-is.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time

from firestone_bot import daily, report, stats
from firestone_bot.features import (
    alchemist,
    arena,
    battle_pass,
    big_close,
    check_mail,
    christmas_event,
    claim_beer,
    claim_engineer,
    claim_events,
    claim_rituals,
    event_watch,
    exotic_merchant,
    game_launch,
    go_map,
    guardian,
    guardian_chaos,
    guild,
    hero_upgrade,
    main_menu,
    map_align,
    map_redeem,
    map_start,
    meteorite,
    open_chests,
    open_town,
    quests,
    research,
    restart_game_routine,
    scarab,
    scarab_token,
    shop,
)
from firestone_bot.features.heartbeat import send_heartbeat
from firestone_bot.foreground import BACK, FRONT, GONE, ForegroundGuard
from firestone_bot.game import BotStopped, Game, GameNotInFront, ScreenNotReached, StepAborted
from firestone_bot.inputguard import UserInterrupted
from firestone_bot.platform import capture, process
from firestone_bot.platform.types import GameWindowNotFound
from firestone_bot.settings import Settings
from firestone_bot.vision import atlas, layouts

log = logging.getLogger("firestone_bot.runner")

LAUNCH_RETRY_S = 600  # the game did not start: next try (the bot no longer stops)
END_OF_CYCLE_DELAYS = {"0": 0, "30": 30, "60": 60, "90": 90, "120": 120, "300": 300, "600": 600}


def _ms() -> int:
    return int(time.monotonic() * 1000)


def fmt_duration(ms: float) -> str:
    """12m34s / 1h02m style duration for the cycle status line."""
    s = int(ms // 1000)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}h{m:02d}m"
    return f"{m}m{sec:02d}s"


class _Timed:
    def __init__(self, runner: Runner, name: str) -> None:
        self.runner, self.name = runner, name

    def __enter__(self):
        self.t0 = _ms()

    def __exit__(self, *exc):
        self.runner.sections[self.name] = self.runner.sections.get(self.name, 0) + _ms() - self.t0
        return False


class Runner:
    def __init__(self, settings: Settings, game: Game) -> None:
        self.settings = settings
        self.g = game
        self.stop_event = game.stop_event
        self.thread: threading.Thread | None = None
        self.cycles = 0
        self.max_cycles = 0  # 0 = forever (AHK); tools set 1 for a single dry-run cycle
        self.sections: dict[str, int] = {}  # ms per cycle section, see _timed()
        self._style_misses = 0
        self._style_seen: str | None = None  # interface style of the previous cycle
        self.on_finished = None  # optional callback, called from the worker when a run ends
        game.heartbeat_cb = self._heartbeat
        if getattr(game, "front_guard", None) is None and ForegroundGuard.supported():
            # Windows: no click or key while the game is not in front (foreground.py)
            game.front_guard = ForegroundGuard()

    # -- lifecycle ------------------------------------------------------------------------
    def _heartbeat(self, msg: str, is_stop: bool, important: bool) -> None:
        send_heartbeat(self.settings, msg, is_stop, important)

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run, name="firestone-bot", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()

    @property
    def running(self) -> bool:
        return bool(self.thread and self.thread.is_alive())

    def _run(self) -> None:
        try:
            self.main_script()
        except BotStopped:
            self.g.status("Stopped")
        except Exception:  # informational only
            log.exception("cycle crashed")
            self.g.status("Crashed, see log")
        finally:
            capture.close()  # per-thread mss instance (GDI objects)
            if self.on_finished is not None:
                try:
                    self.on_finished()
                except Exception:
                    log.exception("on_finished callback failed")

    # -- MainScript() -----------------------------------------------------------------------
    def _timed(self, name: str):
        """Context manager: accumulate the duration of a cycle section (logged at cycle end)."""
        return _Timed(self, name)

    def _log_sections(self, g: Game) -> None:
        """One line per cycle with where the time went, and what the fast timing saved."""
        if self.sections:
            parts = ", ".join(f"{k} {fmt_duration(v)}" for k, v in self.sections.items())
            saved = g.stats.get("wait_saved_ms", 0.0)
            extra = f"; fast timing saved {fmt_duration(saved)}" if saved else ""
            g.status(f"Cycle sections: {parts}{extra}")
        self.sections.clear()
        g.stats.clear()

    def _progress_checks(self) -> None:
        """Read the account level on the main screen (skipped once everything is unlocked)."""
        g = self.g
        if g.progress is None:
            from firestone_bot.progress import Progress

            folder = os.path.dirname(os.path.abspath(g.map_state_path))
            g.progress = Progress.load(os.path.join(folder, "progress.json"))
        if not g.progress.need_account_check():
            return
        gating = g.progress.gating_account_check()
        # A closing dialog (the settings window of the main-menu check), a toast or the end
        # of the last cycle's animation can still cover the avatar: read again for 2 s. Once
        # everything is unlocked the read only feeds the dashboard: one try, and a miss is
        # left for the next refresh.
        level = None
        for attempt in range(5 if gating else 1):
            if attempt:
                g.sleep(500)
            level = g.read_number(atlas.ACCOUNT_LEVEL_REGION)
            if level is not None:
                break
        known = g.progress.account_level
        g.progress.set_account_level(level)
        if level is not None:
            if level != known:
                g.status(f"Account level {level}")
            return
        if not gating:
            return  # nothing depends on it any more, the next refresh will read it
        self._save_level_diagnostic()
        if known is None:
            g.status("Account level: not readable on the avatar, no feature is skipped")
        else:
            g.status(f"Account level: not readable now, keeping {known} from the last read")

    def _save_level_diagnostic(self) -> None:
        """Keep the avatar region of a failed read next to progress.json (account-level-miss.png)."""
        g = self.g
        try:
            from firestone_bot.platform import capture
            from firestone_bot.platform.types import Rect

            folder = os.path.dirname(os.path.abspath(g.map_state_path))
            vp = g._viewport()
            x1, y1, x2, y2 = atlas.ACCOUNT_LEVEL_REGION
            sx1, sy1 = vp.to_screen(x1, y1, (0.0, 0.0))  # same anchor as read_number
            sx2, sy2 = vp.to_screen(x2, y2, (0.0, 0.0))
            img = capture.grab(Rect(sx1, sy1, sx2 - sx1, sy2 - sy1))
            capture.save_png(img, os.path.join(folder, "account-level-miss.png"))
        except Exception:  # informational only
            log.debug("level diagnostic not saved", exc_info=True)

    def main_script(self) -> None:
        g, s = self.g, self.settings
        self._last_arena = 0
        self._last_restart = _ms()
        self._last_request = 0
        self._launch_failures = 0
        self._restart_ms = float(s.get("RestartGameTime") or 0) * 3600000
        guard = getattr(g, "front_guard", None)
        if guard is not None:
            guard.reset()
        # Game.vars outlives a Stop: the bag's first visit of each run tries every chest, the
        # map says again how its missions are found, and its alignment tries again (a Stop
        # during a search beyond the edge leaves the map dragged: it looks higher up for it)
        for key in (
            open_chests.FULL_CHECK_KEY,
            map_start.WAY_KEY,
            map_align.RECOVERY_OFF,
            map_align.ALIGN_OFF,
        ):
            g.vars.pop(key, None)
        while True:  # loop:
            try:
                if self._cycle() is False:
                    return
            except UserInterrupted:
                g.status("New cycle requested after mouse / keyboard activity")
                self._back_to_main_screen()
            except GameNotInFront:
                if self._wait_for_front():
                    self._back_to_main_screen()

    def _launch_failed(self, g: Game) -> bool:
        """The game did not start: wait and try again rather than stop, unless it is a dry
        run, a run of N cycles or no store is known. A store can hold a launch for a while (an update, a window of its own): on
        2026-09-29 the bot stopped at 12:39 and the game was back at 12:56."""
        s = self.settings
        if (
            g.dry_run  # never launches the game: a retry cannot succeed
            or self.max_cycles  # a run of N cycles (tools) ends
            or process.choose_platform(s.get("GamePlatform"), s.get("LastPlatform")) is None
        ):
            g.status("The game could not be started; stopping")
            return False
        self._launch_failures = getattr(self, "_launch_failures", 0) + 1
        if self._launch_failures == 1:
            g.heartbeat(
                f"Game could not be started, next try in {LAUNCH_RETRY_S // 60} min",
                important=True,
            )
        closed = ""
        if process.find_game_process() is not None:
            # up, but its start screen never came: the next cycle would run on the loading
            # screen (ensure_game_running only checks the window), so it launches afresh
            process.kill_game()
            closed = " (the game is closed first: its start screen did not come)"
        g.status(f"The game could not be started; next try in {LAUNCH_RETRY_S // 60} min{closed}")
        try:
            g.sleep(LAUNCH_RETRY_S * 1000)
        except UserInterrupted:
            pass  # no game on screen to go back to: the next cycle launches it
        return True

    def _back_to_main_screen(self) -> None:
        """After a pause ended in "new cycle": close whatever is open, reach the main screen.
        The user may touch the mouse again meanwhile: each pause is handled here too."""
        g = self.g
        for _ in range(3):
            try:
                g.focus()
                big_close.big_close(g)
                big_close.big_close(g)
                main_menu.main_menu(g)
                return
            except UserInterrupted:
                continue
            except GameWindowNotFound:
                # paused while the game was closed (a restart): the run crashed here
                # (owner, 2026-10-22); the next cycle launches the game
                g.status("No game window after the pause; the next cycle starts the game")
                return
            except GameNotInFront:
                # out of the front again (or gone): nothing was sent, and the next cycle
                # meets it at its first input, or before a restart, and waits again (the
                # guard said why, once)
                return
        g.status("Could not reach the main screen after the pause; the cycle starts anyway")

    def _wait_for_front(self) -> bool:
        """After GameNotInFront: wait, sending nothing, until the game window is in front
        again (True: back to the main screen, then a new cycle). False when the game window
        is gone (the next cycle launches the game) or a game restart is due (scheduled, or
        asked for by a feature) and can clear what is in front (the next cycle does it: a
        hung game shows a ghost window that never comes to the front). A restart cannot move
        another program's window, and the relaunched game's start button is never clicked
        while it is in front, so that restart waits for the end of the episode (the next
        cycle finds it due, _restart_waits_for_front). Stop ends the wait (BotStopped); a
        new cycle chosen in the mouse guard's pop-up too, also while the poll waits for a
        game it restored from the taskbar."""
        g = self.g
        guard = getattr(g, "front_guard", None)
        if guard is None:
            return True
        postponed = False
        while True:
            try:
                g.sleep(guard.POLL_MS)
                state = guard.poll(g)
            except UserInterrupted:
                return True
            if state == FRONT:
                return True
            if state == GONE:
                return False
            if self.settings.flag("RestartGame") and (
                g.vars.get("restart_requested") or self._due(g, quiet=True)
            ):
                if guard.restart_helps(g):
                    g.status("The game restart is due: restarting the game meanwhile")
                    return False
                if not postponed:
                    postponed = True
                    g.status(
                        "The game restart is due; it is done once the game is in front (a "
                        "restart would not remove what is in front)"
                    )

    def _restart_waits_for_front(self, g, requested: str) -> None:
        """Before a game restart: with another program's window in front, the relaunched
        game's start button would never be clicked (nothing is sent while the game is not in
        front), and Epic leaves the game on its start screen until the next restart while
        Steam's launch kills it again and again (review 2026-10-28). So the restart waits for
        the game to be in front: GameNotInFront takes the runner to _wait_for_front, and a
        feature's request is kept for the cycle that finds the game there. A hung game or a
        dialog of the game is what a restart clears (restart_helps): it goes ahead, and so
        does a restart of a game whose window is gone. Windows only (the guard), never in a
        dry run."""
        guard = getattr(g, "front_guard", None)
        if guard is None or g.dry_run or guard.poll(g) != BACK or guard.restart_helps(g):
            return
        if requested:
            g.vars["restart_requested"] = requested
        raise GameNotInFront("the game restart waits for the game to be in front")

    def _step(self, name: str, fn, town: bool = False) -> None:
        """Run one feature of the cycle. A feature whose screen is not reached, or that
        fails, is skipped: the bot goes back to the main screen (and reopens the town for
        a town feature) and the cycle carries on with the next step (owner, 2026-09-08).

        A town feature only runs while the town screen is really on display: it clicks its
        building by position on it, and a cycle whose T never opened the town (an animation
        was playing) walked into the settings window and its "Patch notes" button while it
        believed it was in the tavern (owner, 2026-09-09).

        Stop requests, the mouse-guard pause and a game that cannot be brought to the front
        (GameNotInFront: nothing may be clicked, not even by the recovery) still unwind the
        whole cycle."""
        g = self.g
        if town and not open_town.town_is_open(g) and not open_town.open_town(g):
            # something is in the way of the T key (a reward animation, or a panel a previous
            # step left open - the bag, 2026-09-09): clear the screen and try once more
            g.focus()
            main_menu.close_chooser(g)
            big_close.big_close(g)
            main_menu.main_menu(g)
            g.focus()
            if not open_town.open_town(g):
                g.status(f"{name}: the town is not open, step skipped")
                g.save_diagnostic(f"no-town-{name.lower().replace(' ', '-')}.png")
                return
        try:
            fn()
            return
        except (BotStopped, UserInterrupted, GameNotInFront):
            raise
        except ScreenNotReached as e:
            g.status(f"{name}: its screen ({e}) did not show, step skipped")
        except StepAborted as e:
            g.status(f"{name}: stopped ({e}), back to the main screen")
        except Exception:  # informational only
            log.exception("%s failed", name)
            g.status(f"{name}: failed ({sys.exc_info()[1]!r}), step skipped")
        g.save_diagnostic(f"step-{name.lower().replace(' ', '-')}.png")
        g.focus()
        main_menu.close_chooser(g)
        big_close.big_close(g)
        big_close.big_close(g)
        main_menu.main_menu(g)
        g.focus()
        if town:
            open_town.open_town(g)

    REQUEST_COOLDOWN_MS = 15 * 60 * 1000  # a restart a feature asked for, at most this often

    def _restart_request(self, g) -> str:
        """The reason a feature gave for restarting the game, once per cooldown: a restart
        that does not fix the problem must not turn into a restart loop."""
        reason = g.vars.pop("restart_requested", "")
        if not reason:
            return ""
        if self._last_request and _ms() - self._last_request < self.REQUEST_COOLDOWN_MS:
            g.status(f"Game restart asked for again ({reason}); ignored, one just happened")
            return ""
        return reason

    def _due(self, g, quiet: bool = False) -> bool:
        """Whether the game has been running for longer than RestartGameTime. The age of the
        game process is used when it can be read, so a game left running before the bot
        started is restarted on time (owner, 2026-09-10); otherwise the time since the last
        restart the bot did, like the AHK bot. `quiet`: no status line (the cycle that does
        the restart writes it)."""
        if self._restart_ms <= 0:
            return False
        uptime = process.game_uptime_s()
        if uptime is None:
            return _ms() - self._last_restart >= self._restart_ms
        if uptime * 1000 < self._restart_ms:
            return False
        if not quiet:
            g.status(f"Game restart: the game has been running for {fmt_duration(uptime * 1000)}")
        return True

    def restart_timing_snapshot(self, game_uptime_s: float | None, observed_at: float) -> dict:
        """Expose the clocks used by `_due` without probing or changing the runner.

        Callers supply the observed process age and monotonic observation time. Before
        `main_script` initializes the clocks, missing values stay unavailable rather
        than being replaced with a new interval or an invented elapsed time.
        """
        interval_ms = getattr(self, "_restart_ms", None)
        last_restart_ms = getattr(self, "_last_restart", None)
        elapsed = game_uptime_s
        source = "game" if elapsed is not None else "unavailable"
        if elapsed is None and last_restart_ms is not None:
            elapsed = max(0, int(observed_at * 1000) - last_restart_ms) / 1000
            source = "bot"
        return {
            "restart_elapsed_s": elapsed,
            "restart_interval_s": interval_ms / 1000 if interval_ms is not None else None,
            "restart_source": source,
        }

    @staticmethod
    def _note_environment(g: Game) -> None:
        """The game window and style in the log when they changed (bug reports)."""
        win = getattr(g, "window", None)
        if win is None or not win.client.w:
            return
        try:
            report.note_environment({**report.window_fields(win), "style": g.style})
        except Exception:  # informational only
            log.debug("environment not noted", exc_info=True)

    def _cycle(self) -> bool:
        """One pass of the AHK main loop. False = the bot stops."""
        g, s = self.g, self.settings
        cycle_start = _ms()
        g.vars["chests_opened"] = 0  # counted by open_chest_type, read by the exotic merchant
        requested = self._restart_request(g)
        if requested and not s.flag("RestartGame"):
            # a user with game restarts off had the game restarted once or twice a day for
            # the chaos rift, and found it no longer maximized (2026-10-22)
            g.status(
                f"Game restart asked for ({requested}), but game restarts are off: not restarted"
            )
            requested = ""
        if requested or (s.flag("RestartGame") and (s.flag("RestartGameTest") or self._due(g))):
            self._restart_waits_for_front(g, requested)
            if requested:
                g.status(f"Game restart: {requested}")
                self._last_request = _ms()
            else:
                g.status("Scheduled game restart (RestartGame): the game is closed and relaunched")
            g.heartbeat("Initiating 24h Game Restart", important=True)
            if not restart_game_routine.restart_game_routine(g):
                # no store known: do not ask again every cycle (the game's age stays due)
                self._restart_ms = 0
                g.status("Scheduled game restarts are off for this run")
            self._last_restart = _ms()
            if s.flag("RestartGameTest"):
                # "restart once at the next start" is a one-shot test switch: AHK left it
                # on and restarted at EVERY cycle (63 kill / relaunch in one night on the
                # Mac, 2026-09-06); the rework clears it after the test restart.
                s.set("RestartGameTest", "0")
                s.save()
                g.status("Game restart test done; RestartGameTest switched off")
        # Python-only: launch the game if it is closed, restore it if minimised
        if not game_launch.ensure_game_running(g):
            return self._launch_failed(g)
        self._launch_failures = 0
        g.focus()
        game_launch.note_window(g)
        with self._timed("main screen"):
            # do main screen sections
            g.heartbeat("Starting Bot", important=True)
            g.toast("Main Menu Check", "Checking to ensure we are on main screen at loop start", 2)
            reached = main_menu.main_menu(g)
            g.focus()
            if not reached and (s.get("InterfaceStyle") or "auto").strip().lower() == "auto":
                # Not on the main screen: a dialog's blue buttons would read as the new
                # style (the settings window did, 2026-09-08). Keep what is known.
                g.style = self._style_seen or "classic"
                g.status(f"Interface style: main screen not reached, assuming {g.style}")
            else:
                g.style = layouts.detect_style(
                    g, s.get("InterfaceStyle"), self._style_seen, self._style_misses
                )
            self._style_misses = (
                self._style_misses + 1
                if g.style == self._style_seen == "new" and not layouts.new_style_seen(g)
                else 0
            )
            self._style_seen = g.style
            g.status(f"Interface style: {g.style}")
            self._note_environment(g)
            self._progress_checks()
            # the Decorated Heroes auto switch alone also runs it: the events list is looked
            # at for the event's start (event_watch); so does the Christmas event's switch
            if (
                s.flag("Events")
                or daily.event_on(s)
                or event_watch.auto_on(s)
                or christmas_event.on(s)
            ):
                self._step("Events", lambda: claim_events.claim_events(g))
            if s.flag("BattlePass"):
                self._step("Battle pass", lambda: battle_pass.battle_pass(g))
            if s.flag("Quests"):
                g.heartbeat("ClaimQuests")
                self._step("Quests", lambda: quests.claim_quests(g))
            g.toast(
                "Main Menu Check",
                "Checking to ensure we are on main screen after claiming quests",
                2,
            )
            main_menu.main_menu(g)
            g.focus()
            # always: the shop visit also detects the daily reset (free mystery box)
            g.heartbeat("Shop")
            reset_before = s.get("LastTokenReset")
            self._step("Daily shop", lambda: shop.shop(g))
            event_step = daily.event_on(s) or event_watch.auto_on(s)
            if event_step and s.get("LastTokenReset") != reset_before:
                # A new game day: the Decorated Heroes check is due again (event_watch) and
                # looks at the events list before mail, the town and the guild spend with the
                # event's limits. The events step above goes by the reset the shop detected
                # last, hours late after a bot started hours after the reset (review
                # 2026-09-28). With the auto switch on and the event switch off, the look for
                # the event's start is due the same way: the event starts at the reset, and
                # the rest of the day's first cycle then spends with its limits (2026-09-29).
                self._step("Events", lambda: claim_events.claim_events(g))
            if s.flag("Mail"):
                g.heartbeat("CheckMail")
                self._step("Mail", lambda: check_mail.check_mail(g))
            if any(open_chests.bag_plan(s)):
                g.heartbeat("OpenChests")
                self._step("Open chests", lambda: open_chests.open_bag(g))
        with self._timed("town"):
            # start town section
            open_town.open_town(g)
            g.heartbeat("Guardian")
            self._step("Guardian", lambda: guardian.guardian(g), town=True)
            g.heartbeat("ClaimBeer")
            self._step("Tavern beer", lambda: claim_beer.claim_beer(g), town=True)
            if not g.locked("scarab"):
                g.heartbeat("ScarabToken")
                self._step("Scarab token", lambda: scarab_token.scarab_token(g), town=True)
                g.heartbeat("Scarab")
                self._step("Scarab game", lambda: scarab.scarab(g), town=True)
            if not s.flag("SkipOracle") and not g.locked("oracle"):
                g.heartbeat("ClaimRituals")
                self._step("Oracle rituals", lambda: claim_rituals.claim_rituals(g), town=True)
            # Engineer:
            if not s.flag("NoEng") and not g.locked("engineer"):
                g.heartbeat("ClaimEngineer")
                self._step("Engineer", lambda: claim_engineer.claim_engineer(g), town=True)
            # ExoticSection:
            if s.flag("SellEx") and exotic_merchant.wants_visit(g):
                g.heartbeat("ExoticMerchant")
                self._step("Exotic merchant", lambda: exotic_merchant.exotic_merchant(g), town=True)
            if s.flag("PVP") and not daily.arena_done(s) and not g.locked("arena"):
                now = _ms()
                if self._last_arena <= 0 or now - self._last_arena >= 6 * 60 * 60 * 1000:
                    g.heartbeat("Arena")
                    self._step("Arena", lambda: arena.arena(g), town=True)
                    self._last_arena = now
            if not s.flag("Alch") and not g.locked("alchemist"):
                g.heartbeat("Alchemist")
                self._step("Alchemist", lambda: alchemist.alchemist(g), town=True)
            # ResearchStart:
            if not s.flag("Research"):
                g.heartbeat("GoResearch")
                self._step("Research", lambda: research.go_research(g), town=True)
            if s.flag("MeteoriteResearch") and meteorite.due(g):
                self._step("Meteorite research", lambda: meteorite.visit(g), town=True)
            # FinishTown:
            big_close.big_close(g)
        with self._timed("guild"):
            if not s.flag("NoGuild"):
                self._step("Guild", lambda: guild.guild(g))
                if g.vars.pop("chaos_hits", 0) and s.flag("GuardianChaosUpgrades"):
                    # Python-only: spend the chaos-rift rewards on the guardians right away
                    self._step(
                        "Guardian chaos upgrades", lambda: guardian_chaos.upgrade_after_chaos(g)
                    )
        with self._timed("map"):
            # MapStartUp:
            if s.flag("MapMissions"):
                g.heartbeat("MapRedeem")

                def _map() -> None:
                    go_map.go_map(g)
                    map_align.align_map(g)
                    map_redeem.map_redeem(g)

                self._step("Map", _map)
        with self._timed("heroes"):
            # UpgradeHero:
            if not s.flag("NoHero"):
                g.heartbeat("HeroUpgrade")
                self._step("Hero upgrades", lambda: hero_upgrade.hero_upgrade(g))
        # EndingMouseMove:
        g.heartbeat("Delay ending bot")
        self.cycles += 1
        cycle_ms = _ms() - cycle_start
        stats.note_cycle(s, cycle_ms)
        took = fmt_duration(cycle_ms)
        self._log_sections(g)
        if self.max_cycles and self.cycles >= self.max_cycles:
            g.status(f"Cycle {self.cycles} done in {took} (max cycles reached)")
            return False
        delay = END_OF_CYCLE_DELAYS.get(s.get("Delay").strip())
        if delay is None:
            # AHK: no matching branch, MainScript() returns and the bot silently stops.
            g.status(f"Delay setting {s.get('Delay')!r} not recognised; bot stopped")
            return False
        if delay:
            try:
                g.move_to(atlas.END_OF_CYCLE_PARK)
            except GameNotInFront:
                pass  # the park only moves the pointer: the cycle is done, the Delay is kept
            g.status(f"Cycle {self.cycles} done in {took}, waiting {delay} s")
            g.sleep(delay * 1000)
        else:
            g.status(f"Cycle {self.cycles} done in {took}")
        return True
