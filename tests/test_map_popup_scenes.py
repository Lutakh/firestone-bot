"""The map section's popups at every client shape: the real map_start / map_redeem code run
through the real Game on a scene of real 9.1.3a crops that answers clicks like the game
(tests/screens.py). The popups were clicked at fixed points through guessed anchors: below a
client aspect of 1.6 the Start was missed and the bot "goes to the next mission, which it also
doesn't start" (a player, 2026-10-30)."""

from __future__ import annotations

import pytest

from firestone_bot.features import map_align, map_detect, map_redeem, map_start
from firestone_bot.features.map_close import STUCK_LINE
from firestone_bot.game import StepAborted
from firestone_bot.vision import atlas
from tests import screens


def _game(monkeypatch, tmp_path, scene, name, **settings):
    """A SceneGame with its own map memory (`name`: a folder under tmp_path)."""
    folder = tmp_path / name
    folder.mkdir(exist_ok=True)
    settings.setdefault("Timing", "safe")
    return screens.scene_game(monkeypatch, scene, folder, **settings)


POINTS = [(800, 500), (1100, 600)]  # the labels found (map_detect), logical
LABELS_LINE = "Map: missions are found by their duration labels"
POINTS_LINE = "Map: the window is too small for the labels"


def _detect(monkeypatch, scene, points=POINTS):
    """`points` (logical): the missions found with the map in place; no alignment."""
    monkeypatch.setattr(
        map_detect, "find_missions", lambda g: list(points) if scene.map_offset == 0 else []
    )
    monkeypatch.setattr(map_align, "align_map", lambda g: None)


def _fixed_list(monkeypatch):
    """The fallback's fixed list on the bench's reference-size popups: the switch's threshold
    raised over every scale (as a map drawn too small for its labels); no alignment."""
    monkeypatch.setattr(map_start, "DETECT_MIN_SCALE", 2.0)
    monkeypatch.setattr(map_align, "align_map", lambda g: None)


def _way(g):
    """The way the visit took, by the line said (once)."""
    lines = [line for line in g.lines if line.startswith((LABELS_LINE, POINTS_LINE))]
    assert len(lines) == 1, g.lines
    return "labels" if lines[0].startswith(LABELS_LINE) else "points"


PRICED_LINE = "Mission Start: Mission found - Starting"
SHORT_LINE = "Mission Start: Mission found (3 minutes at most) - Starting"


def _start_two(monkeypatch, tmp_path, scene, **settings):
    """Two missions started, then no idle squad left; by their labels, or from the fixed
    list on a map drawn too small for them (the switch's own choice)."""
    scene.queue, scene.idle = ["start", "start"], 4
    g = _game(monkeypatch, tmp_path, scene, "start", **settings)
    assert map_start.map_start(g) is True
    presses = scene.presses("start", "start")
    assert scene.started == 2 and len(presses) == 2, scene.events
    # each Start pressed well inside the button, and nothing else pressed on the popup
    assert scene.presses("start", "start", inset=0.1) == presses == scene.clicks_on("start")
    # said as missions with a price beside their Start
    assert g.lines.count(PRICED_LINE) == 2 and SHORT_LINE not in g.lines
    assert g.diagnostics.count("mission-start-popup.png") == 1
    assert "mission-start-free.png" not in g.diagnostics
    assert scene.faults == []
    labels = round(scene.h / atlas.REF.h, 3) >= map_start.DETECT_MIN_SCALE
    assert _way(g) == ("labels" if labels else "points")
    return g


def _short_started(monkeypatch, tmp_path, scene, look, **settings):
    """A mission of 3 minutes at most (`look`: its Complete instantly is "Free") started: its
    Start pressed well inside it, once, and nothing else of the popup (the orange pressed is a
    fault of the scene), said and captured once."""
    scene.queue, scene.idle = [look], 2
    g = _game(monkeypatch, tmp_path, scene, "short-" + look, **settings)
    assert map_start.map_start(g) is True
    presses = scene.presses("start", look, inset=0.1)
    assert scene.started == 1 and len(presses) == 1, scene.events
    assert presses == scene.clicks_on(look) and scene.faults == []
    assert g.lines.count(SHORT_LINE) == 1
    assert g.diagnostics.count("mission-start-free.png") == 1
    assert "mission-start-unpriced.png" not in g.diagnostics
    return g


def _list(monkeypatch, tmp_path, scene, queue, **settings):
    """The mission check on the list's first mission(s)."""
    scene.list_queue = list(queue)
    g = _game(monkeypatch, tmp_path, scene, "list-" + queue[0], **settings)
    assert map_redeem._checks(g) is True
    assert scene.faults == []
    return g


