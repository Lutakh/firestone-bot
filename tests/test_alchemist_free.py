"""The alchemist's free Speed up is told from the paid one by the gem icon, and the button,
not the brown timer pixel, decides whether a running experiment may be clicked."""

from pathlib import Path

import numpy as np
import pytest

from firestone_bot.features import alchemist
from firestone_bot.features.alchemist import FREE, OTHER, PAID, button_look, free_to_complete
from firestone_bot.platform.types import Rect
from firestone_bot.settings import Settings
from firestone_bot.vision import atlas
from firestone_bot.vision.probes import color_rgb, pixel_search_in
from firestone_bot.vision.viewport import Viewport
from tests.screens import still_game

GEM = (0x9D, 0x00, 0x9F)  # measured gem purple 0x9F009D (BGR)
OFF = "('Collect finished experiments' is off)"


def _button(orange: bool, gem=None, scale: float = 1.0):
    h, w = int(70 * scale), int(185 * scale)
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (200, 93, 102)  # BGR of the blue panel behind an idle slot
    if orange:
        r, g, b = color_rgb(atlas.ORANGE_1)
        img[int(10 * scale) : int(65 * scale), :] = (b, g, r)
    if gem is not None:
        s = int(22 * scale)
        y, x = int(30 * scale), int(50 * scale)
        img[y : y + s, x : x + s] = gem
    return img


class FakeGame:
    def __init__(self, reads, in_progress=False, collect=True, idle=False, done=False):
        self.reads = list(reads)  # images returned by successive region_image calls
        self.in_progress = in_progress  # the brown timer pixel
        self.idle = idle  # the idle slot's yellow marker
        self.done = done  # the green button (a complete slot's Collect, an idle slot's Start)
        self.settings = Settings()
        self.settings.set("AlchCollect", "1" if collect else "0")
        self.vars = {}
        self.clicks = []
        self.pointer = None
        self.lines = []
        self.captures = []

    def region_image(self, rect, anchor=None):
        return self.reads.pop(0) if len(self.reads) > 1 else self.reads[0]

    def sleep(self, ms):
        pass

    def move_to(self, point):
        self.pointer = point

    def click(self):
        self.clicks.append(self.pointer)

    def found(self, probe):
        kind = probe.name.rsplit("_", 1)[-1]
        return {"running": self.in_progress, "idle": self.idle, "done": self.done}.get(kind, False)

    def toast(self, title, text, seconds):
        self.lines.append(text)

    def save_diagnostic(self, name):
        self.captures.append(name)


class Clock(FakeGame):
    """A button that changes in time: `timeline` lists (ms, image), each image on screen from
    its time on, and sleep() moves the clock. A read made without waiting sees no late
    drawing."""

    def __init__(self, timeline, **kw):
        super().__init__([timeline[0][1]], **kw)
        self.t, self.timeline = 0, timeline

    def sleep(self, ms):
        self.t += ms

    def region_image(self, rect, anchor=None):
        return [img for t, img in self.timeline if t <= self.t][-1]


def _shares(img):
    orange, gem = alchemist.button_shares(img)
    return f"button orange {orange:.2f}, gem {gem:.3f}"


SLOT = atlas.ALCHEMY_SLOTS[0]


@pytest.mark.parametrize("scale", [0.5, 1.0, 2.2])
def test_looks_hold_at_every_client_size(scale):
    assert button_look(_button(True, GEM, scale)) == PAID
    assert button_look(_button(True, None, scale)) == FREE
    assert button_look(_button(False, None, scale)) == OTHER


def test_a_gem_shifted_by_a_colour_managed_capture_is_still_paid():
    """macOS captures shift colours by up to ~27 levels: the old mask read this gem as no
    gem at all, so a paid Speed up passed for free."""
    shifted = (147, 15, 165)  # BGR: r 165, g 15, b 147
    assert button_look(_button(True, shifted)) == PAID


def test_an_orange_shifted_by_a_colour_managed_capture_is_still_a_speed_up():
    """The Speed up's orange is matched within 40 levels: shifted by 27 on each channel, as a
    colour-managed capture may shift it, it still reads as a Speed up. A Speed up read as none,
    with the brown timer pixel missed as on 2026-09-13, would take the start click."""
    r, g, b = color_rgb(atlas.ORANGE_1)
    img = _button(False)
    img[10:65, :] = (b - 27, g + 27, r - 27)
    assert button_look(img) == FREE


def test_the_owners_free_speed_up_reads_free():
    """The owner's free Dragon Blood button (Windows, 1920x1009, the same on 2026-12-15 and
    2026-12-16): 83 % of the crop is orange within the tolerance, 14 % within 5 levels and 16 %
    within 6, so the crop holds the tolerance above 5 only; the shifted orange above holds it
    at 27 or more."""
    crop = np.load(Path(__file__).parent / "fixtures" / "alchemy-speed-up-free.npy")
    assert button_look(crop) == FREE


