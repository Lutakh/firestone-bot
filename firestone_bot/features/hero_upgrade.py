"""Port of Functions/HeroUpgrade.ahk: hero / guardian / special upgrades in the U menu.

Two modes: "Next Milestone" (toggle the milestone mode, then click each upgrade while its
green marker stays, unbounded like AHK unless SafetyCap is set) and the standard single-click
mode.
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable

import numpy as np

from firestone_bot.features.big_close import big_close
from firestone_bot.game import Game
from firestone_bot.vision import atlas
from firestone_bot.vision.atlas import Point, Probe

log = logging.getLogger("firestone_bot.hero_upgrade")


DIM_SHARE = 0.75  # level guard: the client's mean level under this share of the brightest
LIT_SHARE = 0.95  # level guard: a miss read under this share of the level after the pass
DIM_WAIT_MS = 4000  # the longest a dimming is waited out
DIM_POLL_MS = 200
DIM_SETTLE_MS = 300  # the button back: the end of the fade, before the card is read again
STEADY = 0.02  # level guard: two reads this close (share): the light no longer changes
LEVEL_STEP = 8  # every 8th pixel of a capture of the client makes its level
MAX_HOLDS = 3  # clicks held for a dimming in one step (a button that keeps flickering)


# The mode button, read as the style probes read it but held to the main screen's centred
# bottom bar, as the button is: the probes' own anchor (the thirds rule's right) follows the
# window's right edge and misses it on clients wider than about 2.25:1 (1920x800: the step
# waited 4 s every cycle; review, 2026-12-09). Same rect at the owner's 1920x1009.
BUTTON_PROBES = tuple(
    dataclasses.replace(p, anchor=atlas.ANCHOR_BOTTOM_CENTER)
    for p in (atlas.NS_STYLE_PROBE, atlas.NS_STYLE_PROBE_HOVER)
)


def _button_seen(g: Game) -> bool:
    return any(g.found(p) for p in BUTTON_PROBES)


class DimGuard:
    """Waits out a dimming of the screen during the upgrades.

    Every 25 stages the game plays a stage-change animation that darkens the screen for a
    moment: an upgrade probe read then missed, and the heroes left were not upgraded until the
    next cycle ("It would be great if it would wait 2 seconds in this case and proceed
    afterwards", a player, 2026-12-09). The dimming itself could not be watched (the owner's
    team fights a boss); a uniform darkening of the captures of 2026-12-09 makes the cards'
    probes miss from 0.95 of the light and the blue mode button's from 0.97.

    New style: that button, beside the hero row, is the signal. A card that misses while the
    button reads is a real miss; one that misses with the button gone waits until the button
    reads again (DIM_WAIT_MS at most) and is read once more. No reference level is needed: a
    step that starts with the button gone (in the dark) waits for it first.

    Classic style (and a new-style screen whose button does not come back as the step starts):
    the client's mean level. A miss read under DIM_SHARE of the brightest level of the step
    waits until the light is back and steady. A miss read in the shoulders of a dimming (the
    probes miss long before the level is under DIM_SHARE), or with the step started in the
    dark, is caught after the pass: one read under LIT_SHARE of the level then runs the pass
    once more (missed_in_dim). A step started in the dark whose pass ends before the light is
    back is not caught (the classic single-click pass reads its seven probes at once). A pass
    that ends in the dark (its last misses read on the way down) waits for the light and runs
    once more.

    A card or hero read lit is clicked after a hover (600 ms on the new-style row, the tap's
    150 ms or 1 s in safe timing on the classic panel's one-click mode): the screen is read
    again right before the click, and gone dark since, the light is waited for and the hero
    read again rather than clicked into the dimming and counted (held, MAX_HOLDS a step). The
    Next milestone loop of the classic panel reads its hero again after each click.

    A wait that times out (a darker zone for good, a window over the heroes) ends the waits
    for the step: the upgrades go on as before."""

    def __init__(self, g: Game) -> None:
        self.g = g
        self.waited = False  # a dimming was waited out since the flag was last cleared
        self.blind = False  # a wait timed out: no more waits in this step
        self.low: float | None = None  # level guard: the darkest miss of the pass
        self.holds = 0  # clicks held for a dimming (MAX_HOLDS)
        self.button = g.style == "new" and (_button_seen(g) or self._button_back(start=True))
        self.ref = None if self.button else self._level()

    def _level(self) -> float | None:
        """The client's mean level, None when the capture fails."""
        try:
            img, _client = self.g.client_image()
        except Exception:  # a failed capture: the guard steps aside, the probes decide
            log.debug("screen level not read", exc_info=True)
            return None
        sample = img[::LEVEL_STEP, ::LEVEL_STEP]
        return float(sample.mean()) if sample.size else None

    def waited_out(self) -> bool:
        """After a probe miss: whether the screen was dark; if so the light was waited for
        (True: read the probe again)."""
        if self.blind or not self._dark(miss=True):
            return False
        self._wait()
        return True

    def held(self) -> bool:
        """Right before the click on a card read lit: whether the screen went dark since, the
        click falling in the dimming; if so the light was waited for (True: read the card
        again, the click not sent nor counted; review of 2026-12-09)."""
        if self.blind or self.holds >= MAX_HOLDS or not self._dark(miss=False):
            return False
        self.holds += 1
        self._wait()
        return True

    def _dark(self, miss: bool) -> bool:
        """Whether the screen is dark now: the mode button gone, or the level under DIM_SHARE
        of the brightest. `miss`: after a probe miss, a lit level is recorded for
        missed_in_dim."""
        if self.button:
            return not _button_seen(self.g)
        level = self._level()
        if level is None:
            return False
        if self.ref is None or level > self.ref:
            self.ref = level
        if level >= DIM_SHARE * self.ref:
            if miss:
                self.low = level if self.low is None else min(self.low, level)
            return False
        return True

    def _wait(self) -> None:
        """The screen is dark: wait for the light (DIM_WAIT_MS at most)."""
        self.g.status("Hero Upgrades: the screen went dark (a stage change?), waiting for it")
        self.waited = True
        if not self._wait_lit():
            self.blind = True
            self.g.status("Hero Upgrades: the screen stayed dark, the upgrades go on")

    def _button_back(self, start: bool = False) -> bool:
        """New style: wait for the mode button to read again (DIM_WAIT_MS at most), then let
        the fade end; False on the timeout. `start`: the step starts with the button gone (a
        dimming under way, or a window over it: the level guard then takes over)."""
        g = self.g
        if start:
            g.status("Hero Upgrades: the mode button does not show, waiting for it")
        end = g.now() + DIM_WAIT_MS / 1000
        while g.now() < end:
            g.sleep(DIM_POLL_MS)
            if _button_seen(g):
                g.sleep(DIM_SETTLE_MS)
                return True
        return False

    def _wait_lit(self) -> bool:
        """Wait for the light to come back (DIM_WAIT_MS at most); False on the timeout."""
        if self.button:
            return self._button_back()
        g = self.g
        end = g.now() + DIM_WAIT_MS / 1000
        while g.now() < end:
            g.sleep(DIM_POLL_MS)
            level = self._level()
            if level is not None and self.ref is not None and level >= DIM_SHARE * self.ref:
                self._steady(level, end)
                return True
        return False

    def _steady(self, level: float, end: float) -> float:
        """Read the level until two reads agree (the light no longer changing) or `end`
        (g.now() seconds); the last level read."""
        g = self.g
        while g.now() < end:
            g.sleep(DIM_POLL_MS)
            now = self._level()
            if now is None:
                break
            if abs(now - level) <= STEADY * max(level, 1.0):
                return now
            level = now
        return level

    def missed_in_dim(self) -> bool:
        """Level guard, after a pass: whether a miss of the pass was read darker than the
        screen is now that its light is steady (the start or the end of a dimming, or a step
        started in the dark). A pass that ends in the dark read its last misses on the way
        down: the light is waited for (review of 2026-12-09: the dark plateau read as the
        steady level hid them). Clears the pass's record."""
        low, self.low = self.low, None
        if self.button or self.blind or low is None:
            return False
        level = self._level()
        if level is None:
            return False
        level = self._steady(level, self.g.now() + DIM_WAIT_MS / 1000)
        if self.ref is not None and level < DIM_SHARE * self.ref:
            self._wait()  # the light settled in a dimming
            return not self.blind
        if self.ref is None or level > self.ref:
            self.ref = level
        return low < LIT_SHARE * level


def _found(g: Game, probe: Probe, guard: DimGuard | None) -> bool:
    """g.found(probe), read once more after a dimming of the screen was waited out."""
    if g.found(probe):
        return True
    return guard is not None and guard.waited_out() and g.found(probe)


def _passes(guard: DimGuard, one_pass: Callable[[], None]) -> None:
    """A pass over the heroes, and a second one when the screen went dark during it. The
    passes share their click counts: the safety cap and the one click per hero of the modes
    other than Next milestone hold for the whole step."""
    one_pass()
    if guard.waited or guard.missed_in_dim():
        guard.waited = False
        guard.low = None
        one_pass()


def click_hero_if_pixel_found(
    g: Game, probe: Probe, click: atlas.Point, guard: DimGuard | None = None, done: int = 0
) -> int:
    """Click while the hero's button shows; returns the clicks of the step, the `done` of an
    earlier pass included (the safety cap counts them all)."""
    cap = int(g.settings.get("SafetyCap") or 0)
    n = done
    if cap and n >= cap:
        return n
    g.move(probe.x1, probe.y1)
    g.sleep(300)
    while _found(g, probe, guard):
        g.heartbeat("HeroUpgrade: found pixel", important=True)
        g.click_point(click)  # MouseClick, Left, x, y, 1, 0
        g.sleep(300)
        n += 1
        if cap and n >= cap:
            g.status(f"HeroUpgrade: safety cap of {cap} clicks reached")
            break
    return n


MODE_BIN = 10  # column profile of the label: one bin per 10 logical px of the text rect


def _ref_signature(ref, width: int):
    """A recorded (extent, profile) brought to the bins of a `width` logical px rect.

    The classic-style references were recorded in capture pixels (10 px buckets on the
    owner's screen): a profile with another bin count is resampled and its extent scaled."""
    extent, profile = ref
    bins = width // MODE_BIN
    profile = np.array(profile, dtype=float)
    if len(profile) == bins:
        return extent, profile
    f = width / (len(profile) * MODE_BIN)  # logical px per recorded bucket px
    src = (np.arange(len(profile)) + 0.5) * f * MODE_BIN
    dst = (np.arange(bins) + 0.5) * MODE_BIN
    resampled = np.interp(dst, src, profile)
    resampled /= resampled.sum() or 1.0
    return (int(extent[0] * f), int(extent[1] * f)), resampled


def _mode_signature(g: Game, rect, light_text: bool):
    """(extent, profile) of the last text line in `rect`, in logical units.

    The label of the new-style button wraps on two lines ("Upgrade" / "x10", "Next" /
    "milestone"): only the last line tells the modes apart. `extent` is the first and last
    text column in logical px from the rect's left edge, `profile` the share of text pixels
    per 10 logical px bin, so the reference recorded on one screen size holds on others."""
    img = g.region_image(rect).astype(int)
    mask = (img.min(axis=2) > 200) if light_text else (img.max(axis=2) < 120)
    rows = np.nonzero(mask.sum(axis=1) > 0)[0]
    if len(rows) == 0:
        return None
    # last group of consecutive text rows (gaps of 3+ empty rows separate the lines)
    breaks = np.nonzero(np.diff(rows) > 3)[0]
    first = rows[breaks[-1] + 1] if len(breaks) else rows[0]
    cols = mask[first : rows[-1] + 1].sum(axis=0)
    n = int(cols.sum())
    if n < 100:
        return None
    f = (rect[2] - rect[0]) / cols.shape[0]  # logical px per capture column
    xs = np.nonzero(cols)[0]
    extent = (int(xs.min() * f), int(xs.max() * f))
    nbins = (rect[2] - rect[0]) // MODE_BIN
    bins = np.clip((np.arange(cols.shape[0]) * f / MODE_BIN).astype(int), 0, nbins - 1)
    profile = np.bincount(bins, weights=cols, minlength=nbins) / n
    return extent, profile


def find_mode_button(g: Game) -> Point:
    """Centre of the blue mode button of the new-style main screen.

    Its place depends on the account (2026-09-06: 80 logical px right of the 09-05 measure
    on a level 36 account, "Upgrade max" on two lines), so look for the blue rectangle in
    the bottom-right corner; NS_MODE_BUTTON is the fallback when nothing blue is there."""
    x1, y1, x2, y2 = atlas.NS_MODE_SEARCH
    img = g.region_image((x1, y1, x2, y2)).astype(int)
    b, gr, r = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    blue = (b > 200) & (r < 80) & (gr > 100) & (gr < 180)
    rows = np.nonzero(blue.sum(axis=1) > blue.shape[1] * 0.25)[0]
    cols = np.nonzero(blue.sum(axis=0) > blue.shape[0] * 0.25)[0]
    if len(rows) < 10 or len(cols) < 10:
        return atlas.NS_MODE_BUTTON
    vp = g.vp
    sx, sy = vp.to_screen(x1, y1)
    cx = sx + (cols.min() + cols.max()) / 2
    cy = sy + (rows.min() + rows.max()) / 2
    lx, ly = vp.to_logical(cx, cy)
    return Point(lx, ly)


def mode_text_rect(g: Game) -> tuple[int, int, int, int]:
    """The label rect (NS_MODE_TEXT shape) centred on the button found on screen."""
    c = find_mode_button(g)
    x1, y1, x2, y2 = atlas.NS_MODE_TEXT
    hw, hh = (x2 - x1) // 2, (y2 - y1) // 2
    return c.x - hw, c.y - hh, c.x + hw, c.y + hh


def read_upgrade_mode(g: Game, style: str | None = None) -> str:
    """Current state of the mode button ('x1', 'x10', 'x100', 'next', 'max' or 'unknown').

    Classic style: dark text on the beige button of the U menu. New style: white text on the
    blue button of the main screen. Both compare the column profile of the label's last line
    with references recorded live (logical units, see _mode_signature).

    `style` overrides the style of the run: the interface detection asks for the new-style
    reading before the style is known (a fresh run starts on "classic", so the check meant to
    confirm the new style read the classic rect and always failed, 2026-09-09)."""
    if (style or g.style) == "new":
        rect = mode_text_rect(g)
        sig = _mode_signature(g, rect, light_text=True)
        refs = atlas.NS_MODE_SIGNATURES
    else:
        rect = atlas.HU_MODE_TEXT
        sig = _mode_signature(g, rect, light_text=False)
        refs = atlas.HU_MODE_SIGNATURES
    if sig is None:
        return "unknown"
    extent, profile = sig
    best, best_d = "unknown", 9.0
    for name, ref in refs.items():
        ref_extent, ref_profile = _ref_signature(ref, rect[2] - rect[0])
        d = float(np.abs(profile - ref_profile).sum())
        d += (abs(extent[0] - ref_extent[0]) + abs(extent[1] - ref_extent[1])) / 100
        if d < best_d:
            best, best_d = name, d
    return best if best_d < 0.35 else "unknown"


def set_next_milestone(g: Game) -> bool:
    """Click the mode button until it shows "Next milestone", whatever its current state."""
    toggle = find_mode_button(g) if g.style == "new" else atlas.HU_MILESTONE_TOGGLE
    park = atlas.NS_MODE_PARK if g.style == "new" else atlas.HU_MODE_PARK
    for attempt in range(6):  # five states plus one retry on a bad read
        g.move_to(park)
        g.sleep(400)
        state = read_upgrade_mode(g)
        if state == "unknown":
            # a label caught mid-transition: keep what was seen, wait and read again
            _save_mode_diagnostic(g, f"hero-mode-unknown{attempt + 1}.png")
            g.sleep(700)
            state = read_upgrade_mode(g)
        if state == "next":
            return True
        if state == "unknown":
            clicks = 1
        else:
            clicks = (atlas.HU_MODE_ORDER.index("next") - atlas.HU_MODE_ORDER.index(state)) % 5
        g.status(f"Hero Upgrades: mode button shows {state}, clicking {clicks} time(s)")
        for _ in range(clicks):
            g.move_to(toggle)
            g.sleep(400)
            g.click()
            g.sleep(500)
    _save_mode_diagnostic(g)
    g.toast("Hero Upgrades", "Could not set the Next milestone mode", 2)
    return False


def _save_mode_diagnostic(g: Game, name: str = "hero-mode-miss.png") -> None:
    """Keep the label region of an unreadable mode button next to the settings so the
    references can be extended from a real screen (one file per unknown read of a run)."""
    import os

    from firestone_bot.platform import capture

    try:
        rect = mode_text_rect(g) if g.style == "new" else atlas.HU_MODE_TEXT
        folder = os.path.dirname(os.path.abspath(g.map_state_path))
        capture.save_png(g.region_image(rect), os.path.join(folder, name))
    except Exception:
        log.debug("mode diagnostic not saved", exc_info=True)


def hero_upgrade_new_style(g: Game) -> None:
    """New adventure style: the hero row is on the main screen (no U menu). An orange card is
    upgradable; with Next milestone on, one click per card buys up to the milestone, otherwise
    one click buys one level (like the AHK x1 pass)."""
    s = g.settings
    milestone = s.flag("NextMilestone")
    if milestone:
        set_next_milestone(g)
    cap = int(s.get("SafetyCap") or 0)
    guard = DimGuard(g)
    clicks: dict[str, int] = {}

    def one_pass() -> None:
        for setting, probe, click in atlas.NS_HERO_CARDS:
            n = clicks.get(setting, 0)
            if not s.flag(setting) or (n and not milestone):
                continue
            start = n
            while not (cap and n >= cap) and n < 60 and _found(g, probe, guard):
                g.move_to(click)
                g.sleep(600)
                if guard.held():
                    continue  # dark since the card was read: read it again in the light
                g.click()
                g.sleep(800)
                g.move_to(atlas.NS_MODE_PARK)
                g.sleep(400)
                n += 1
                if not milestone:
                    break
            clicks[setting] = n
            if n > start:
                g.status(f"Hero Upgrades: {setting} clicked {n - start} time(s)")

    _passes(guard, one_pass)


def hero_upgrade(g: Game) -> None:
    g.focus()
    s = g.settings
    if s.flag("NoHero"):
        return
    if g.style == "new":
        g.toast("Hero Upgrades", "Upgrading heroes from the main-screen row", 1)
        hero_upgrade_new_style(g)
        return
    # open upgrade menu
    g.toast("Hero Upgrades", "Opening Hero Upgrade Menu", 2)
    g.key("u")
    g.sleep(1500)
    guard = DimGuard(g)
    clicks: dict[str, int] = {}
    if s.flag("NextMilestone"):
        # Rework: read the mode button's label and click to "Next milestone" from any state
        # (the AHK marker-pixel loop only worked when starting from x1).
        set_next_milestone(g)

        def one_pass() -> None:
            for setting, rect, click in atlas.HERO_UPGRADE_SLOTS:
                if s.flag(setting):
                    probe = Probe(*rect, atlas.GREEN_BUTTON_2, 3, f"hero_{setting}")
                    done = clicks.get(setting, 0)
                    clicks[setting] = click_hero_if_pixel_found(g, probe, click, guard, done)

    else:
        # Standard Single Check Mode: one click per hero

        def one_pass() -> None:
            for setting, rect, click in atlas.HERO_UPGRADE_SLOTS:
                if not s.flag(setting) or clicks.get(setting):
                    continue
                probe = Probe(*rect, atlas.GREEN_BUTTON, 3, f"hero_{setting}")
                while _found(g, probe, guard):
                    # held: dark since the hero was read, read again in the light
                    if g.tap(click, 1000, hold=guard.held):
                        clicks[setting] = 1
                        break

    _passes(guard, one_pass)
    big_close(g)