def _closed_by_x(scene, popup):
    clicks = scene.clicks_on(popup)
    assert scene.closed_x == 1 and len(clicks) == 1, scene.events
    assert scene.presses("x", popup) == clicks


@pytest.mark.parametrize(("w", "h", "placement"), screens.cases())
def test_the_map_popups_at_every_shape(monkeypatch, tmp_path, w, h, placement):
    def scene():
        return screens.Scene(w, h, placement)

    # Start pressed inside it, the mission counted (found by its label, or from the fixed
    # list at 800x600)
    s = scene()
    _detect(monkeypatch, s)
    _start_two(monkeypatch, tmp_path, s)

    # a mission of 3 minutes at most, "Free" beside its Start: started the same way
    s = scene()
    _detect(monkeypatch, s)
    _short_started(monkeypatch, tmp_path, s, "start-free")

    # more than 3 minutes left: the paid Speed up and the Cancel never pressed, closed by X
    s = scene()
    g = _list(monkeypatch, tmp_path, s, ["paid"])
    _closed_by_x(s, "paid")
    assert "Mission Check: Mission has more than 3 minutes remaining" in g.lines
    assert g.diagnostics == ["mission-in-progress.png"]

    # under 3 minutes: the free speed-up pressed, then the Mission Rewards' Okay (its purple
    # mystery box is no price)
    s = scene()
    g = _list(monkeypatch, tmp_path, s, ["free"])
    assert s.speed_ups == 1 and len(s.presses("free", "free", inset=0.1)) == 1
    assert s.claimed == 1 and len(s.presses("okay", "rewards", inset=0.1)) == 1
    assert g.vars[map_redeem.GEM_SEEN] == 0 and not g.beats

    # a mission already complete: its Mission Rewards confirmed
    s = scene()
    g = _list(monkeypatch, tmp_path, s, ["rewards"])
    assert s.claimed == 1 and len(s.presses("okay", "rewards", inset=0.1)) == 1
    assert "Mission Check: Mission is already complete!" in g.lines

    # a popup the bot does not know: closed by its X, nothing of it pressed, captured
    s = scene()
    g = _list(monkeypatch, tmp_path, s, ["start-dark"])
    _closed_by_x(s, "start-dark")
    assert g.diagnostics == ["mission-dialog-unknown.png"]


def test_a_client_inside_a_larger_screen(monkeypatch, tmp_path):
    """A window away from the screen's corner: every box is clicked in screen px."""
    (w, h), origin, screen = screens.OFFSET
    s = screens.Scene(w, h, origin=origin, screen=screen)
    _detect(monkeypatch, s)
    _start_two(monkeypatch, tmp_path, s)
    s = screens.Scene(w, h, origin=origin, screen=screen)
    _detect(monkeypatch, s)
    _short_started(monkeypatch, tmp_path, s, "start-free")
    s = screens.Scene(w, h, origin=origin, screen=screen)
    _list(monkeypatch, tmp_path, s, ["free"])
    assert s.speed_ups == 1 and s.claimed == 1


@pytest.mark.parametrize(
    ("shape", "scale", "way"),
    [
        # the owner's client: the labels (scale 1.0, nothing changed)
        ((1920, 1009), None, "labels"),
        # a game started at 1280x720 (the map fitted, 0.667, its height 0.714): on the side
        # DETECT_MIN_SCALE puts it, so that it can be moved alone
        ((1280, 720), map_align.FITTED_SCALE, None),
        # a game started at 1024x576 (fitted 0.533, its height 0.571): the fixed list, its
        # points placed by the scale the landmark measured
        ((1024, 576), map_align.FITTED_SCALE, "points"),
        # a window made taller than 16:9 (drawn 0.571 at the canvas scale, its height 0.761:
        # the map follows the height): the labels
        ((1024, 768), None, "labels"),
    ],
)
def test_the_way_at_both_sides_of_the_threshold(monkeypatch, tmp_path, shape, scale, way):
    """map_start searches the labels on a map drawn at DETECT_MIN_SCALE or more, and clicks
    the fixed list under it, said once a run: the first click lands on the first label, or
    on the first listed point (Pirate Cove, 384,1009) moved towards the centre by the map's
    scale."""
    s = screens.Scene(*shape)
    s.queue, s.idle = ["start", "start"], 4
    searched = []

    def find(g):
        searched.append(s.map_offset)
        return list(POINTS) if s.map_offset == 0 else []

    monkeypatch.setattr(map_detect, "find_missions", find)
    monkeypatch.setattr(map_align, "align_map", lambda g: None)
    g = _game(monkeypatch, tmp_path, s, "way")
    if scale is not None:
        g.vars[map_align.SCALE_KEY] = scale
    switch = round(shape[1] / atlas.REF.h, 3)
    drawn = map_align.drawn_scale(g)
    assert drawn <= switch
    if way is None:
        way = "labels" if switch >= map_start.DETECT_MIN_SCALE else "points"
    assert (switch >= map_start.DETECT_MIN_SCALE) == (way == "labels"), "the case moved sides"
    assert map_start.map_start(g) is True
    assert s.started == 2 and s.faults == [] and _way(g) == way
    first = next((x, y) for src, x, y, _popup in s.events if src == "map")
    vp = g._viewport()
    if way == "labels":
        assert searched and first == vp.to_screen(*POINTS[0], atlas.ANCHOR_CENTER)
        assert (
            f"{LABELS_LINE} (window height {switch:.3f} of the reference, map drawn at {drawn:.3f})"
        ) in g.lines
    else:
        assert searched == []
        f = scale or 1.0
        cx, cy = atlas.REF.x + atlas.REF.w / 2, atlas.REF.y + atlas.REF.h / 2
        x, y = round(cx + (384 - cx) * f), round(cy + (1009 - cy) * f)
        assert first == vp.to_screen(x, y, atlas.ANCHOR_CENTER)
        assert (
            f"{POINTS_LINE} (height {switch:.3f} of the reference, under "
            f"{map_start.DETECT_MIN_SCALE}); missions are clicked from the fixed list"
        ) in g.lines