def test_the_owners_idle_start_button_is_no_speed_up():
    """The owner's idle Exotic Coins slot, from the same 2026-12-16 capture: the lower part of
    its green Start button, a gold coin and a number on it, and the panel below. 1.9 % of the
    crop is orange within the tolerance: it would read as a Speed up from a tolerance of 135
    on, or if less than 2 % of orange made one. Read as a free one, the slot would be left
    unstarted with the switch off."""
    crop = np.load(Path(__file__).parent / "fixtures" / "alchemy-start-coins.npy")
    assert button_look(crop) == OTHER


def test_paid_speed_up_is_never_free():
    assert free_to_complete(FakeGame([_button(True, GEM)]), SLOT) is False


def test_free_speed_up_and_idle_slot():
    assert free_to_complete(FakeGame([_button(True)]), SLOT) is True
    assert free_to_complete(FakeGame([_button(False)]), SLOT) is False


def test_a_gem_drawn_late_blocks_the_click():
    """The gem drawn 100 ms after the first read: the second read, CONFIRM_MS later, sees it."""
    g = Clock([(0, _button(True)), (100, _button(True, GEM))])
    assert free_to_complete(g, SLOT) is False


@pytest.mark.parametrize("first, second", [(False, True), (True, False)])
def test_a_speed_up_read_free_once_only_is_not_completed(first, second):
    """Both reads must find the free Speed up: one drawn between them is left to a later read,
    one gone by the second read is not clicked."""
    g = Clock([(0, _button(first)), (100, _button(second))])
    assert free_to_complete(g, SLOT) is False


def test_paid_button_never_clicked_even_when_the_brown_pixel_misses():
    """2026-09-13: the brown timer pixel missed on a running experiment and the start click
    landed on its paid Speed up."""
    g = FakeGame([_button(True, GEM)], in_progress=False)
    alchemist._start(g, SLOT, collect=True)
    assert g.clicks == []
    assert "costs gems" in g.lines[-1]


def test_free_button_found_at_start_is_completed_and_not_started_again():
    g = FakeGame([_button(True)], in_progress=False)
    alchemist._start(g, SLOT, collect=True)
    assert g.clicks == [SLOT.collect]
    assert "free to complete" in g.lines[-1]


def test_collect_off_never_clicks_a_free_button():
    for brown in (True, False):
        g = FakeGame([_button(True)], in_progress=brown, collect=False)
        alchemist._start(g, SLOT, collect=False)
        assert g.clicks == []
        assert g.lines[-1] == f"Dragon Blood experiment is free to complete, left as is {OFF}"


def test_unrecognised_running_button_is_logged_once_and_never_clicked():
    g = FakeGame([_button(False)], in_progress=True)
    alchemist._start(g, SLOT, collect=True)
    alchemist._start(g, SLOT, collect=True)
    assert g.clicks == []
    assert g.captures == ["alchemy-running-dragon.png"]
    assert g.lines[-1] == f"Dragon Blood experiment is running ({_shares(_button(False))})"


@pytest.mark.parametrize("collect", [True, False])
@pytest.mark.parametrize("gem", [None, GEM], ids=["free", "paid"])
def test_a_speed_up_drawn_after_the_first_read_gets_no_start_click(collect, gem):
    """The button read without a Speed up and the brown timer missed, then the Speed up drawn
    100 ms later: the re-read, CONFIRM_MS after the first, sees it, and no start click lands
    on it, free or paid, the switch on or off."""
    g = Clock([(0, _button(False)), (100, _button(True, gem))], collect=collect)
    alchemist._start(g, SLOT, collect=collect)
    assert g.clicks == []


def test_the_start_reads_a_free_button_twice_more_before_completing_it():
    """A Speed up the start reads free is read twice more, the second CONFIRM_MS later, before
    its click: a gem drawn 100 ms late keeps it unclicked."""
    g = Clock([(0, _button(True)), (100, _button(True, GEM))])
    alchemist._start(g, SLOT, collect=True)
    assert g.clicks == []
    assert g.lines[-1] == f"Dragon Blood experiment is running ({_shares(_button(True))})"


@pytest.mark.parametrize("name, orange, brown", [("running", False, True), ("free", True, False)])
def test_running_and_free_captures_are_kept_once_per_slot(name, orange, brown):
    """An unrecognised running button's capture and a free completion's: one per slot and
    session, each slot's under its own key."""
    g = FakeGame([_button(orange)], in_progress=brown)
    for slot in (SLOT, atlas.ALCHEMY_SLOTS[1], SLOT):
        alchemist._start(g, slot, collect=True)
    assert g.captures == [f"alchemy-{name}-dragon.png", f"alchemy-{name}-strange.png"]


