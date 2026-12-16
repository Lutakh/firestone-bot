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

    def region_image(self, rect):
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

    def region_image(self, rect):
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
        self.anchors = set()  # the anchors the probes are read at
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

    def region_image(self, rect):
        self._read_at()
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
    if collect:  # with the switch on, every probe is read at its own anchor only
        assert lab.anchors == {None}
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


# -- the panel's anchor (reviews of the switch's fix, 2026-12-16) -----------------------------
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
PANELS = {
    "centred": atlas.ANCHOR_CENTER,
    "right": (atlas.RIGHT, atlas.CENTER),
    "top": (atlas.CENTER, atlas.TOP),
    "top-right": (atlas.RIGHT, atlas.TOP),
    "bottom": (atlas.CENTER, atlas.BOTTOM),
    "bottom-right": (atlas.RIGHT, atlas.BOTTOM),
}
# The rows part on clients taller than 16:9 only, each from the next by (h - 0.5625 w) / 2
# client px; the columns part at every shape but the 1920:1009 one, on clients wider than 16:9
# by 0.5 (1009 w / h - 1920) logical px.
SHAPES = [
    (1920, 1009),
    (1920, 1080),
    (1280, 720),
    (2560, 1440),
    (1366, 697),
    (1920, 1032),
    (2560, 1302),
    (1920, 1050),
    (1600, 1000),  # the rows 56 px apart: only the bottom read finds a bottom panel's dot
    (1920, 1100),  # 9 px apart: a read a row below misses Dragon Blood's and Exotic Coins' dots
    (1440, 829),  # 1440x900, the window maximised: 12 px apart, more than the dot's height
    (1680, 979),  # 1680x1050, maximised: 18 px apart
    (2560, 1529),  # 2560x1600, maximised: 31 px apart, the top and bottom reads both off the dot
    (2880, 1369),  # 2880x1440 (2:1), maximised: a green read at the right falls past the button
    (2432, 1080),  # the columns 176 px apart: a read at the left would fall on a neighbour's dot
]


def _drawn_apart(w: int, h: int) -> list[str]:
    """The panels drawn apart at a w x h client. On clients as wide as 16:9 or wider the rows
    are one place: a panel at the top or the bottom is drawn as the centred one, one at the
    top-right or the bottom-right as the right one; at the 1920:1009 shape all six alike."""
    if h * 16 > w * 9:
        return list(PANELS)
    return ["centred"] if (w, h) == (1920, 1009) else ["centred", "right"]


CASES = [(w, h, p) for w, h in SHAPES for p in _drawn_apart(w, h)]
IDS = [f"{w}x{h}-{p}" for w, h, p in CASES]


def _boxes(vp: Viewport, anchor, complete=()):
    """Where the panel at `anchor` draws each slot's green button and the marker's dot of each
    idle one (the slots named in `complete` show none): (client rect, BGR)."""
    out = []
    for name, body in BODY.items():
        boxes = [(body, GREEN)] + ([] if name in complete else [(DOT[name], YELLOW)])
        for (x1, y1, x2, y2), bgr in boxes:
            sx1, sy1 = vp.to_screen_f(x1, y1, anchor)
            sx2, sy2 = vp.to_screen_f(x2 + 1, y2 + 1, anchor)
            out.append(((round(sx1), round(sy1), round(sx2), round(sy2)), bgr))
    return out


def _panel(w: int, h: int, anchor, complete=()):
    """A w x h client showing the three slots, the whole panel at `anchor` (see _boxes)."""
    vp = Viewport(Rect(0, 0, w, h))
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:, :] = (200, 93, 102)  # the panel's blue
    for (x1, y1, x2, y2), bgr in _boxes(vp, anchor, complete):
        img[y1:y2, x1:x2] = bgr
    return img, vp