def test_the_owners_setup_in_fast_timing(monkeypatch, tmp_path):
    """1920x1009, fast timing: screen-change waits and still-screen waits."""
    s = screens.Scene(1920, 1009)
    _detect(monkeypatch, s)
    _start_two(monkeypatch, tmp_path, s, Timing="fast")
    s = screens.Scene(1920, 1009)
    _list(monkeypatch, tmp_path, s, ["free", "rewards"], Timing="fast")
    assert s.speed_ups == 1 and s.claimed == 2


@pytest.mark.parametrize("look", ["start-gem", "start-free-gem"])
@pytest.mark.parametrize("shape", [(1920, 1009, "centre"), (1280, 1024, "top")])
def test_a_start_button_showing_a_gem_is_never_pressed(monkeypatch, tmp_path, shape, look):
    """Green is no proof of free (gem audit, 2026-10-22), beside a price or beside "Free": the
    popup is closed unstarted."""
    s = screens.Scene(*shape)
    s.queue, s.idle = [look], 4
    _detect(monkeypatch, s, [(800, 500)])
    g = _game(monkeypatch, tmp_path, s, "gem")
    assert map_start.map_start(g) is True
    assert s.started == 0 and s.faults == []
    _closed_by_x(s, look)
    assert "Mission Start: the Start button shows a gem, not clicked" in g.lines
    assert "mission-start-gem.png" in g.diagnostics


def test_a_popup_the_bot_does_not_know_is_closed_and_captured(monkeypatch, tmp_path):
    """A mission click that opens anything but a start popup with its free Start (here the
    Start drawn dark): closed by its X, nothing of it pressed, one capture a run."""
    s = screens.Scene(1680, 1050, "top")
    s.queue, s.idle = ["start-dark", "paid"], 4
    _detect(monkeypatch, s)
    g = _game(monkeypatch, tmp_path, s, "unknown")
    assert map_start.map_start(g) is True
    assert s.started == 0 and s.faults == [] and s.closed_x == 2
    assert s.presses("x", "start-dark") == s.clicks_on("start-dark")
    assert s.presses("x", "paid") == s.clicks_on("paid")
    assert g.diagnostics.count("mission-dialog-unknown.png") == 1