def test_idle_slot_is_started():
    g = FakeGame([_button(False)], in_progress=False)
    alchemist._start(g, SLOT, collect=True)
    assert g.clicks == [SLOT.start]


def test_collect_off_leaves_a_complete_experiment_in_its_slot():
    """With the switch off no start click is made on a complete slot: its start point is on
    the green Collect button, so the click collected what the switch left (audit of the
    [Actions] switches, 2026-12-16). One capture per slot and session."""
    g = FakeGame([_button(False)], collect=False, done=True)
    alchemist._start(g, SLOT, collect=False)
    alchemist._start(g, SLOT, collect=False)
    assert g.clicks == []
    assert g.lines[-1] == f"Dragon Blood experiment is complete, left as is {OFF}"
    assert g.captures == ["alchemy-complete-dragon.png"]


def test_collect_off_keeps_one_complete_capture_per_slot():
    """One capture per slot and session, under its own key: a second slot's is kept, and the
    slot's free and running captures made earlier in the session (the switch on, then turned
    off: the settings are live) do not stand for it."""
    g = FakeGame([_button(True)])  # a free Speed up, the switch on: completed, its capture
    alchemist._start(g, SLOT, collect=True)
    g.reads, g.in_progress = [_button(False)], True  # running, its button not recognised
    alchemist._start(g, SLOT, collect=False)
    g.in_progress, g.done = False, True  # the experiment has completed since
    for slot in (SLOT, atlas.ALCHEMY_SLOTS[1], SLOT):
        alchemist._start(g, slot, collect=False)
    assert g.captures == [
        "alchemy-free-dragon.png",
        "alchemy-running-dragon.png",
        "alchemy-complete-dragon.png",
        "alchemy-complete-strange.png",
    ]


def test_collect_off_starts_an_idle_slot_whose_start_button_is_green():
    """An idle slot's Start button is green, as a complete slot's Collect button (the
    owner's captures, 2026-12-16): its yellow marker tells it apart."""
    g = FakeGame([_button(False)], collect=False, idle=True, done=True)
    alchemist._start(g, SLOT, collect=False)
    assert g.clicks == [SLOT.start] and g.captures == []


def test_collect_off_starts_a_slot_without_the_green_button():
    g = FakeGame([_button(False)], collect=False)
    alchemist._start(g, SLOT, collect=False)
    assert g.clicks == [SLOT.start]


def test_collect_on_starts_over_a_complete_slot_the_collect_pass_missed():
    """With the switch on, the start click collects a complete experiment the collect pass
    did not (the AHK's did the same): the slot starts at the next visit."""
    g = FakeGame([_button(False)], done=True)
    alchemist._start(g, SLOT, collect=True)
    assert g.clicks == [SLOT.start] and g.captures == []


KINDS = ("not_running", "complete", "free", "in_progress")
PROBES = {getattr(s, k).name: (s, k) for s in atlas.ALCHEMY_SLOTS for k in KINDS}


class Lab(FakeGame):
    """The alchemist's three slots, each idle, complete, free or paid (running, its speed-up
    costs gems; "paid-unread": its brown timer pixel missed, as on 2026-09-13). An idle slot
    (its marker and its green Start) and a free one (its orange button) read as on the
    owner's captures; a complete one (its green Collect) and a paid one (the free one's orange
    button, which the AHK's free probe took, with the gem) are modelled. A click on a slot's
    button collects a complete or free experiment (the slot is then idle) and starts an idle
    one; a click on a paid one fails the test. Its clock runs on the visit's waits."""

    def __init__(self, states, collect):
        super().__init__([_button(False)], collect=collect)
        self.states = dict(states)  # slot name -> "idle", "complete", "free" or "paid"
        self.settings.set("Coin", "1")  # the three slots run
        self.done_at = []  # (slot name, what a click did)
        self.screens = []  # require_screen's arguments
        self.focused = False
        self.parked = set()  # the pointer at each read made before the first start click
        self.started = False
        self.anchors = set()  # the anchors the probes and the button bodies are read at
        self.t, self.clicked_at = 0, None
        self.too_soon = []  # reads made less than a second after a click: ms since it

    def focus(self):
        self.focused = True

    def require_screen(self, p, expect, settle_ms=1500, via_town=False):
        assert self.focused, "the alchemist opened before the game was brought to the front"
        self.screens.append((p, expect, settle_ms, via_town))
        self.pointer = atlas.Point(0, 0)  # wherever the user may have moved it

    def sleep(self, ms):
        self.t += ms

    def _read_at(self):
        if not self.started:
            self.parked.add(self.pointer)
        if self.clicked_at is not None and self.t - self.clicked_at < 1000:
            self.too_soon.append(self.t - self.clicked_at)

    def found(self, probe):
        self._read_at()
        self.anchors.add(probe.anchor)
        slot, kind = PROBES[probe.name]
        state = self.states[slot.name]
        return {
            "not_running": state == "idle",
            "complete": state in ("idle", "complete"),  # an idle Start button is green too
            "free": state in ("free", "paid", "paid-unread"),  # the orange button
            "in_progress": state == "paid",
        }[kind]

    def region_image(self, rect, anchor=None):
        self._read_at()
        self.anchors.add(anchor)
        state = next(self.states[s.name] for s in atlas.ALCHEMY_SLOTS if s.button == rect)
        if state.startswith("paid"):
            return _button(True, GEM)
        return _button(state == "free")

    def click(self):
        super().click()
        slot = next(s for s in atlas.ALCHEMY_SLOTS if self.pointer in (s.collect, s.start))
        state = self.states[slot.name]
        assert not state.startswith("paid"), f"a click on {slot.name}'s paid speed-up"
        self.started = self.started or state == "idle"
        self.clicked_at = self.t
        self.states[slot.name] = "paid" if state == "idle" else "idle"
        self.done_at.append((slot.name, "started" if state == "idle" else "collected"))


