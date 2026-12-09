"""Hero upgrades wait out a dimming of the screen.

Every 25 stages the game plays a stage-change animation that darkens the screen for a moment:
an upgrade probe read then missed, and the heroes left were not upgraded until the next cycle
("It would be great if it would wait 2 seconds in this case and proceed afterwards", a player,
2026-12-09).

The fakes darken the screen uniformly, as measured on the captures of 2026-12-09: the
new-style mode button misses from 0.97 of the light, the upgrade probes from 0.95."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from firestone_bot import game as game_mod
from firestone_bot.features import hero_upgrade as hu
from firestone_bot.game import Game
from firestone_bot.platform.types import Rect, WindowInfo
from firestone_bot.settings import Settings
from firestone_bot.vision import atlas, layouts
from firestone_bot.vision.viewport import Viewport

LIT, DARK = 200.0, 40.0
BUTTON_SHARE = 0.97  # the mode button reads from this share of the light
CARD_SHARE = 0.95  # an upgrade probe reads from this share of the light


class Screen:
    """A screen on a clock: its level is `level(ms)`; `ups[i]` upgrades wait on hero i, whose
    probe only reads (and click only lands) while the screen is lit enough."""

    style = "new"

    def __init__(self, ups, level, path, slots):
        self.ups = list(ups)
        self.level = level
        self.ms = 0
        self.settings = Settings(path=path, loaded=True)
        for setting in slots:
            self.settings.set(setting, 1)
        self.settings.set("NextMilestone", 1)
        self.settings.set("SafetyCap", 0)
        self.lines: list[str] = []
        self.captures = 0
        self.covered = False  # a window over the new-style mode button

    def light(self) -> float:
        return self.level(self.ms)

    def lit(self) -> bool:
        return self.light() >= CARD_SHARE * LIT

    def now(self) -> float:
        return self.ms / 1000

    def sleep(self, ms) -> None:
        self.ms += ms

    def client_image(self):
        self.captures += 1
        return np.full((16, 16, 3), self.light(), np.float32), None

    def button(self, probe) -> bool | None:
        """The mode button's probes (any anchor); None for another probe."""
        if probe.name == atlas.NS_STYLE_PROBE.name:
            return not self.covered and self.light() >= BUTTON_SHARE * LIT
        if probe.name == atlas.NS_STYLE_PROBE_HOVER.name:
            return False
        return None

    def hit(self, i) -> None:
        if i is not None and self.lit() and self.ups[i] > 0:
            self.ups[i] -= 1

    def status(self, text) -> None:
        self.lines.append(text)

    def said(self, words) -> int:
        return sum(words in line for line in self.lines)


class Row(Screen):
    """The new-style hero row of the main screen (NS_HERO_CARDS)."""

    def __init__(self, ups, level, path):
        super().__init__(ups, level, path, [s for s, _p, _c in atlas.NS_HERO_CARDS])
        self.cards = {probe: i for i, (_s, probe, _c) in enumerate(atlas.NS_HERO_CARDS)}
        self.points = {click: i for i, (_s, _p, click) in enumerate(atlas.NS_HERO_CARDS)}
        self.pointer = None

    def found(self, probe):
        seen = self.button(probe)
        if seen is not None:
            return seen
        return self.lit() and self.ups[self.cards[probe]] > 0

    def move_to(self, p):
        self.pointer = p

    def click(self):
        self.hit(self.points.get(self.pointer))


class Panel(Screen):
    """The classic U panel (HERO_UPGRADE_SLOTS)."""

    style = "classic"
    hover_ms = 150  # the tap's hover (fast timing; 1000 in safe timing)

    def __init__(self, ups, level, path):
        super().__init__(ups, level, path, [s for s, _r, _c in atlas.HERO_UPGRADE_SLOTS])
        self.slots = {f"hero_{s}": i for i, (s, _r, _c) in enumerate(atlas.HERO_UPGRADE_SLOTS)}
        self.points = {click: i for i, (_s, _r, click) in enumerate(atlas.HERO_UPGRADE_SLOTS)}

    def found(self, probe):
        return self.lit() and self.ups[self.slots[probe.name]] > 0

    def click_point(self, p):
        self.hit(self.points.get(p))

    def tap(self, p, settle_ms=0, expect=None, hold=None):
        self.sleep(self.hover_ms)
        if hold is not None and hold():
            return False
        self.hit(self.points.get(p))
        self.sleep(settle_ms)
        return True

    def move(self, x, y):
        pass

    def heartbeat(self, *a, **k):
        pass

    def focus(self):
        pass

    def toast(self, *a, **k):
        pass

    def key(self, k):
        pass