def test_a_start_that_does_not_take_is_not_counted(monkeypatch, tmp_path):
    """The popup still there after Start is closed by its X: no mission started (a popup
    closed from outside was counted as a start, audit 2026-10-30)."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start-deaf"], 4
    _detect(monkeypatch, s, [(800, 500)])
    g = _game(monkeypatch, tmp_path, s, "deaf")
    assert map_start.map_start(g) is True
    assert s.started == 0 and s.faults == [] and s.closed_x == 1
    assert len(s.presses("dead", "start-deaf", inset=0.1)) == 1
    assert "Mission Start: the popup stayed open after Start; closed" in g.lines
    assert not any("mission(s) started" in line for line in g.lines)


def test_the_bench_sees_a_paid_press_on_a_popup_that_takes_no_click():
    """A popup stuck open still records a press on its paid button, its Cancel or a reward
    (nothing else changes): the taps on a popup that stays are checked too."""
    s = screens.Scene(1920, 1009)
    s.popup, s.stuck = "paid", True
    for role in ("paid", "cancel", "tile"):
        b = s.part(role)[0]
        s.press(round((b.x1 + b.x2) / 2), round((b.y1 + b.y2) / 2))
    assert len(s.faults) == 3 and s.popup == "paid"
    x = s.part("x")[0]
    s.press(round((x.x1 + x.x2) / 2), round((x.y1 + x.y2) / 2))
    assert s.popup == "paid" and s.closed_x == 0 and len(s.faults) == 3


@pytest.mark.parametrize("way", ["labels", "points"])
def test_a_start_popup_that_stays_stops_the_map_section(monkeypatch, tmp_path, way):
    """A Start that does not close the popup: it is not counted, its X is tried, and when it
    stays nothing more is clicked on the map (its Complete instantly costs gems): the taps
    on it are its Start, its X and beside it, never its paid button (the bench records a
    paid press on a popup that takes no click). The same from the fixed list."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle, s.stuck = ["start", "start", "start"], 6, True
    _detect(monkeypatch, s, [(800, 500), (1100, 600), (600, 700)])
    if way == "points":
        _fixed_list(monkeypatch)
    g = _game(monkeypatch, tmp_path, s, "stuck-" + way)
    assert map_start.map_start(g) is False
    assert s.started == 0 and s.faults == []
    maps = [e for e in s.events if e[0] == "map"]
    assert len(maps) == 1  # the click that opened it, none after
    start, x, beside = s.clicks_on("start")
    assert s.presses("start", "start") == [start] and s.presses("x", "start") == [x]
    assert not s.panel("start").contains(*beside)
    assert "Mission Start: the popup stays open after Start; map search stopped" in g.lines
    assert "mission-start-stuck.png" in g.diagnostics and _way(g) == way