def _visit(monkeypatch, states, collect):
    lab = Lab(states, collect)
    closed = []
    monkeypatch.setattr(alchemist, "big_close", closed.append)
    alchemist.alchemist(lab)
    assert closed == [lab]
    # the alchemist's screen required (a click by position on a town that is not open lands
    # anywhere, 2026-09-09), the slots read with the pointer parked off them until a start,
    # and a second at least after each click
    assert lab.screens == [(atlas.TOWN_ALCHEMIST, atlas.DIALOG_CLOSE_X, 1500, True)]
    assert lab.parked == {atlas.ALCHEMY_PARK}
    assert lab.too_soon == []
    # every probe and every button body read at the panel's anchor, the switch on or off
    assert lab.anchors == {atlas.ALCHEMY_ANCHOR}
    return lab


SLOTS = {"Dragon Blood": "complete", "Strange Dust": "free", "Exotic Coins": "idle"}


@pytest.mark.parametrize("done", [slot.name for slot in atlas.ALCHEMY_SLOTS])
def test_a_visit_with_collect_off_leaves_every_finished_experiment(monkeypatch, done):
    """The switch off: a complete experiment is left in its slot, a free one too, and only
    the idle slot is started, the complete one on each of the three slots."""
    free, idle = (slot.name for slot in atlas.ALCHEMY_SLOTS if slot.name != done)
    states = {done: "complete", free: "free", idle: "idle"}
    lab = _visit(monkeypatch, states, collect=False)
    assert lab.done_at == [(idle, "started")]
    assert lab.clicks == [next(s for s in atlas.ALCHEMY_SLOTS if s.name == idle).start]
    assert lab.states == {**states, idle: "paid"}
    assert lab.captures == [f"alchemy-complete-{done.split()[0].lower()}.png"]


def test_a_visit_with_collect_on_collects_then_starts_every_slot(monkeypatch):
    lab = _visit(monkeypatch, SLOTS, collect=True)
    assert lab.done_at == [
        ("Dragon Blood", "collected"),  # the collect pass
        ("Strange Dust", "collected"),  # the free pass
        ("Dragon Blood", "started"),
        ("Strange Dust", "started"),
        ("Exotic Coins", "started"),
    ]
    blood, dust, coin = atlas.ALCHEMY_SLOTS
    assert lab.clicks == [blood.collect, dust.collect, blood.start, dust.start, coin.start]
    assert set(lab.states.values()) == {"paid"}
    assert lab.lines == [  # the status lines the logs are counted by (MEASUREMENTS)
        "Dragon Blood experiment is complete",
        "Exotic Coins alchemy is not running",
        "Strange Dust experiment is free to complete",
        "Starting Dragon Blood experiment",
        "Starting Strange Dust experiment",
        "Starting Exotic Coins experiment",
    ]


@pytest.mark.parametrize("paid", ["paid", "paid-unread"])
def test_a_visit_with_collect_on_never_clicks_a_paid_speed_up(monkeypatch, paid):
    """A running experiment whose speed-up costs gems is passed by the collect pass, the free
    pass and the start, its brown timer read or not; the others are collected, then started."""
    states = {"Dragon Blood": paid, "Strange Dust": "complete", "Exotic Coins": "free"}
    lab = _visit(monkeypatch, states, collect=True)
    assert lab.done_at == [
        ("Strange Dust", "collected"),  # the collect pass
        ("Exotic Coins", "collected"),  # the free pass
        ("Strange Dust", "started"),
        ("Exotic Coins", "started"),
    ]
    assert lab.states["Dragon Blood"] == paid
    _, dust, coin = atlas.ALCHEMY_SLOTS
    assert lab.clicks == [dust.collect, coin.collect, dust.start, coin.start]
    paid_line = f"experiment is running, its speed-up costs gems ({_shares(_button(True, GEM))})"
    assert lab.lines == [
        "Strange Dust experiment is complete",
        "Exotic Coins experiment is free to complete",
        f"Dragon Blood {paid_line}",
        "Starting Strange Dust experiment",
        "Starting Exotic Coins experiment",
    ]