@pytest.mark.parametrize("w, h", SHAPES)
def test_the_bench_leaves_out_only_panels_drawn_as_a_kept_one(w, h):
    """Each panel left out of the bench at a shape is drawn there box for box as a kept one."""
    vp = Viewport(Rect(0, 0, w, h))
    kept = [_boxes(vp, PANELS[p]) for p in _drawn_apart(w, h)]
    assert all(_boxes(vp, PANELS[p]) in kept for p in PANELS)


class Screen(FakeGame):
    """_start's reads made on a drawn client as Game makes them: probes by Viewport and
    pixel_search_in, the button by its corners' own anchors."""

    def __init__(self, img, vp):
        super().__init__([img], collect=False)
        self.img, self.vp = img, vp

    def region_image(self, rect):
        x1, y1 = self.vp.to_screen(rect[0], rect[1])
        x2, y2 = self.vp.to_screen(rect[2], rect[3])
        return self.img[y1:y2, x1:x2].copy()

    def found(self, probe):
        rect = self.vp.probe_rect_screen(probe)
        var = probe.variation + self.vp.variation_boost()
        client = Rect(0, 0, self.vp.client.w, self.vp.client.h)
        return pixel_search_in(self.img, client, rect, probe.color, var) is not None


@pytest.mark.parametrize("w, h, panel", CASES, ids=IDS)
def test_an_idle_slot_is_started_with_collect_off_wherever_the_panel_is_anchored(w, h, panel):
    """The thirds rule anchors the slots' entries apart; read at its own anchor, the marker of
    an idle slot missed off the 1920:1009 shape while its wide green button still read, and the
    switch off left the slot unstarted (Strange Dust and Exotic Coins at 16:9 with the panel
    centred, every slot at 1440x829 with the panel at the top). It is read wherever the panel's
    anchor may put it, and so is the green button, which reads in every case: the marker
    decides."""
    img, vp = _panel(w, h, PANELS[panel])
    for slot in atlas.ALCHEMY_SLOTS:
        g = Screen(img, vp)
        assert alchemist._green(g, slot), slot.name
        alchemist._start(g, slot, collect=False)
        assert g.clicks == [slot.start], (slot.name, g.lines[-1])


@pytest.mark.parametrize("w, h, panel", CASES, ids=IDS)
def test_a_complete_slot_is_left_with_collect_off_next_to_idle_ones(w, h, panel):
    """A complete slot, its green button read and no marker read at any of the six places
    (its neighbours' are 347 px away; at 2432x1080 a read at the left anchor would fall on one),
    is left as is; the idle slots beside it are started."""
    for done in atlas.ALCHEMY_SLOTS:
        img, vp = _panel(w, h, PANELS[panel], complete={done.name})
        for slot in atlas.ALCHEMY_SLOTS:
            g = Screen(img, vp)
            alchemist._start(g, slot, collect=False)
            if slot is done:
                assert g.clicks == [] and "complete, left as is" in g.lines[-1], slot.name
            else:
                assert g.clicks == [slot.start], (done.name, slot.name, g.lines[-1])


@pytest.mark.parametrize("w, h", [(2880, 1369), (1920, 920)])
def test_a_complete_slot_is_left_where_its_own_green_read_falls_past_the_button(w, h):
    """The panel centred across, on clients a little wider than 2:1: Strange Dust's and Exotic
    Coins' green button read at its own anchor (the right) falls past the button while the
    start point, nearer the button's middle, stays on it, and the start click collected the
    experiment with the switch off (third review of the switch's fix, 2026-12-16). The button
    is read at the marker's six places. (A panel at the top or the bottom is drawn alike.)"""
    for done in atlas.ALCHEMY_SLOTS[1:]:
        img, vp = _panel(w, h, PANELS["centred"], complete={done.name})
        g = Screen(img, vp)
        sx, sy = vp.to_screen(done.start.x, done.start.y, done.start.anchor)
        assert tuple(img[sy, sx]) == GREEN and not g.found(done.complete), done.name
        alchemist._start(g, done, collect=False)
        assert g.clicks == [] and "complete, left as is" in g.lines[-1], done.name