def test_an_in_progress_popup_that_stays_stops_the_detection_search(monkeypatch, tmp_path):
    """A mission click opens an in-progress popup that takes no click: its X, then beside
    it; nothing more is clicked on the map (its paid Speed up and its Cancel lie over
    missions)."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle, s.stuck = ["paid", "start"], 4, True
    _detect(monkeypatch, s)
    g = _game(monkeypatch, tmp_path, s, "stuck-paid")
    assert map_start.map_start(g) is False
    assert s.faults == [] and len([e for e in s.events if e[0] == "map"]) == 1
    x, beside = s.clicks_on("paid")
    assert s.presses("x", "paid") == [x] and not s.panel("paid").contains(*beside)
    assert g.lines.count(STUCK_LINE) == 1 and "mission-popup-stuck.png" in g.diagnostics


@pytest.mark.parametrize("shape", [(1920, 1009, "centre"), (1600, 1200, "top")])
def test_a_popup_whose_x_takes_no_tap_is_closed_beside_it(monkeypatch, tmp_path, shape):
    """The X found and tapped does nothing: the second tap is beside the panel, never on its
    paid Speed up or its Cancel."""
    s = screens.Scene(*shape)
    g = _list(monkeypatch, tmp_path, s, ["paid-deadx"])
    x, beside = s.clicks_on("paid-deadx")
    assert s.presses("deadx", "paid-deadx") == [x] and not s.panel("paid-deadx").contains(*beside)
    assert s.closed_out == 1 and s.closed_x == 0 and s.speed_ups == 0
    assert "Mission Check: Mission has more than 3 minutes remaining" in g.lines


def test_a_popup_left_open_is_closed_before_any_map_click(monkeypatch, tmp_path):
    """A popup left open (in progress, its paid Speed up and Cancel where map points fall)
    is closed by its X before the map is searched or clicked: a popup's timer was taken for
    a mission label (audit 2026-10-30)."""
    s = screens.Scene(1920, 1009)
    s.popup, s.queue, s.idle = "paid", ["start"], 2
    searched = []
    monkeypatch.setattr(map_align, "align_map", lambda g: None)
    monkeypatch.setattr(
        map_detect, "find_missions", lambda g: searched.append(s.popup) or [(800, 500)]
    )
    g = _game(monkeypatch, tmp_path, s, "left")
    assert map_start.map_start(g) is True
    assert searched[0] is None and s.started == 1 and s.faults == []
    _closed_by_x(s, "paid")
    assert "Map: a mission popup (in progress) is open before a map click, closing it" in g.lines


def test_a_popup_that_cannot_be_closed_stops_the_map_section(monkeypatch, tmp_path):
    """Neither the Okay nor a tap beside the dialog closes it: said once, captured, and the map
    section ends there (no mission started, no campaign)."""
    s = screens.Scene(1920, 1009)
    s.list_queue, s.stuck, s.idle = ["rewards"], True, 4
    s.queue = ["start"]
    g = _game(monkeypatch, tmp_path, s, "stuck-rewards", Campaign="1")
    with pytest.raises(StepAborted):  # the runner goes back to the main screen
        map_redeem.map_redeem(g)
    assert [e[0] for e in s.events] == ["list", "screen", "screen", "screen"]
    assert g.lines.count(STUCK_LINE) == 1
    assert "mission-popup-stuck.png" in g.diagnostics
    assert s.started == 0 and s.faults == []
    assert not any("open before a map click" in line for line in g.lines)  # stopped at once


def test_an_in_progress_popup_that_stays_after_the_list_tap_stops_the_visit(monkeypatch, tmp_path):
    """The list's paid in-progress popup takes no click: its X, then beside it, then the
    visit stops there (StepAborted), before the troops."""
    s = screens.Scene(1920, 1009)
    s.list_queue, s.stuck, s.queue, s.idle = ["paid"], True, ["start"], 4
    g = _game(monkeypatch, tmp_path, s, "stuck-list-paid")
    with pytest.raises(StepAborted, match=map_redeem.STUCK):
        map_redeem.map_redeem(g)
    assert [e[0] for e in s.events] == ["list", "screen", "screen"] and s.faults == []
    assert g.lines.count(STUCK_LINE) == 1
    assert not any(line.startswith("Troop Check") for line in g.lines)


class _StuckAfterFree(screens.Scene):
    """The free speed-up works, what it opens takes no click."""

    def _open(self, popup):
        super()._open(popup)
        self.stuck = popup is not None and popup == self.after_free


def test_the_mission_rewards_that_stay_after_a_speed_up_stop_the_visit(monkeypatch, tmp_path):
    """The free speed-up opens the Mission Rewards, whose Okay and the taps beside it do
    nothing: the visit stops there (StepAborted), nothing else tried on the map."""
    s = _StuckAfterFree(1920, 1009)
    s.list_queue, s.queue, s.idle = ["free"], ["start"], 4
    g = _game(monkeypatch, tmp_path, s, "stuck-after-free")
    with pytest.raises(StepAborted, match=map_redeem.STUCK):
        map_redeem.map_redeem(g)
    assert s.speed_ups == 1 and s.claimed == 0 and s.faults == []
    assert [e[0] for e in s.events] == ["list", "screen", "screen", "screen", "screen"]
    assert g.lines.count(STUCK_LINE) == 1
    assert not any("open before a map click" in line for line in g.lines)


def test_a_gem_after_a_speed_up_is_never_confirmed(monkeypatch, tmp_path):
    """Second line of defence: a gem where the dialog's price would show (its Okay's row)
    means the click was not free. Never confirmed; the second time in a row free speed-ups
    stop for the run, with an important heartbeat; the next visit does not press it."""
    s = screens.Scene(1920, 1009)
    s.after_free = "rewards-priced"
    g = _game(monkeypatch, tmp_path, s, "priced")
    for visit in (1, 2, 3):
        s.list_queue = ["free"]
        assert map_redeem._checks(g) is True
        assert s.faults == [] and s.claimed == 0
        assert s.speed_ups == min(visit, 2)
        assert s.popup is None
    line = "Mission Check: a gem showed after a speed-up click: not confirmed"
    assert g.lines.count(line) == 1
    assert g.vars[map_redeem.PAID_OFF] == 1
    beat = "Map missions: a gem showed after a speed-up click, nothing confirmed (see the log)"
    assert g.beats == [(beat, True)]
    assert g.diagnostics.count("mission-gem-dialog.png") == 2
    assert "Mission Check: the speed-up button costs gems, not clicked" in g.lines
    assert "mission-paid-speed-up.png" in g.diagnostics


def test_the_mystery_box_rewards_are_confirmed_every_time(monkeypatch, tmp_path):
    """World domination (2026-10-29/30): the purple reward read as a gem price; the second
    time in a row free speed-ups were off for the run (the owner's bot, report G8N62Y)."""
    s = screens.Scene(1920, 1009)
    g = _list(monkeypatch, tmp_path, s, ["free"] * map_redeem.CHECKS_CAP)
    assert s.speed_ups == s.claimed == map_redeem.CHECKS_CAP
    assert f"MapRedeem: safety cap of {map_redeem.CHECKS_CAP} iterations reached" in g.lines
    assert not g.vars.get(map_redeem.PAID_OFF) and not g.beats
    assert not any("a gem showed" in line for line in g.lines)


def test_the_in_progress_popup_is_captured_once_a_run(monkeypatch, tmp_path):
    """Game 9.1.3a's in-progress popup at the players' shapes: one capture a run."""
    s = screens.Scene(1920, 1009)
    g = _game(monkeypatch, tmp_path, s, "twice")
    for _ in range(2):
        s.list_queue = ["paid"]
        assert map_redeem._checks(g) is True
    assert s.closed_x == 2 and s.faults == []
    assert g.diagnostics == ["mission-in-progress.png"]
    assert g.lines.count("Mission Check: Mission has more than 3 minutes remaining") == 2


@pytest.mark.parametrize("look", ["rewards-two", "rewards-narrow"])
def test_another_one_button_dialog_is_not_confirmed(monkeypatch, tmp_path, look):
    """Only the Mission Rewards' own Okay is pressed: a second green button beside it is a
    choice, a narrower one another dialog. Closed beside it (no X), never pressed."""
    s = screens.Scene(1600, 1200, "top")
    g = _list(monkeypatch, tmp_path, s, [look])
    assert s.claimed == 0 and s.closed_out == 1
    assert g.diagnostics == ["mission-dialog-unknown.png"]


def test_a_rewards_look_with_an_x_is_closed_by_it(monkeypatch, tmp_path):
    """The Mission Rewards dialog has no X: one that has is another dialog, its Okay never
    pressed."""
    s = screens.Scene(3024, 1964, "centre")
    g = _list(monkeypatch, tmp_path, s, ["rewards-x"])
    assert s.claimed == 0
    _closed_by_x(s, "rewards-x")
    assert g.diagnostics == ["mission-dialog-unknown.png"]


@pytest.mark.parametrize("shape", [(1920, 1009, "centre"), (2560, 1080, "centre")])
def test_a_gem_on_the_free_layout_is_a_price(monkeypatch, tmp_path, shape):
    """Orange is no proof of free (three users' missions completed with gems after a game
    update, 2026-10-22): a gem in the orange button, whatever its layout, keeps it unpressed."""
    s = screens.Scene(*shape)
    g = _list(monkeypatch, tmp_path, s, ["free-gem"])
    assert s.speed_ups == 0
    _closed_by_x(s, "free-gem")
    assert "Mission Check: Mission has more than 3 minutes remaining" in g.lines


def test_the_brown_label_alone_is_a_price(monkeypatch, tmp_path):
    """The paid Speed up with its gem not seen: its label band says paid, closed by its X."""
    s = screens.Scene(1600, 1200, "top")
    g = _list(monkeypatch, tmp_path, s, ["paid-label-only"])
    assert s.speed_ups == 0
    _closed_by_x(s, "paid-label-only")
    assert "Mission Check: Mission has more than 3 minutes remaining" in g.lines


def test_no_price_beside_a_red_cancel_is_never_pressed(monkeypatch, tmp_path):
    """Free is the grey Cancel's layout: a red Cancel beside an orange that shows no price is
    a price the reader misses (a game update changed the paid button once, 2026-10-22)."""
    s = screens.Scene(1920, 1009)
    g = _list(monkeypatch, tmp_path, s, ["paid-plain"])
    assert s.speed_ups == 0
    _closed_by_x(s, "paid-plain")
    line = "Mission Check: the speed-up shows no price beside a red Cancel, not clicked"
    assert line in g.lines and g.diagnostics == ["mission-speed-up-unpriced.png"]


@pytest.mark.parametrize(
    "look",
    ["rewards-three", "rewards-cancel", "rewards-hollow", "rewards-offcentre", "rewards-tall"],
)
def test_a_one_green_dialog_that_is_not_the_mission_rewards(monkeypatch, tmp_path, look):
    """Orange buttons or a Cancel beside the green, a green frame round nothing, a green off
    the panel's centre or taller than the Okay: not the Mission Rewards, closed beside it (no
    X), its green never pressed."""
    s = screens.Scene(1920, 1009)
    g = _list(monkeypatch, tmp_path, s, [look])
    assert s.claimed == 0 and s.closed_out == 1 and len(s.clicks_on(look)) == 1
    assert g.diagnostics == ["mission-dialog-unknown.png"]


@pytest.mark.parametrize("timing", ["safe", "fast"])
@pytest.mark.parametrize("shape", [(1920, 1009, "centre"), (1920, 1017, "centre")])
def test_a_mission_of_3_minutes_at_most_is_started(monkeypatch, tmp_path, shape, timing):
    """The World domination event's mystery missions, cut to 3 minutes at most by the
    account's bonuses, say "Free" where the others show a price: refused at every visit
    (2026-12-23: 353 times on the owner's bot, 204 in report DLUVRH, at these two shapes)."""
    s = screens.Scene(*shape)
    _detect(monkeypatch, s, [(800, 500)])
    look = "start-free" if shape[1] == 1009 else "start-free-2"
    _short_started(monkeypatch, tmp_path, s, look, Timing=timing)


def test_a_short_mission_is_told_from_the_others_and_captured_once(monkeypatch, tmp_path):
    """An ordinary mission, then two of 3 minutes at most: each one's line says which it is,
    and the run's one capture shows the first short one's popup, before its Start."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start", "start-free", "start-free-2"], 6
    _detect(monkeypatch, s, [(700, 400), (800, 500), (900, 600)])
    g = _game(monkeypatch, tmp_path, s, "short-captured")
    assert map_start.map_start(g) is True
    assert s.started == 3 and s.faults == []
    said = [line for line in g.lines if line.startswith("Mission Start: Mission found")]
    assert said == [PRICED_LINE, SHORT_LINE, SHORT_LINE]
    assert [popup for name, popup in g.captured if name == "mission-start-free.png"] == [
        "start-free"
    ]


def test_a_short_mission_is_started_then_finished_for_free(monkeypatch, tmp_path):
    """Two visits of the map, as the bot's cycles (seen live on 2026-12-24): the first starts
    the mission, the second finds it first in the list in the free layout, finishes it with
    the free speed-up and confirms its Mission Rewards. No orange of a start popup, no Cancel
    pressed."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start-free"], 2
    _detect(monkeypatch, s, POINTS[:1])
    g = _game(monkeypatch, tmp_path, s, "short-two-visits")
    map_redeem.map_redeem(g)
    assert (s.started, s.speed_ups, s.claimed) == (1, 0, 0) and s.faults == []
    s.on_main, s.list_queue = False, ["free"]  # the next cycle opens the map again
    map_redeem.map_redeem(g)
    assert (s.started, s.speed_ups, s.claimed) == (1, 1, 1) and s.faults == []
    assert "Mission Check: Mission can be completed early for free" in g.lines
    assert not any(line.startswith("Map missions:") for line, _important in g.beats)
    assert not g.vars.get(map_redeem.PAID_OFF)