@pytest.mark.parametrize("collect", [True, False])
def test_each_start_is_given_the_switch(monkeypatch, collect):
    """Each slot's start is given the switch's value: with it on, a slot the passes read a
    moment too early is completed or collected at the start; with it off, left."""
    lab = Lab({s.name: "idle" for s in atlas.ALCHEMY_SLOTS}, collect)
    seen = []
    monkeypatch.setattr(alchemist, "_start", lambda g, slot, on: seen.append((slot.name, on)))
    monkeypatch.setattr(alchemist, "big_close", lambda g: None)
    alchemist.alchemist(lab)
    assert seen == [(s.name, collect) for s in atlas.ALCHEMY_SLOTS]


@pytest.mark.parametrize("state", ["idle", "complete", "free"])
@pytest.mark.parametrize("off", ["DragonBlood", "Dust", "Coin"])
def test_a_visit_never_touches_a_slot_the_user_does_not_run(monkeypatch, off, state):
    """A slot whose experiment the user does not run is neither collected, completed nor
    started, whatever it shows (a user's report, 2026-09-08: the dust experiment "collected"
    with Use dust off); the two others run paid experiments."""
    slot = atlas.ALCHEMY_SLOTS[("DragonBlood", "Dust", "Coin").index(off)]
    lab = Lab({s.name: "paid" for s in atlas.ALCHEMY_SLOTS} | {slot.name: state}, collect=True)
    lab.settings.set(off, "0" if off == "Coin" else "1")
    monkeypatch.setattr(alchemist, "big_close", lambda g: None)
    alchemist.alchemist(lab)
    assert lab.done_at == [] and lab.states[slot.name] == state


# -- the panel's anchor (measured 2026-12-17) -------------------------------------------------
# Where the live game draws the panel (the owner's PC, 2026-12-17, the game's window resized with
# platform/window's set_client_size; captures in captures/alch-panel-20261217, not committed):
# landmarks cut from the 1920x1009 capture (LANDMARKS: their centres there, logical px), scaled
# by the canvas scale and found by normalised cross-correlation in the capture of each shape
# (MEASURED: their centres, client px). Every one lies within 0.6 px of the centre anchor,
# across and down.
PANEL_AT = (0.5, 0.5)  # the measured anchor, independent of the atlas
LANDMARKS = {
    "info_button": (789.0, 226.0),
    "title": (1285.0, 228.0),
    "dust_start": (1290.0, 766.0),  # Strange Dust's green Start button, with its dust and "40"
    "coin_start": (1637.0, 766.0),  # Exotic Coins', with its coin and "1250"
    "total_button": (1286.0, 925.0),
    "panel_br_corner": (1802.5, 993.5),
}
_M = ("info_button", "title", "dust_start", "coin_start", "total_button", "panel_br_corner")
# fmt: off
MEASURED = {
    shape: dict(zip(_M, points, strict=True))
    for shape, points in {
        (1280, 720): [(517.8, 139.2), (871.8, 140.4), (875.5, 524.5), (1123.1, 524.5),
                      (872.6, 637.8), (1240.7, 687.2)],
        (1600, 900): [(647.5, 173.9), (1089.8, 175.5), (1094.4, 655.5), (1404.0, 655.5),
                      (1091.0, 797.4), (1551.3, 858.7)],
        (1600, 1000): [(647.5, 223.9), (1089.8, 225.5), (1094.4, 705.5), (1404.0, 705.5),
                       (1091.0, 847.4), (1551.3, 908.7)],
        (1500, 1000): [(606.9, 241.3), (1021.9, 242.8), (1025.9, 692.8), (1316.1, 692.8),
                       (1022.6, 825.7), (1454.6, 883.2)],
        (1280, 960): [(517.8, 259.2), (871.8, 260.4), (875.5, 644.5), (1123.1, 644.5),
                      (872.6, 757.8), (1240.7, 807.2)],
        (1250, 1000): [(505.6, 284.3), (851.5, 285.6), (855.1, 660.6), (1096.9, 660.7),
                       (852.1, 771.5), (1212.4, 819.3)],
        (1000, 1000): [(404.8, 327.3), (681.2, 328.5), (683.8, 628.4), (877.2, 628.4),
                       (681.5, 717.3), (970.2, 755.2)],
        (1920, 960): [(797.4, 185.4), (1269.4, 187.2), (1274.1, 699.2), (1604.3, 699.2),
                      (1270.4, 850.4), (1761.4, 915.8)],
        (1920, 914): [(805.0, 176.6), (1254.2, 178.6), (1259.1, 665.7), (1573.4, 665.7),
                      (1255.1, 810.0), (1723.3, 871.7)],
        (1920, 810): [(822.8, 156.5), (1220.8, 158.2), (1224.7, 590.0), (1503.2, 590.0),
                      (1221.7, 717.7), (1636.5, 773.0)],
        (1920, 720): [(837.8, 139.2), (1191.8, 140.4), (1195.5, 524.5), (1443.1, 524.5),
                      (1192.6, 637.8), (1560.7, 687.2)],
        (1920, 540): [(868.4, 104.6), (1133.9, 105.3), (1136.5, 393.6), (1322.1, 393.6),
                      (1134.7, 478.6), (1411.5, 514.8)],
    }.items()
}
# fmt: on