@pytest.fixture
def row(monkeypatch, tmp_path):
    monkeypatch.setattr(hu, "set_next_milestone", lambda g: True)
    return lambda ups, level: Row(ups, level, str(tmp_path / "settings.ini"))


@pytest.fixture
def panel(monkeypatch, tmp_path):
    monkeypatch.setattr(hu, "set_next_milestone", lambda g: True)
    monkeypatch.setattr(hu, "big_close", lambda g: None)
    return lambda ups, level: Panel(ups, level, str(tmp_path / "settings.ini"))


def cards(n):
    """`n` upgrades on every card of the row."""
    return [n] * len(atlas.NS_HERO_CARDS)


def heroes(n):
    """`n` upgrades on every hero of the classic panel."""
    return [n] * len(atlas.HERO_UPGRADE_SLOTS)


def dark(start, end, low=DARK):
    """A dimming between `start` and `end` ms."""
    return lambda ms: low if start <= ms < end else LIT


# --- new style: the mode button tells a dimming from a real miss ---------------------------


def test_a_short_dimming_is_waited_out_and_every_card_upgraded(row):
    # the screen goes dark 4 s in, for 1.5 s (each click takes 1.8 s)
    g = row(cards(2), dark(4000, 5500))
    hu.hero_upgrade_new_style(g)
    assert g.ups == cards(0)
    assert g.said("went dark") == 1
    assert g.captures == 0  # the button decides: no capture of the client


def test_without_the_guard_the_dimming_skipped_cards(row, monkeypatch):
    """The bug: the same row with the guard off leaves cards for the next cycle."""
    monkeypatch.setattr(hu.DimGuard, "waited_out", lambda self: False)
    monkeypatch.setattr(hu.DimGuard, "missed_in_dim", lambda self: False)
    monkeypatch.setattr(hu.DimGuard, "held", lambda self: False)
    g = row(cards(2), dark(4000, 5500))
    hu.hero_upgrade_new_style(g)
    assert g.ups != cards(0)


def test_a_lit_screen_costs_no_wait(row):
    g = row([1, 0, 2, 0, 0, 0, 0], lambda ms: LIT)
    hu.hero_upgrade_new_style(g)
    assert sum(g.ups) == 0
    assert not g.said("dark")
    assert g.ms == 1800 * 3  # three clicks, no wait and no second pass
    assert g.captures == 0


def test_the_shoulders_of_a_dimming_are_waited_out_too(row):
    # 0.9 of the light: the cards miss (from 0.95) and the button with them (from 0.97), the
    # level well above the level guard's DIM_SHARE: the button alone tells the dimming
    g = row(cards(2), dark(4000, 5500, low=0.9 * LIT))
    hu.hero_upgrade_new_style(g)
    assert g.ups == cards(0)
    assert g.said("went dark") == 1 and g.captures == 0


def test_a_click_that_would_fall_in_a_dimming_is_held(row):
    # one click per card: the first card is read lit, the screen goes dark during the 600 ms
    # before its click; the click waits for the light rather than being lost and counted
    # (review, 2026-12-09)
    g = row(cards(2), dark(300, 2500))
    g.settings.set("NextMilestone", 0)
    hu.hero_upgrade_new_style(g)
    assert g.ups == cards(1)
    assert g.said("went dark") == 1


def test_a_step_started_in_the_dark_waits_for_the_button(row):
    g = row(cards(1), dark(0, 1500))
    hu.hero_upgrade_new_style(g)
    assert g.ups == cards(0)
    assert g.said("does not show") == 1
    assert g.captures == 0  # the button came back: no level guard


def test_a_window_over_the_button_costs_one_wait_then_the_level_decides(row):
    g = row(cards(1), lambda ms: LIT)
    g.covered = True
    hu.hero_upgrade_new_style(g)
    assert g.ups == cards(0)
    assert g.said("does not show") == 1
    assert not g.said("went dark")
    assert g.ms <= hu.DIM_WAIT_MS + 1800 * len(atlas.NS_HERO_CARDS) + 2 * hu.DIM_POLL_MS