def test_a_mission_the_idle_squads_cannot_start_is_left_for_the_next(monkeypatch, tmp_path):
    """A mission of 2 squads with 1 idle has "You do not have enough squads." where the
    buttons stand (report DLUVRH, 2026-12-23 12:26): closed by its X, the next one tried."""
    s = screens.Scene(1920, 1017)
    s.queue, s.idle, s.squads = ["start-nosquads", "start"], 1, 1
    _detect(monkeypatch, s)
    g = _game(monkeypatch, tmp_path, s, "no-squads")
    assert map_start.map_start(g) is True
    assert s.started == 1 and s.faults == []
    _closed_by_x(s, "start-nosquads")
    assert g.diagnostics.count("mission-dialog-unknown.png") == 1


UNPRICED = "mission-start-unpriced.png"
UNKNOWN = "mission-dialog-unknown.png"


@pytest.mark.parametrize(
    ("look", "by_x", "capture"),
    [
        ("start-free-notimes", True, UNPRICED),
        ("start-free-newprice", True, UNPRICED),
        ("start-free-nox", False, UNPRICED),
        ("start-free-wide", True, UNPRICED),
        ("start-free-narrow", True, UNPRICED),
        ("free-green", True, UNPRICED),
        ("start-label-only", True, UNKNOWN),
        ("start-swapped", True, UNKNOWN),
        ("start-no-orange", True, UNKNOWN),
        ("start-stacked", True, UNKNOWN),
        ("start-three", True, UNKNOWN),
        ("start-tall", True, UNKNOWN),
        ("paid-green-cancel", True, UNKNOWN),
    ],
)
def test_a_green_beside_an_orange_the_bot_does_not_know(monkeypatch, tmp_path, look, by_x, capture):
    """An unpriced orange without the start popup's band of times, without its X, beside a
    green wider or narrower than a Start or with something drawn on it that is no known price; a
    running mission's free layout with its Cancel turned green; a price
    label without its gem, an orange with a gem left of the green, a green with no orange, a
    green out of the orange's row, two oranges, a green too tall for a button, a green and a
    Cancel: not a start popup, closed (by its X, else beside it), nothing of it pressed."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = [look], 2
    _detect(monkeypatch, s, [(800, 500)])
    g = _game(monkeypatch, tmp_path, s, "green-" + look)
    assert map_start.map_start(g) is True
    assert s.started == 0 and s.faults == []
    if by_x:
        _closed_by_x(s, look)
    else:
        assert s.closed_out == 1 and len(s.clicks_on(look)) == 1
    assert g.diagnostics.count(capture) == 1
    said = "Mission Start: Complete instantly shows no price; not started" in g.lines
    assert said == (capture == UNPRICED)


@pytest.mark.parametrize("look", ["rewards-priced", "rewards-priced-under"])
def test_a_priced_okay_after_the_list_tap_is_never_pressed(monkeypatch, tmp_path, look):
    """A Mission Rewards look with a gem in its Okay's row (on the Okay, or just under it),
    opened by the tap on the list (not after a speed-up): never confirmed, closed beside it."""
    s = screens.Scene(1920, 1009)
    g = _list(monkeypatch, tmp_path, s, [look])
    assert s.claimed == 0 and s.closed_out == 1 and len(s.clicks_on(look)) == 1
    assert g.diagnostics == ["mission-dialog-unknown.png"]


@pytest.mark.parametrize("look", ["rewards-x", "free-gem"])
def test_a_gem_in_another_dialog_after_a_speed_up_is_a_gem_met(monkeypatch, tmp_path, look):
    """After the free speed-up, a dialog that is not the Mission Rewards (its look with an X,
    or the in-progress popup with a price) and shows a gem: never confirmed, counted as a gem
    met, closed by its X."""
    s = screens.Scene(1920, 1009)
    s.after_free = look
    g = _list(monkeypatch, tmp_path, s, ["free"])
    assert s.speed_ups == 1 and s.claimed == 0
    _closed_by_x(s, look)
    assert g.vars[map_redeem.GEM_SEEN] == 1 and "mission-gem-dialog.png" in g.diagnostics


def test_a_gem_after_a_speed_up_ends_the_checks(monkeypatch, tmp_path):
    """Goto Troops after a gem (as before 2026-10-31): two missions under 3 minutes in the
    list, one press a visit; the second visit's gem turns free speed-ups off."""
    s = screens.Scene(1920, 1009)
    s.after_free, s.list_queue = "rewards-priced", ["free", "free"]
    g = _game(monkeypatch, tmp_path, s, "gem-twice")
    assert map_redeem._checks(g) is True
    assert s.speed_ups == 1 and s.list_queue == ["free"]
    assert g.vars[map_redeem.GEM_SEEN] == 1 and not g.vars.get(map_redeem.PAID_OFF)
    assert map_redeem._checks(g) is True
    assert s.speed_ups == 2 and g.vars[map_redeem.PAID_OFF] == 1 and len(g.beats) == 1
    assert s.claimed == 0 and s.faults == []