@pytest.mark.parametrize("w, h", list(MEASURED))
def test_the_live_panel_is_drawn_centred_at_every_measured_shape(w, h):
    """Each landmark of the live panel lies within a pixel of where the centre anchor puts it,
    and the anchors of the thirds rule, which the slots' entries had, put one of them 20 px
    off at least at every measured shape (Exotic Coins' start 45 px at 1280x720, 189 at 1920x810
    and 446 at 1920x540 across, 120 down at 1280x960)."""
    vp = Viewport(Rect(0, 0, w, h))
    off = []
    for name, (mx, my) in MEASURED[(w, h)].items():
        sx, sy = vp.to_screen_f(*LANDMARKS[name], PANEL_AT)
        assert abs(sx - mx) <= 1 and abs(sy - my) <= 1, (name, round(sx, 1), round(sy, 1))
        tx, ty = vp.to_screen_f(*LANDMARKS[name])  # the thirds rule's anchor
        off.append(max(abs(tx - mx), abs(ty - my)))
    assert max(off) > 20


def test_every_slot_entry_takes_the_measured_anchor():
    """The probes and points of every slot, and its button's body (read by _read), are at the
    measured anchor and in their own slot's column."""
    assert atlas.ALCHEMY_ANCHOR == PANEL_AT
    for slot in atlas.ALCHEMY_SLOTS:
        left, _, right, _ = BODY[slot.name]
        for kind in KINDS:
            p = getattr(slot, kind)
            assert p.anchor == PANEL_AT and left < p.x1 < p.x2 < right, (slot.name, kind)
        for p in (slot.collect, slot.start):
            assert p.anchor == PANEL_AT and left < p.x < right, (slot.name, p)
        assert left < slot.button[0] < slot.button[2] < right, slot.name


@pytest.mark.parametrize("w, h", list(MEASURED))
def test_the_slots_are_read_with_the_pointer_left_of_the_panel(w, h):
    """A hovered button is drawn lighter: the park point stays well left of the panel's "i"
    button, which is at its left edge, at every measured shape."""
    vp = Viewport(Rect(0, 0, w, h))
    p = atlas.ALCHEMY_PARK
    x, _ = vp.to_screen_f(p.x, p.y, p.anchor)
    assert x < MEASURED[(w, h)]["info_button"][0] - 200 * vp.rel_scale


# Measured on the owner's capture of 2026-12-16 (1920x1009, logical px): the part of an idle
# slot's '?' marker inside Strange Dust's probe (13 x 10 px; Exotic Coins', inside its own
# probe, 14 x 8), its green button's body (216 x 49 px), the slots 347 px apart (Dragon
# Blood's drawn one slot left of Strange Dust's).
DOT = {
    "Dragon Blood": (932, 515, 944, 524),
    "Strange Dust": (1279, 515, 1291, 524),
    "Exotic Coins": (1626, 517, 1639, 524),
}
BODY = {
    "Dragon Blood": (834, 739, 1049, 787),
    "Strange Dust": (1181, 739, 1396, 787),
    "Exotic Coins": (1528, 739, 1743, 787),
}
YELLOW, GREEN = (0x00, 0xC7, 0xFF), (0x08, 0xA0, 0x0A)  # BGR of 0xFFC700 and GREEN_BUTTON
# The bench draws the panel at the measured anchor: at the measured shapes and at those of the
# reviews of the switch's fix. 16:9, where the thirds rule's columns were 63 logical px off;
# clients taller than 16:9 (the maximised windows of 16:10 screens among them), where its rows
# were off too; 2880x1369 and 1920x920, where the green read fell past the button while the
# start point stayed on it; 2432x1080, its columns 176 px off; 21:9 screens, full screen
# (3440x1440, 3840x1600) and maximised (2560x1009, 3440x1369), where Strange Dust's start point
# fell on Exotic Coins' button.
# fmt: off
SHAPES = sorted(set(MEASURED) | {
    (1920, 1009), (1920, 1080), (2560, 1440), (1366, 697), (1920, 1032), (2560, 1302),
    (1920, 1050), (1920, 1100), (1920, 1129), (1440, 829), (1680, 979), (2560, 1529),
    (1280, 1024), (2880, 1369), (2432, 1080), (1920, 920), (3440, 1440), (3840, 1600),
    (2560, 1009), (3440, 1369),
})
# fmt: on