def test_a_darker_zone_for_good_is_waited_once(row):
    # after the stage change the screen stays at 60 % of its level: one wait that times
    # out, then the upgrades go on as before
    g = row(cards(1), lambda ms: LIT if ms < 2000 else LIT * 0.6)
    hu.hero_upgrade_new_style(g)
    assert g.said("went dark") == 1
    assert g.said("stayed dark") == 1
    assert g.ms <= 1800 * 2 + hu.DIM_WAIT_MS + hu.DIM_POLL_MS


def test_the_guard_waits_at_most_dim_wait_ms(row):
    g = row(cards(0), lambda ms: LIT if ms == 0 else DARK)
    guard = hu.DimGuard(g)
    g.ms = 10  # the screen went dark since
    assert guard.waited_out() is True
    assert 10 + hu.DIM_WAIT_MS <= g.ms <= 10 + hu.DIM_WAIT_MS + hu.DIM_POLL_MS
    # timed out: no more waits in this step
    assert guard.waited_out() is False


def test_without_next_milestone_a_hero_is_clicked_once_over_both_passes(row):
    # one click per card and cycle in the other modes, even when a dimming brings a second
    # pass: the screen is dark as the second card is read
    g = row(cards(3), dark(1700, 3200))
    g.settings.set("NextMilestone", 0)
    hu.hero_upgrade_new_style(g)
    assert g.ups == cards(2)
    assert g.said("went dark") == 1


def test_the_safety_cap_holds_over_both_passes(row):
    # dark as the second card is first read (5.4 s: three clicks of 1.8 s on the first)
    g = row(cards(5), dark(5300, 6500))
    g.settings.set("SafetyCap", 3)
    hu.hero_upgrade_new_style(g)
    assert g.said("went dark") == 1
    assert g.ups == cards(2)  # 3 clicks per card, not 3 per pass


# --- classic style: the client's level ------------------------------------------------------


def test_the_classic_panel_waits_out_a_dimming(panel):
    # Next milestone: 300 ms a click after the U menu's 1.5 s; dark from the fourth click of
    # the first hero for 1.5 s
    g = panel(heroes(6), dark(2650, 4150))
    hu.hero_upgrade(g)
    assert g.ups == heroes(0)
    assert g.said("went dark") == 1


def test_without_the_guard_the_classic_panel_skipped_heroes(panel, monkeypatch):
    monkeypatch.setattr(hu.DimGuard, "waited_out", lambda self: False)
    monkeypatch.setattr(hu.DimGuard, "missed_in_dim", lambda self: False)
    g = panel(heroes(6), dark(2650, 4150))
    hu.hero_upgrade(g)
    assert g.ups != heroes(0)


def test_the_classic_panel_catches_a_miss_in_the_shoulders(panel):
    # 0.9 of the light: the probes miss but the level is above DIM_SHARE (no wait); the pass
    # is read again once the light is back
    g = panel(heroes(6), dark(2650, 4150, low=0.9 * LIT))
    hu.hero_upgrade(g)
    assert g.ups == heroes(0)
    assert not g.said("went dark")


def test_a_classic_pass_ending_in_the_dark_runs_again_in_the_light(panel):
    # the guardian, last of the pass, read as the fade starts (0.9 of the light: no wait),
    # then the dark plateau: the light is waited for and the pass run again (review,
    # 2026-12-09: the plateau read as the steady level hid the miss)
    g = panel(
        [0] * (len(atlas.HERO_UPGRADE_SLOTS) - 1) + [1],
        lambda ms: LIT if ms < 3500 else 0.9 * LIT if ms < 3700 else DARK if ms < 5200 else LIT,
    )
    hu.hero_upgrade(g)
    assert g.ups == heroes(0)
    assert g.said("went dark") == 1


def test_a_lit_classic_panel_costs_no_second_pass(panel):
    g = panel([1, 0, 2, 0, 0, 0, 0], lambda ms: LIT)
    hu.hero_upgrade(g)
    assert sum(g.ups) == 0
    assert not g.said("dark")
    # the U menu, one move per hero, three clicks, one steady read after the pass
    assert g.ms == 1500 + 300 * len(atlas.HERO_UPGRADE_SLOTS) + 300 * 3 + hu.DIM_POLL_MS