def test_a_visit_without_a_running_mission_goes_on_to_the_troops(monkeypatch, tmp_path):
    """MR_NO_MISSIONS never matches the sea of 9.1.3a: the tap on the list's place opens
    nothing, and the visit goes on to start missions (and to the campaign)."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle = ["start"], 2
    _detect(monkeypatch, s, POINTS[:1])
    claimed = []
    monkeypatch.setattr(map_redeem, "claim_campaign", lambda g: claimed.append(1))
    g = _game(monkeypatch, tmp_path, s, "empty", Campaign="1")
    map_redeem.map_redeem(g)
    assert [e[0] for e in s.events][:2] == ["list", "map"]
    assert s.started == 1 and s.faults == [] and claimed == [1]


def test_an_empty_list_the_probe_sees(monkeypatch, tmp_path):
    """A probe that matches an empty list (older versions): no tap on it."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle, s.no_missions_probe = ["start"], 2, True
    _detect(monkeypatch, s, POINTS[:1])
    g = _game(monkeypatch, tmp_path, s, "empty-seen")
    map_redeem.map_redeem(g)
    assert [e[0] for e in s.events][:1] == ["map"] and s.started == 1
    assert "Mission Check: No active missions found" in g.lines


def test_a_popup_that_stays_in_the_troops_step_stops_the_visit(monkeypatch, tmp_path):
    """map_start stopped on a start popup that stays: map_redeem raises StepAborted (the
    runner goes back to the main screen), no paid map reset, no campaign under it."""
    s = screens.Scene(1920, 1009)
    s.queue, s.idle, s.stuck = ["start"], 4, True
    _detect(monkeypatch, s, POINTS[:1])
    claimed = []
    monkeypatch.setattr(map_redeem, "claim_campaign", lambda g: claimed.append(1))
    g = _game(monkeypatch, tmp_path, s, "stuck-troops", Campaign="1", MapReset="1")
    found = g.found
    g.found = lambda p, variation=None: p is atlas.MR_RESET_AVAILABLE or found(p, variation)
    with pytest.raises(StepAborted, match=map_redeem.STUCK):
        map_redeem.map_redeem(g)
    assert claimed == [] and s.faults == [] and s.started == 0
    assert [e[0] for e in s.events if e[0] in ("list", "map")] == ["list", "map"]
    assert "mission-start-stuck.png" in g.diagnostics