def _boxes(vp: Viewport, complete=()):
    """Where the panel draws each slot's green button and the marker's dot of each idle one
    (the slots named in `complete` show none): (client rect, BGR)."""
    out = []
    for name, body in BODY.items():
        boxes = [(body, GREEN)] + ([] if name in complete else [(DOT[name], YELLOW)])
        for (x1, y1, x2, y2), bgr in boxes:
            sx1, sy1 = vp.to_screen_f(x1, y1, PANEL_AT)
            sx2, sy2 = vp.to_screen_f(x2 + 1, y2 + 1, PANEL_AT)
            out.append(((round(sx1), round(sy1), round(sx2), round(sy2)), bgr))
    return out


def _panel(w: int, h: int, complete=()):
    """A w x h client showing the three slots (see _boxes)."""
    vp = Viewport(Rect(0, 0, w, h))
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (200, 93, 102)  # the panel's blue
    for (x1, y1, x2, y2), bgr in _boxes(vp, complete):
        img[y1:y2, x1:x2] = bgr
    return img, vp


class Screen(FakeGame):
    """_start's reads made on a drawn client as Game makes them: probes by Viewport and
    pixel_search_in, a button's body by its corners at the anchor it is read at."""

    def __init__(self, img, vp, collect=False):
        super().__init__([img], collect=collect)
        self.img, self.vp = img, vp

    def region_image(self, rect, anchor=None):
        x1, y1 = self.vp.to_screen(rect[0], rect[1], anchor)
        x2, y2 = self.vp.to_screen(rect[2], rect[3], anchor)
        return self.img[y1:y2, x1:x2].copy()

    def found(self, probe):
        rect = self.vp.probe_rect_screen(probe)
        var = probe.variation + self.vp.variation_boost()
        client = Rect(0, 0, self.vp.client.w, self.vp.client.h)
        return pixel_search_in(self.img, client, rect, probe.color, var) is not None


def _in_button(vp, slot, point):
    """A click on `point` lands inside the slot's own button (all three are drawn alike: the
    colour under the click would not tell a neighbour's)."""
    x1, y1, x2, y2 = BODY[slot.name]
    left, top = vp.to_screen_f(x1, y1, PANEL_AT)
    right, bottom = vp.to_screen_f(x2 + 1, y2 + 1, PANEL_AT)
    sx, sy = vp.to_screen(point.x, point.y, point.anchor)
    return left <= sx < right and top <= sy < bottom


@pytest.mark.parametrize("w, h", SHAPES)
def test_an_idle_slot_is_started_with_collect_off_at_every_shape(w, h):
    """Read at the panel's anchor, an idle slot's marker and green Start button read at every
    shape, and the start click lands on that slot's button. (At the thirds rule's anchors the
    marker missed an idle Strange Dust or Exotic Coins slot at 16:9 and at 1440x829 while the
    green button still read, and the switch off left them unstarted.)"""
    img, vp = _panel(w, h)
    for slot in atlas.ALCHEMY_SLOTS:
        g = Screen(img, vp)
        assert alchemist._idle(g, slot) and alchemist._green(g, slot), slot.name
        assert _in_button(vp, slot, slot.start) and _in_button(vp, slot, slot.collect), slot.name
        alchemist._start(g, slot, collect=False)
        assert g.clicks == [slot.start], (slot.name, g.lines[-1])


@pytest.mark.parametrize("w, h", SHAPES)
def test_a_complete_slot_is_left_with_collect_off_next_to_idle_ones(w, h):
    """A complete slot, its green button read and no marker read (its neighbours' are 347 px
    away), is left as is; the idle slots beside it are started. (At the thirds rule's anchors
    a complete Strange Dust or Exotic Coins slot's green read fell past its button at 2880x1369
    and 1920x920 while the start point stayed on it, and the start click collected it.)"""
    for done in atlas.ALCHEMY_SLOTS:
        img, vp = _panel(w, h, complete={done.name})
        for slot in atlas.ALCHEMY_SLOTS:
            g = Screen(img, vp)
            alchemist._start(g, slot, collect=False)
            if slot is done:
                assert alchemist._green(g, slot), slot.name
                assert g.clicks == [] and "complete, left as is" in g.lines[-1], slot.name
            else:
                assert g.clicks == [slot.start], (done.name, slot.name, g.lines[-1])