def test_the_classic_single_click_mode_clicks_each_hero_once(panel):
    g = panel(heroes(3), dark(1500, 1600))  # dark as the pass reads its probes
    g.settings.set("NextMilestone", 0)
    hu.hero_upgrade(g)
    assert g.ups == heroes(2)


def test_a_classic_click_that_would_fall_in_a_dimming_is_held(panel):
    # one click per hero in safe timing (the tap hovers 1 s): the first hero is read lit, the
    # screen goes dark during the hover; its click waits for the light rather than being
    # lost and counted (review, 2026-12-09)
    g = panel(heroes(2), dark(2000, 3500))
    g.hover_ms = 1000
    g.settings.set("NextMilestone", 0)
    hu.hero_upgrade(g)
    assert g.ups == heroes(1)
    assert g.said("went dark") == 1


def test_a_failed_capture_leaves_the_probes_alone(panel):
    g = panel(heroes(1), lambda ms: LIT)

    def broken():
        raise OSError("capture failed")

    g.client_image = broken
    hu.hero_upgrade(g)
    assert g.ups == heroes(0)


def test_the_classic_count_carries_over_both_passes(panel):
    setting, rect, click = atlas.HERO_UPGRADE_SLOTS[0]
    probe = atlas.Probe(*rect, atlas.GREEN_BUTTON_2, 3, f"hero_{setting}")
    g = panel([4] + [0] * (len(atlas.HERO_UPGRADE_SLOTS) - 1), dark(500, 1500))
    g.settings.set("SafetyCap", 3)
    guard = hu.DimGuard(g)
    n = hu.click_hero_if_pixel_found(g, probe, click, guard)
    assert n == 3 and g.ups[0] == 1 and guard.waited
    # a second pass with the cap reached clicks nothing more
    assert hu.click_hero_if_pixel_found(g, probe, click, guard, n) == 3 and g.ups[0] == 1


# --- the mode button on real captures --------------------------------------------------------
# mode-button-dec09.npz: the new-style main screen around the blue mode button, cut from the
# owner's window resized (captures/dec09/live-before-mail and sizes/*-main, 2026-12-09): for
# each client shape `<shape>_img` (BGR) and `<shape>_at` (its x, y in the client, then the
# client's w, h)
BUTTON = np.load(Path(__file__).parent / "fixtures" / "mode-button-dec09.npz")
SHAPES = ["1920x1009", "1920x800", "1280x720", "1400x1009", "1600x1000"]


def _main_screen(monkeypatch, shape):
    """A real Game over the capture of `shape`, black but around the mode button."""
    crop = BUTTON[f"{shape}_img"]
    x, y, w, h = (int(v) for v in BUTTON[f"{shape}_at"])
    img = np.zeros((h, w, 3), np.uint8)
    img[y : y + crop.shape[0], x : x + crop.shape[1]] = crop
    g = Game(Settings(), time_scale=0.0001)
    client = Rect(0, 0, w, h)
    g.window = WindowInfo(1, "Firestone", 1, "Firestone.exe", client, client, True, False)
    g.vp = Viewport(client)
    g.style = "new"
    monkeypatch.setattr(game_mod.capture, "grab", lambda r: img[r.y : r.y + r.h, r.x : r.x + r.w])
    return g


@pytest.mark.parametrize("shape", SHAPES)
def test_the_mode_button_reads_at_every_screen_shape(monkeypatch, shape):
    g = _main_screen(monkeypatch, shape)
    lines = []
    monkeypatch.setattr(g, "status", lines.append)
    guard = hu.DimGuard(g)
    assert guard.button and lines == []  # no wait for the button as the step starts


def test_the_style_probe_alone_misses_the_button_on_a_wide_client(monkeypatch):
    """The style probe follows the window's right edge, the button the centred bottom bar:
    at 1920x800 the hero step waited 4 s every cycle for it (review, 2026-12-09)."""
    g = _main_screen(monkeypatch, "1920x800")
    assert not layouts.new_style_seen(g) and hu._button_seen(g)
