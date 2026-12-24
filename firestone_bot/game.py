"""Runtime context handed to every feature module.

Wraps window, viewport, capture, input and settings behind the vocabulary of the AHK code so
that ported functions read like the originals:

    g.focus()                       ControlFocus / WinActivate
    g.move(x, y); g.sleep(1000)     MouseMove x, y  /  Sleep, 1000
    g.click()                       Click
    g.click_at(x, y)                Click x, y
    g.tap(p, 1500)                  MouseMove; Sleep 1000; Click; Sleep 1500  (see tap())
    g.search(probe) -> hit | None   PixelSearch ... ErrorLevel = 0
    g.toast(title, text, seconds)   MsgBox , , title, text, seconds   (non-blocking + same delay)
    g.key("m")                      Send, M
    g.wheel(-5)                     5 x Send {WheelDown} (200 ms apart)

Coordinates given to Game are LOGICAL (atlas / AHK) unless the method name says `screen`.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from firestone_bot.platform import capture
from firestone_bot.platform import input as inp
from firestone_bot.platform.letterbox import NO_BARS, describe
from firestone_bot.platform.window import (
    GameWindowNotFound,
    Rect,
    WindowInfo,
    activate,
    find_game_window,
)
from firestone_bot.settings import Settings
from firestone_bot.vision.atlas import DIALOG_CLOSE_X, TOWN_OPEN, Point, Probe
from firestone_bot.vision.probes import pixel_search_in
from firestone_bot.vision.viewport import Viewport

log = logging.getLogger("firestone_bot")

DIAGNOSTICS_PER_NAME = 3  # newest captures kept of each kind (town-miss, research-no-node...)
DIAGNOSTICS_TOTAL = 60  # and at most this many files in all
# ...none older than the kept log days, and at most this much disk (the owner's folder
# held 85 MB, captures of a kind that never came back were kept for weeks, 2026-10-22)
DIAGNOSTICS_MAX_AGE_S = 7 * 24 * 3600
DIAGNOSTICS_MAX_BYTES = 50 * 1024 * 1024
_STAMPED = re.compile(r"^(?:\d{8}-)?\d{6}-(.+)$")


def prune_diagnostics(
    folder: str,
    spare: str | None = None,
    per_name: int = DIAGNOSTICS_PER_NAME,
    total: int = DIAGNOSTICS_TOTAL,
    max_age_s: float = DIAGNOSTICS_MAX_AGE_S,
    max_bytes: int = DIAGNOSTICS_MAX_BYTES,
) -> None:
    """Delete old captures: keep the `per_name` newest of each kind, then the `total` newest
    overall, none older than `max_age_s` and the newest within `max_bytes` in all, by
    modification time; `spare` (the file just written) is never deleted.

    The captures used to be named by time of day only and pruned by name, which kept the 40
    latest times of day: a capture taken before 23:57 was deleted as soon as it was written
    (the owner's folder held nothing but 2357xx-2359xx files, 2026-09-24), so no user could
    ever send one in."""
    try:
        files = [os.path.join(folder, f) for f in os.listdir(folder)]
    except OSError:
        return
    files = [p for p in files if os.path.isfile(p) and p != spare]
    files.sort(key=_mtime, reverse=True)  # newest first
    seen: dict[str, int] = {}
    kept = 1 if spare else 0
    used = _size(spare) if spare else 0
    oldest = time.time() - max_age_s
    for path in files:
        match = _STAMPED.match(os.path.basename(path))
        kind = match.group(1) if match else os.path.basename(path)
        seen[kind] = seen.get(kind, 0) + 1
        size = _size(path)
        if (
            seen[kind] > per_name
            or kept >= total
            or _mtime(path) < oldest
            or used + size > max_bytes
        ):
            try:
                os.remove(path)
            except OSError:
                pass
        else:
            kept += 1
            used += size


def _size(path: str) -> int:
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _mtime(path: str) -> float:
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def coarse_image(img: np.ndarray, block: int) -> np.ndarray:
    """BGR block means of `block` x `block` pixels (the right and bottom remainders dropped):
    the layout and the light of a capture without readable text."""
    h, w = img.shape[0] // block, img.shape[1] // block
    cut = img[: h * block, : w * block, :3]
    means = cut.reshape(h, block, w, block, 3).mean(axis=(1, 3), dtype=np.float32)
    return np.rint(means).astype(np.uint8)


class BotStopped(Exception):
    """Raised from sleep() when the stop event is set; unwinds the current cycle."""


class ScreenNotReached(Exception):
    """A feature's entry screen did not show after the click and the retry: the runner skips
    the feature and goes back to the main screen (owner request 2026-09-08: a new war
    machine's unlock animation in the engineer's garage lost a whole cycle)."""


class StepAborted(Exception):
    """A feature stopped on a screen it must not click through (a world-map mission popup
    that does not close, 2026-10-31): the runner skips the rest of the step and goes back to
    the main screen, as for ScreenNotReached; the next step was run on the map under it."""


class GameNotInFront(Exception):
    """Windows: the game window is not the foreground window and could not be brought
    there, so the click or key about to be sent was not (2026-10-25: seven hours of clicks
    and T presses into whatever window was in front). `gone`: the game window itself is
    not found any more. Unwinds the cycle; the runner waits for the game (foreground.py)."""

    def __init__(self, reason: str = "", gone: bool = False) -> None:
        super().__init__(reason)
        self.gone = gone


@dataclass
class Hit:
    """A PixelSearch result: screen pixel plus its logical equivalent."""

    sx: int
    sy: int
    x: int
    y: int


class Game:
    def __init__(
        self,
        settings: Settings,
        *,
        dry_run: bool = False,
        stop_event: threading.Event | None = None,
        status_cb: Callable[[str], None] | None = None,
        time_scale: float = 1.0,
    ) -> None:
        self.settings = settings
        self.dry_run = dry_run
        self.stop_event = stop_event or threading.Event()
        self.status_cb = status_cb
        self.time_scale = time_scale  # < 1 speeds up sleeps for dry runs only
        self.window: WindowInfo | None = None
        self.vp: Viewport | None = None
        self._bars_said = NO_BARS  # the black bars last said (refresh_window)
        self._bars_handle: int | None = None  # the game window they were said for
        self.actions: list[str] = []  # dry-run / debug trace
        self.vars: dict[str, int] = {}  # AHK globals shared between feature functions
        self.heartbeat_cb: Callable[[str, bool, bool], None] | None = None
        self.map_state_path = "MapStartState.ini"
        self.style = "classic"  # main-screen layout, detected at each cycle start (layouts.py)
        self.progress = None  # progress.Progress, set by the runner / app
        self._digits = None
        self.timing = str(settings.get("Timing") or "fast").strip().lower()
        self.stats: dict[str, float] = {}  # per-cycle counters (waits saved, ...)
        # inputguard.InputGuard.check, called in every wait: pauses when the user took the mouse
        self.guard_check: Callable[[Game], None] | None = None
        # inputguard.InputGuard.pending: the user's input seen, its pause not yet run
        self.input_pending: Callable[[], bool] | None = None
        # called with the screen pixel about to be clicked (the app hides its overlay there)
        self.click_hook: Callable[[int, int], None] | None = None
        # foreground.ForegroundGuard (Windows, installed by the runner): checked before every
        # injected event; raises GameNotInFront rather than click into another window
        self.front_guard = None
        self._pointer: tuple[int, int] | None = None  # last screen pixel the bot moved to
        # Game.now of the last click (map_redeem waits LATE_MS from it, as map_start does)
        self.clicked_at: float | None = None

    @property
    def ms(self):
        """Main-screen layout for the detected interface style."""
        from firestone_bot.vision import layouts

        return layouts.BY_NAME.get(self.style, layouts.CLASSIC)

    # -- window -------------------------------------------------------------------------
    def refresh_window(self) -> WindowInfo:
        self.window = find_game_window()
        self.vp = Viewport(self.window.client)
        self._note_bars(self.window)
        return self.window

    def _note_bars(self, win: WindowInfo) -> None:
        """A status line when the black bars around the game's picture change: a fullscreen
        game drawn smaller than its screen (platform/letterbox.py); the client rect is the
        picture already. A new game window (a relaunch) that is frameless and shows none yet
        is not said to have none: it is measured with the game in front only, and its first
        screens are dark (review of the letterbox fix, 2026-12-16: a false "no black bars"
        line, then the bars again, at relaunches). When bars were said for the old window,
        that none are read on the new one yet is said, so the last line does not go on
        claiming them (second review: a relaunch that came back without bars left them the
        last line for good)."""
        bars = getattr(win, "bars", NO_BARS)
        if not win.client.w:
            return  # minimised: no bars read
        if win.handle != self._bars_handle:
            self._bars_handle = win.handle
            if not any(bars) and win.outer == win.client:
                if any(self._bars_said):
                    self.status(
                        "Window: a new game window; no black bars read around its picture yet"
                    )
                self._bars_said = NO_BARS
                return
        if bars == self._bars_said:
            return
        self._bars_said = bars
        if any(bars):
            self.status(
                f"Window: black bars around the game's picture ({describe(bars)}): the bot "
                f"works inside the picture, {win.client.w}x{win.client.h}"
            )
        else:
            self.status("Window: no black bars around the game's picture any more")

    def focus(self) -> None:
        """ControlFocus / WinActivate on the game. Re-reads the client rect every time.

        Best effort: a refusal is the foreground guard's business (it stops the next click
        or key); without a guard (tools) it is logged as before."""
        try:
            win = self.refresh_window()
        except GameWindowNotFound:
            log.warning("focus: game window not found")
            return
        if not self.dry_run:
            front = activate(win)
            if front is False and self.front_guard is None:
                log.warning("focus: the game window could not be brought to the foreground")
            try:
                if win.client.w == 0:  # was minimised: read the restored client rect
                    self.sleep(500)
                    self.refresh_window()
                elif front and win.outer == win.client:
                    # frameless, no bars taken out: they are measured with the game in front
                    # only (Windows, platform/letterbox.py), so read again now that it is
                    self.refresh_window()
            except GameWindowNotFound:  # gone since the first read (closed, crashed)
                log.warning("focus: game window not found")

    def _front(self) -> bool:
        """Before an injected event: the game window must be the foreground window, or
        GameNotInFront (Windows, with the runner's guard; never in a dry run, which sends
        nothing). Key releases skip it: a key pressed must always come up. True when the
        guard had to bring the game back to the front: the pointer may have been moved
        meanwhile (by the user with the mouse guard off), so a click or a wheel notch puts it
        back on the bot's last point first."""
        if self.front_guard is not None and not self.dry_run:
            return bool(self.front_guard.check(self))
        return False

    def _front_at_pointer(self) -> None:
        """_front() for an event sent where the pointer is (a click, a wheel notch)."""
        if self._front() and self._pointer is not None:
            inp.move(*self._pointer)

    def _viewport(self) -> Viewport:
        if self.vp is None:
            self.refresh_window()
        assert self.vp is not None
        return self.vp

    # -- timing / status ----------------------------------------------------------------
    def now(self) -> float:
        """The clock sleep() runs on, in seconds (time.monotonic): durations between calls."""
        return time.monotonic()

    def wall_time(self) -> float:
        """The wall clock, in seconds (time.time): times kept in a file, across restarts."""
        return time.time()

    def sleep(self, ms: float) -> None:
        end = time.monotonic() + ms / 1000 * self.time_scale
        while True:
            if self.stop_event.is_set():
                raise BotStopped
            if self.guard_check is not None:
                self.guard_check(self)
                if self.stop_event.is_set():
                    # a Stop pressed during the mouse guard's pause: the wait ends here, not
                    # once its time is up (the next input went out after the Stop)
                    raise BotStopped
            left = end - time.monotonic()
            if left <= 0:
                return
            time.sleep(min(left, 0.1))

    def status(self, text: str) -> None:
        log.info(text)
        if self.status_cb:
            self.status_cb(text)

    def heartbeat(self, msg: str, is_stop: bool = False, important: bool = False) -> None:
        """AHK SendHeartbeat(): forwarded to the heartbeat hook when one is installed."""
        self._trace(f"heartbeat {msg!r} stop={is_stop} important={important}")
        if self.heartbeat_cb:
            self.heartbeat_cb(msg, is_stop, important)

    TOAST_FAST_S = 0.3

    def toast(self, title: str, text: str, seconds: float) -> None:
        """AHK timed MsgBox: shown as a status line, then the same delay (fast timing: the
        line only, the MsgBox delay was never needed by the game)."""
        self.status(f"{title}: {text}")
        if self.fast() and seconds > self.TOAST_FAST_S:
            self.stats["wait_saved_ms"] = (
                self.stats.get("wait_saved_ms", 0.0) + (seconds - self.TOAST_FAST_S) * 1000
            )
            seconds = self.TOAST_FAST_S
        self.sleep(seconds * 1000)

    def _trace(self, s: str) -> None:
        self.actions.append(s)
        log.debug(s)

    # -- input (logical coordinates) ------------------------------------------------------
    # Every injected event passes _front() first (the foreground guard, Windows): the
    # check comes before the screen point is computed, since bringing a minimised game back
    # re-reads its client rect.
    def move(self, x: int, y: int, anchor=None) -> None:
        self._front()
        sx, sy = self._viewport().to_screen(x, y, anchor)
        self._trace(f"move ({x},{y}) -> screen ({sx},{sy})")
        self._pointer = (sx, sy)
        if not self.dry_run:
            inp.move(sx, sy)

    def move_to(self, p: Point) -> None:
        self.move(p.x, p.y, p.anchor)

    def _before_click(self, sx: int, sy: int) -> None:
        if self.click_hook is not None and not self.dry_run:
            self.click_hook(sx, sy)

    def click(self) -> None:
        self._trace("click")
        if self._pointer is not None:
            self._before_click(*self._pointer)
        if not self.dry_run:
            self._front_at_pointer()
            inp.click()
        self.clicked_at = self.now()

    def click_at(self, x: int, y: int, anchor=None) -> None:
        """AHK `Click x, y` (moves then clicks, no sleep in between)."""
        self.move(x, y, anchor)
        self.click()

    def click_point(self, p: Point) -> None:
        self.click_at(p.x, p.y, p.anchor)

    def move_screen(self, sx: int, sy: int) -> None:
        """MouseMove to a screen pixel (used for PixelSearch hits)."""
        self._trace(f"move screen ({sx},{sy})")
        self._pointer = (sx, sy)
        if not self.dry_run:
            self._front()
            inp.move(sx, sy)

    def click_screen(self, sx: int, sy: int) -> None:
        self._trace(f"click screen ({sx},{sy})")
        self._pointer = (sx, sy)
        self._before_click(sx, sy)
        if not self.dry_run:
            self._front()
            inp.move(sx, sy)
            inp.click()
        self.clicked_at = self.now()

    def click_screen_if_calm(self, sx: int, sy: int) -> bool:
        """click_screen() for a click that cannot be undone, decided on a read just before
        (the mailbox's bin deletes at once): sent only when nothing can have changed the
        screen since that read. User input the mouse guard has not paused for yet, or a game
        the foreground guard had to bring back to the front (its pause for the mouse guard
        comes first), can have changed it: nothing is sent and False comes back, the caller
        reads again, the pause coming in its next wait (review of 2026-12-09)."""
        self._trace(f"click screen if calm ({sx},{sy})")
        self._before_click(sx, sy)
        if not self.dry_run:
            if self.input_pending is not None and self.input_pending():
                self._trace("click held: user input pending")
                return False
            if self._front():
                self._trace("click held: the game was brought back to the front")
                return False
        self._pointer = (sx, sy)
        if not self.dry_run:
            inp.move(sx, sy)
            inp.click()
        self.clicked_at = self.now()
        return True

    def drag(self, x1: int, y1: int, x2: int, y2: int, anchor=None) -> None:
        """Left-button drag between two logical points (same anchor for both)."""
        self._front()
        vp = self._viewport()
        sx1, sy1 = vp.to_screen(x1, y1, anchor)
        sx2, sy2 = vp.to_screen(x2, y2, anchor)
        self._trace(f"drag ({x1},{y1}) -> ({x2},{y2}) screen ({sx1},{sy1}) -> ({sx2},{sy2})")
        self._pointer = (sx2, sy2)
        self._before_click(sx1, sy1)
        if not self.dry_run:
            inp.drag(sx1, sy1, sx2, sy2)

    def key(self, name: str) -> None:
        self._trace(f"key {name}")
        if not self.dry_run:
            self._front()
            inp.key(name)

    def key_down(self, name: str) -> None:
        self._trace(f"key_down {name}")
        if not self.dry_run:
            self._front()
            inp.key_down(name)

    def key_up(self, name: str) -> None:
        """Never checked: a key held down must come up, wherever the foreground went."""
        self._trace(f"key_up {name}")
        if not self.dry_run:
            inp.key_up(name)

    WHEEL_FAST_MS = 50  # per notch in fast timing (AHK: 200), then WHEEL_SETTLE_MS once
    WHEEL_SETTLE_MS = 300

    def wheel(self, notches: int, interval_ms: int = 200) -> None:
        """Negative = WheelDown. Each notch is followed by `interval_ms` (AHK Sleep, 200);
        fast timing sends notches 50 ms apart and settles once at the end (a 35-notch
        scroll takes 2 s instead of 7)."""
        self._trace(f"wheel {notches}")
        step = 1 if notches > 0 else -1
        fast = self.fast() and interval_ms >= 100
        per = self.WHEEL_FAST_MS if fast else interval_ms
        for _ in range(abs(notches)):
            if not self.dry_run:
                self._front_at_pointer()
                inp.wheel(step, interval=0)
            self.sleep(per)
        if fast:
            self.stats["wait_saved_ms"] = (
                self.stats.get("wait_saved_ms", 0.0)
                + abs(notches) * (interval_ms - per)
                - self.WHEEL_SETTLE_MS
            )
            self.sleep(self.WHEEL_SETTLE_MS)

    # -- timed clicks (plan: robustness + speed, owner request 2026-09-06) -------------------
    HOVER_SAFE_MS = 1000  # AHK: MouseMove, Sleep 1000, Click
    HOVER_FAST_MS = 150
    CHANGE_POLL_MS = 100
    CHANGE_SETTLE_MS = 250  # after the screen changed: let the transition finish
    CHANGE_FRACTION = 0.30  # of thumbnail cells that must differ (a dialog covers far more)
    CHANGE_LEVELS = 40  # per-cell mean absolute difference (0-255) that counts as changed

    POLL_SAFE_MS = 1000  # AHK loops: Sleep 1000 between two PixelSearch
    POLL_FAST_MS = 250

    def fast(self) -> bool:
        return self.timing != "safe" and not self.dry_run

    def poll_ms(self) -> int:
        """Interval of the "wait until the screen shows X" loops (scarab, arena, crystal)."""
        return self.POLL_FAST_MS if self.fast() else self.POLL_SAFE_MS

    def hover(self) -> None:
        """The pause between moving onto a button and clicking it."""
        self.sleep(self.HOVER_FAST_MS if self.fast() else self.HOVER_SAFE_MS)

    def _thumbnail(self) -> np.ndarray | None:
        """Client capture reduced to a coarse grid (block means), for change detection."""
        if self.window is None:
            return None
        img = capture.grab(self.window.client)[:, :, :3]
        h, w = img.shape[:2]
        gh, gw = 27, 48
        bh, bw = h // gh, w // gw
        if bh == 0 or bw == 0:
            return None
        # mean straight from the uint8 view: a float32 cast of the whole frame was a 124 MB
        # temporary per thumbnail at 4K (owner's Mac, 2026-09-07)
        cropped = img[: bh * gh, : bw * gw]
        return cropped.reshape(gh, bh, gw, bw, 3).mean(axis=(1, 3), dtype=np.float32)

    def changed_since(self, before: np.ndarray | None) -> bool:
        """Whether the game screen now differs from the `before` thumbnail, by the same
        measure as wait_change (False when either thumbnail is missing)."""
        now = self._thumbnail()
        if before is None or now is None or now.shape != before.shape:
            return False
        diff = np.abs(now - before).mean(axis=2)
        return bool((diff > self.CHANGE_LEVELS).mean() >= self.CHANGE_FRACTION)

    def wait_change(self, max_ms: float, before: np.ndarray | None = None) -> bool:
        """Wait until the game screen differs from `before` (or from now), at most `max_ms`.

        Safe timing (or dry run): a plain sleep of `max_ms`, the AHK behaviour. Fast timing:
        poll the screen; as soon as enough of it changed, a short settle and return True.
        Nothing changing by `max_ms` returns False after exactly the old delay, so the fast
        mode is never slower than the safe one on a click that changes nothing."""
        if not self.fast():
            self.sleep(max_ms)
            return False
        if before is None:
            before = self._thumbnail()
        if before is None:
            self.sleep(max_ms)
            return False
        end = time.monotonic() + max_ms / 1000
        while True:
            self.sleep(self.CHANGE_POLL_MS)
            now = self._thumbnail()
            if now is not None and now.shape == before.shape:
                diff = np.abs(now - before).mean(axis=2)
                if (diff > self.CHANGE_LEVELS).mean() >= self.CHANGE_FRACTION:
                    left = (end - time.monotonic()) * 1000
                    self.stats["wait_saved_ms"] = self.stats.get("wait_saved_ms", 0.0) + max(
                        0.0, left - self.CHANGE_SETTLE_MS
                    )
                    self.sleep(self.CHANGE_SETTLE_MS)
                    return True
            if time.monotonic() >= end:
                return False

    EXPECT_TIMEOUT_MS = 6000  # patience for an expected screen (slow game / server); a miss
    # costs a 7 s recovery, so patience is cheaper (Windows cycle 2026-09-07: six misses)

    EXPECT_STABLE_MS = 100  # a dialog scaling in can match for one frame: confirm once

    def wait_for(self, p: Probe, timeout_ms: float = EXPECT_TIMEOUT_MS) -> bool:
        """Poll until `p` is found twice EXPECT_STABLE_MS apart (True) or `timeout_ms`
        elapsed (False)."""
        end = time.monotonic() + timeout_ms / 1000
        while True:
            if self.found(p):
                self.sleep(self.EXPECT_STABLE_MS)
                if self.found(p):
                    return True
            if time.monotonic() >= end:
                return False
            self.sleep(self.CHANGE_POLL_MS)

    def save_diagnostic(self, name: str, block: int = 1) -> None:
        """Keep a capture of the whole client in a `diagnostics` folder next to the user
        files when something unexpected is on screen (date and time stamped; the newest
        few of each kind are kept, see prune_diagnostics); best effort. `block` > 1 keeps a
        coarse capture (coarse_image): what covers the game shows, its text cannot be read
        (game-not-in-front.png is taken while another program's window is in front)."""
        try:
            folder = os.path.join(
                os.path.dirname(os.path.abspath(self.map_state_path)), "diagnostics"
            )
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"{time.strftime('%Y%m%d-%H%M%S')}-{name}")
            img = capture.grab(self.window.client)
            if block > 1:
                img = coarse_image(img, block)
            capture.save_png(img, path)
            prune_diagnostics(folder, spare=path)
        except Exception:
            log.debug("diagnostic %s not saved", name, exc_info=True)

    STILL_LEVELS = 6  # per-cell mean difference below which two frames are "the same"

    def wait_still(self, max_ms: float = 1500) -> bool:
        """Wait until the screen stops changing (two thumbnails CHANGE_POLL_MS apart alike):
        an expected dialog can be found while it is still scaling in, and a click placed
        then lands beside its target (Windows cycles 2026-09-07: the tavern chooser missed
        right after T opened the town). True when still, False on `max_ms`."""
        if not self.fast():
            return True
        end = time.monotonic() + max_ms / 1000
        before = self._thumbnail()
        while before is not None:
            self.sleep(self.CHANGE_POLL_MS)
            now = self._thumbnail()
            if now is None or now.shape != before.shape:
                return False
            if np.abs(now - before).mean(axis=2).max() < self.STILL_LEVELS:
                return True
            if time.monotonic() >= end:
                return False
            before = now
        return False

    def wait_gone(self, p: Probe, timeout_ms: float = EXPECT_TIMEOUT_MS) -> bool:
        """Poll until `p` is no longer found (True) or `timeout_ms` elapsed (False)."""
        end = time.monotonic() + timeout_ms / 1000
        while True:
            if not self.found(p):
                return True
            if time.monotonic() >= end:
                return False
            self.sleep(self.CHANGE_POLL_MS)

    def tap(
        self,
        p: Point,
        settle_ms: float = 1500,
        expect: Probe | None = None,
        hold: Callable[[], bool] | None = None,
    ) -> bool:
        """AHK `MouseMove x, y; Sleep 1000; Click; Sleep settle`: move onto the point, hover,
        click, then wait for the screen to react (fast timing) or `settle_ms` (safe).

        `expect`: the probe the click should bring up (a dialog's close button...). Fast
        timing then waits for it, with more patience than `settle_ms` (EXPECT_TIMEOUT_MS,
        for a slow game) and returns as soon as it is there; a probe that never shows only
        logs a line, the feature goes on as before.

        `hold`: asked after the hover, right before the click: True holds the click, not sent
        (tap returns False), e.g. a hero read lit whose screen went dark during the hover
        (hero_upgrade.DimGuard.held). Returns True when the click was sent."""
        self.move_to(p)
        self.hover()
        if hold is not None and hold():
            self._trace("tap held")
            return False
        if expect is not None and self.fast():
            self.click()
            self.sleep(self.CHANGE_SETTLE_MS)
            if not self.wait_for(expect, max(self.EXPECT_TIMEOUT_MS, settle_ms)):
                self.status(f"Expected screen ({expect.name}) did not appear after the click")
                self.save_diagnostic(f"screen-miss-{expect.name}.png")
            else:
                self.wait_still()
            return True
        before = self._thumbnail() if self.fast() and settle_ms else None
        self.click()
        if settle_ms:
            self.wait_change(settle_ms, before)
        return True

    def open_screen(
        self, p: Point, expect: Probe, settle_ms: float = 1500, via_town: bool = False
    ) -> bool:
        """Click an icon that opens a full-screen dialog. Fast timing: wait for `expect`;
        when it does not show (the click landed elsewhere, a leftover dialog, an animation),
        go back to the main screen (big X, main-menu check), reopen the town when the icon
        is a town building (`via_town`), and click once more. Returns whether the expected
        screen is there (always True in safe timing, which cannot tell)."""
        self.tap(p, settle_ms, expect=expect)
        if not self.fast() or self._screen_reached(expect, via_town):
            return True
        from firestone_bot.features.big_close import big_close
        from firestone_bot.features.main_menu import main_menu

        self.status("Screen not reached, returning to the main screen and retrying")
        self.save_diagnostic(f"screen-miss-{expect.name or 'dialog'}.png")
        big_close(self)
        main_menu(self)
        self.focus()
        if via_town:
            from firestone_bot.features.open_town import open_town

            if not open_town(self):
                # the town did not come back (a settings window left open, 2026-09-10): the
                # building is clicked by position, and the tavern's point is the settings'
                # "Patch notes" button, so nothing is clicked
                self.status("The town is not open, the building is not clicked")
                return False
        self.tap(p, settle_ms, expect=expect)
        return self._screen_reached(expect, via_town)

    TOWN_GONE_MS = 5000  # a building's dialog covers the town within 1-2 s (2026-09-24)
    BUILDING_X_MS = 2000  # then its X, read twice (wait_for)

    def _screen_reached(self, expect: Probe, via_town: bool) -> bool:
        """`expect` is on screen, and for a building whose only probe is the generic dialog X,
        the town is gone too: the town shows that same X, so a click on a building that did
        not open it read as "screen reached" and the feature read the town (the library saw
        two empty slots and no node, 2026-09-13; the alchemist its slots on the town). The
        town's Map arrow is covered by the library, alchemist, guardians, oracle and exotic
        merchant screens (measured 2026-09-24, 1920x1009 client)."""
        if not (via_town and expect is DIALOG_CLOSE_X):
            return self.found(expect)
        if not self.wait_gone(TOWN_OPEN, self.TOWN_GONE_MS):
            return False
        self.wait_still()  # the arrow goes as the building starts scaling in
        if self.found(TOWN_OPEN):
            return False  # one frame without the arrow, on the town itself
        return self.wait_for(expect, self.BUILDING_X_MS)

    def require_screen(
        self, p: Point, expect: Probe, settle_ms: float = 1500, via_town: bool = False
    ) -> None:
        """open_screen() that raises ScreenNotReached when the screen is not there, so the
        calling feature is skipped by the runner instead of clicking blind."""
        if not self.open_screen(p, expect, settle_ms, via_town):
            raise ScreenNotReached(expect.name or "dialog")

    def tap_xy(self, x: int, y: int, settle_ms: float = 1500, anchor=None) -> None:
        self.tap(Point(x, y, anchor), settle_ms)

    def tap_screen(
        self, sx: int, sy: int, settle_ms: float = 1000, hold: Callable[[], bool] | None = None
    ) -> bool:
        """tap() on a screen pixel (a PixelSearch hit), with its `hold`."""
        self.move_screen(sx, sy)
        self.hover()
        if hold is not None and hold():
            self._trace("tap held")
            return False
        before = self._thumbnail() if self.fast() and settle_ms else None
        self.click()
        if settle_ms:
            self.wait_change(settle_ms, before)
        return True

    # -- vision -----------------------------------------------------------------------------
    def search(self, p: Probe, variation: int | None = None) -> Hit | None:
        """PixelSearch on a fresh capture of the probe rect. None when ErrorLevel != 0."""
        vp = self._viewport()
        rect = vp.probe_rect_screen(p)
        var = (p.variation if variation is None else variation) + vp.variation_boost()
        img = capture.grab(rect)
        found = pixel_search_in(img, rect, rect, p.color, var)
        if found is None:
            self._trace(f"search {p.name or p} -> miss")
            return None
        lx, ly = vp.to_logical(found[0], found[1], p.anchor)
        self._trace(f"search {p.name or p} -> screen {found} logical ({lx},{ly})")
        return Hit(found[0], found[1], lx, ly)

    def found(self, p: Probe, variation: int | None = None) -> bool:
        return self.search(p, variation) is not None

    def client_image(self) -> tuple[np.ndarray, Rect]:
        """BGR pixels of the whole client and its screen rect: a screen read by its look
        (vision/mission_popup.py) needs no anchor, its boxes are clicked in screen px."""
        client = self._viewport().client
        return capture.grab(client)[:, :, :3], client

    def region_image(self, rect: tuple[int, int, int, int], anchor=None) -> np.ndarray:
        """BGR pixels of a logical rect (x1, y1, x2, y2), e.g. a counter's digits."""
        vp = self._viewport()
        sx1, sy1 = vp.to_screen(rect[0], rect[1], anchor)
        sx2, sy2 = vp.to_screen(rect[2], rect[3], anchor)
        return capture.grab(Rect(sx1, sy1, sx2 - sx1, sy2 - sy1))[:, :, :3].copy()

    def digit_reader(self):
        """The shared digit reader (templates loaded once)."""
        if self._digits is None:
            from firestone_bot.vision.digits import DigitReader

            self._digits = DigitReader()
        return self._digits

    def read_number(self, rect: tuple[int, int, int, int], last_word: bool = False) -> int | None:
        """The white number drawn in a logical rect (top-left anchored), None if unreadable."""
        try:
            if self._digits is None:
                from firestone_bot.vision.digits import DigitReader

                self._digits = DigitReader()
            vp = self._viewport()
            sx1, sy1 = vp.to_screen(rect[0], rect[1], (0.0, 0.0))
            sx2, sy2 = vp.to_screen(rect[2], rect[3], (0.0, 0.0))
            img = capture.grab(Rect(sx1, sy1, sx2 - sx1, sy2 - sy1))[:, :, :3]
            value = self._digits.read(img, last_word=last_word)
        except Exception:  # a missing template file, a capture error: never end the cycle
            log.exception("read_number %s failed", rect)
            value = None
        self._trace(f"read_number {rect} -> {value}")
        return value

    def locked(self, feature: str) -> bool:
        """True (with a status line) when the account cannot use `feature` yet."""
        if self.progress is None:
            return False
        from firestone_bot.progress import LABELS

        reason = self.progress.locked_reason(feature)
        if reason:
            self.status(f"{LABELS.get(feature, feature)}: {reason}, skipped")
            return True
        return False

    def wait_region_change(
        self,
        rect: tuple[int, int, int, int],
        before: np.ndarray,
        timeout_ms: int = 15000,
        anchor=None,
    ) -> bool:
        """Poll a logical rect until enough pixels differ from `before` (digits redrawn);
        `anchor` must be the one `before` was captured with."""
        waited = 0
        while waited < timeout_ms:
            step = self.poll_ms()
            self.sleep(step)
            waited += step
            after = self.region_image(rect, anchor)
            if after.shape == before.shape:
                changed = (np.abs(after.astype(int) - before.astype(int)) > 60).any(axis=2).sum()
                if changed > 40:
                    return True
        return False