# Fixture alchemy-panel-shapes-dec17.npz: the live panel (the owner's PC, 2026-12-17: Dragon
# Blood running, its speed-up costing gems; Strange Dust and Exotic Coins idle) at 1920x1009,
# 32:9 (1920x540), 21:9 (1920x810), 4:3 (1280x960) and 1:1 (1000x1000): each slot's marker box
# and button box (its button's body, probes and points, 6 logical px around them), cut at the
# measured anchor from the captures of MEASURED (key "<w>x<h>_<dragon|strange|exotic>_<marker|
# button>"); "<key>_at" = (x, y, client w, client h) of the crop's top-left corner.
LIVE = np.load(Path(__file__).parent / "fixtures" / "alchemy-panel-shapes-dec17.npz")
LIVE_SHAPES = [(1920, 1009), (1920, 540), (1920, 810), (1280, 960), (1000, 1000)]


def _live(w: int, h: int):
    """The live crops pasted at their places on a client of the panel's blue."""
    img = np.zeros((h, w, 3), np.uint8)
    img[:, :] = (200, 93, 102)
    for slot in atlas.ALCHEMY_SLOTS:
        for part in ("marker", "button"):
            key = f"{w}x{h}_{alchemist._key(slot)}_{part}"
            x, y, cw, ch = (int(v) for v in LIVE[key + "_at"])
            assert (cw, ch) == (w, h)
            crop = LIVE[key]
            img[y : y + crop.shape[0], x : x + crop.shape[1]] = crop
    return img, Viewport(Rect(0, 0, w, h))


def _button_box(img, vp, slot, idle):
    """The live button's extent around the slot's start point: its green body (an idle slot's
    Start) or its orange one (a running slot's Speed up), client px."""
    key = f"{vp.client.w}x{vp.client.h}_{alchemist._key(slot)}_button"
    x, y, _, _ = (int(v) for v in LIVE[key + "_at"])
    crop = LIVE[key].astype(int)
    b, g, r = crop[..., 0], crop[..., 1], crop[..., 2]
    body = (g > 120) & (g > r + 60) & (g > b + 60) if idle else (r > 200) & (g > 100) & (b < 120)
    ys, xs = np.nonzero(body)
    return x + xs.min(), y + ys.min(), x + xs.max(), y + ys.max()


@pytest.mark.parametrize("collect", [True, False])
@pytest.mark.parametrize("w, h", LIVE_SHAPES)
def test_the_live_panel_is_read_and_clicked_at_other_shapes(w, h, collect):
    """On the live panel at 32:9, 21:9, 4:3 and 1:1 as at 1920x1009, the idle slots read their
    marker and their green Start button, no Speed up and no brown timer, and are started by a
    click inside their button; the running Dragon Blood reads none of the idle slot's signs,
    its speed-up reads paid and it is not clicked, the switch on or off."""
    img, vp = _live(w, h)
    for slot in atlas.ALCHEMY_SLOTS:
        idle = slot is not atlas.ALCHEMY_SLOTS[0]
        g = Screen(img, vp, collect)
        assert alchemist._idle(g, slot) == idle and alchemist._green(g, slot) == idle, slot.name
        assert g.found(slot.in_progress) == (not idle), slot.name
        assert button_look(alchemist._read(g, slot)) == (OTHER if idle else PAID), slot.name
        x1, y1, x2, y2 = _button_box(img, vp, slot, idle)
        for p in (slot.start, slot.collect):
            sx, sy = vp.to_screen(p.x, p.y, p.anchor)
            assert x1 + 2 <= sx <= x2 - 2 and y1 + 2 <= sy <= y2 - 2, (slot.name, p)
        alchemist._start(g, slot, collect)
        if idle:
            assert g.clicks == [slot.start], (slot.name, g.lines[-1])
        else:
            assert g.clicks == [] and "its speed-up costs gems" in g.lines[-1], slot.name


@pytest.mark.parametrize("w, h", LIVE_SHAPES)
def test_the_game_carries_the_panels_anchor_to_its_reads_and_its_mouse(monkeypatch, w, h):
    """The same live panel through the real Game (Screen above redoes its reads): each entry's
    anchor reaches the captures (Game.search, Game.region_image) and the mouse (Game.move_to)."""
    img, vp = _live(w, h)
    g, moves = still_game(monkeypatch, img)
    for slot in atlas.ALCHEMY_SLOTS:
        idle = slot is not atlas.ALCHEMY_SLOTS[0]
        assert alchemist._idle(g, slot) == idle and alchemist._green(g, slot) == idle, slot.name
        assert button_look(alchemist._read(g, slot)) == (OTHER if idle else PAID), slot.name
        x1, y1, x2, y2 = _button_box(img, vp, slot, idle)
        for p in (slot.start, slot.collect):
            g.move_to(p)
            sx, sy = moves[-1]
            assert x1 + 2 <= sx <= x2 - 2 and y1 + 2 <= sy <= y2 - 2, (slot.name, p)
