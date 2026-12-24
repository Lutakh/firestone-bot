"""Christmas event (owner request 2026-12-24): the bot finds it in the events list, opens the
free gift of the day and nothing else, and goes on with the other events. The real code runs on
real pictures of the game drawn at every window shape (tests/event_screens.py)."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from firestone_bot.features import christmas_event, claim_events, event_pages, main_menu
from firestone_bot.inputguard import UserInterrupted
from firestone_bot.platform.types import Rect
from firestone_bot.settings import Settings
from firestone_bot.vision import atlas, bells, close_x, mailbox
from firestone_bot.vision.viewport import Viewport
from tests.event_screens import (
    CORNER,
    FIRST_OPENED,
    FIXTURE,
    GIFTS,
    OFFERS_X_SHIFT,
    OK,
    OPEN,
    PAGE_X,
    SHAPES,
    Card,
    EventScene,
    event_game,
)

MORE_SHAPES = [(1000, 1000), (1250, 1000), (1920, 540), (1024, 768), (854, 480)]
OPENED = "Christmas event: the gift of the day is opened"
NO_GIFT = "Christmas event: no gift to open now, its bell may be for the Milestone avatar"
CLAIMED = "Events: card 2, 1 challenge reward(s) claimed"
BASIC_OFF = "Events: bell on the button, but basic events are off: nothing to claim"
LEFT_ALONE = "Events: only cards left alone have a bell, the list stays closed"
CYCLE = 70  # s
HOUR = 3600


def _image(state, w=1920, h=1009, *, tab="events", **scene):
    """The client's pixels in a state of the scene, at time 0 of its clock."""
    s = EventScene(w, h, **scene)
    s.clock.t = 0.0
    s.state, s.card, s.tab = state, 1, tab
    return s.image()


# -- what is on screen, at every shape ------------------------------------------------------------


@pytest.mark.parametrize(
    "w, h, mode",
    [
        *((w, h, "nearest") for w, h in SHAPES + MORE_SHAPES),
        *((w, h, "smooth") for w, h in ((1920, 1009), (1280, 720), (1000, 1000), (1920, 1200))),
    ],
)
def test_the_cabin_its_gifts_and_its_buttons_are_told_apart(w, h, mode):
    """Six patches of six on the cabin whatever happens on it, one at most on any other screen
    (nor under a pop-up); a gift is "to open" only while its outline glows; Open and OK only
    where they are; the X of the list never taken for a page's."""
    shown = {
        "to open": _image("cabin", w, h, mode=mode, gone=(FIRST_OPENED,)),
        "between two glows": _image("cabin", w, h, phase=1.5, mode=mode),
        "opened": _image("cabin", w, h, gift=False, mode=mode),
        "chosen": _image("chosen", w, h, mode=mode, gone=(FIRST_OPENED,)),
        "rewards": _image("rewards", w, h, gift=False, mode=mode),
        "offers": _image("offers", w, h, gift=False, mode=mode),
        "list": _image("list", w, h, mode=mode),
        "basic": _image("wd", w, h, mode=mode, tab="challenges"),
        "winter": _image("winter", w, h, mode=mode),
        "decorated heroes": _image("dh", w, h, mode=mode),
        "main": _image("main", w, h, mode=mode),
    }
    cabin = ("to open", "between two glows", "opened", "chosen")
    least, screen = (
        christmas_event.SCENE_MIN,
        SimpleNamespace(_viewport=lambda: Viewport(Rect(0, 0, w, h))),
    )
    for name, img in shown.items():
        matches = christmas_event.scene_matches(img)
        assert matches == 6 if name in cabin else matches <= least - 3, (name, matches)
        dimmed = christmas_event.scene_matches(img, christmas_event.DIMMED)
        assert dimmed >= least if name in ("rewards", "offers") else dimmed <= least - 2, name
        shares = christmas_event.gift_shares(img)
        assert len(shares) == len(GIFTS)
        if name in ("to open", "chosen"):  # every gift left, the best one plainly
            gone = shares.pop(FIRST_OPENED)
            assert gone < christmas_event.OUTLINE_MIN - 0.15, (name, gone)
            assert min(shares) > 0.8, name
            assert max(shares) > christmas_event.OUTLINE_MIN + 0.3, name
        else:
            assert max(shares) < christmas_event.OUTLINE_MIN - 0.15, (name, max(shares))
        assert christmas_event.open_shown(img) == (name == "chosen"), name
        ok = christmas_event.reward_ok(img)
        assert (ok is not None) == (name == "rewards"), name
        x = close_x.top_right(img)
        assert (x is None) == (name in ("rewards", "main")), name
        if x is not None:
            assert event_pages._is_list_x(screen, (x.cx, x.cy)) == (name == "list"), name
    # the offers paid with real money are refused twice: their X, and no button like the OK
    assert mailbox.reward_ok(shown["offers"]) is None


def test_the_games_own_pixels_on_a_small_client():
    """The gift of 2026-12-24 as the owner's client drew it at 1000x1000 (black but for the
    page's patches, the gifts, the X, Open and OK): the pictures above are made from captures at
    1920x1009."""
    s = EventScene(1000, 1000)
    with np.load(FIXTURE.with_name("christmas-real-dec24.npz")) as z:
        to_open, chosen, rewards = (z[name] for name in ("to_open", "chosen", "rewards"))
    shares = christmas_event.gift_shares(to_open)
    assert shares.pop(FIRST_OPENED) < 0.1 and min(shares) > 0.9  # that one was opened before
    assert not christmas_event.open_shown(to_open) and christmas_event.open_shown(chosen)
    at = Viewport(Rect(0, 0, 1000, 1000)).to_screen(
        atlas.XMAS_OPEN.x, atlas.XMAS_OPEN.y, atlas.XMAS_OPEN.anchor
    )
    assert s.box(OPEN).contains(*at)
    for img in (to_open, chosen):
        assert christmas_event.scene_matches(img) == 6
        assert christmas_event.scene_matches(img, christmas_event.DIMMED) == 0
        x = close_x.top_right(img)
        assert x is not None and s.box(PAGE_X, CORNER).contains(x.cx, x.cy)
        assert christmas_event.reward_ok(img) is None
    assert christmas_event.scene_matches(rewards) == 0
    assert christmas_event.scene_matches(rewards, christmas_event.DIMMED) == 6
    assert close_x.top_right(rewards) is None  # the page's X, dimmed
    ok, there = christmas_event.reward_ok(rewards), s.box(OK)
    assert ok is not None and there.contains(ok.cx, ok.cy)
    assert abs(ok.cx - (there.x1 + there.x2) / 2) <= 2
    assert abs(ok.cy - (there.y1 + there.y2) / 2) <= 2


@pytest.mark.parametrize("w, h", [(1920, 1009), (1280, 720), (1000, 1000)])
def test_a_green_button_under_an_x_is_no_reward(w, h):
    """The offers with a button like the OK, should the game draw them so one year."""
    s = EventScene(w, h)
    img = _image("rewards", w, h, gift=False).copy()
    assert christmas_event.reward_ok(img) is not None
    s._paint(img, "x_corner", shift=OFFERS_X_SHIFT)
    assert mailbox.reward_ok(img) is not None and christmas_event.reward_ok(img) is None


def test_an_ok_with_a_price_is_no_reward():
    img = _image("rewards", gift=False).copy()
    EventScene(1920, 1009)._fill(img, (1130, 622, 1160, 650), (159, 0, 157))
    assert christmas_event.reward_ok(img) is None


def test_the_mails_reward_is_not_a_gifts():
    """The same pop-up over the mailbox: the Mail step's to close."""
    with np.load(FIXTURE.with_name("mailbox-dec09.npz")) as z:
        img = z["popup"]
    assert mailbox.reward_ok(img) is not None and christmas_event.reward_ok(img) is None


@pytest.mark.parametrize("low", [0, 45, 90])
@pytest.mark.parametrize("w, h", [(1920, 1009), (1280, 720), (1000, 1000), (2560, 1080)])
def test_the_ok_is_read_where_it_is(w, h, low):
    """A reward of more items may be a taller pop-up (the mails' has its OK lower): 45 px lower
    than the captured one, the fixed point was beside it."""
    s = EventScene(w, h)
    ok = christmas_event.reward_ok(_image("rewards", w, h, gift=False, reward_low=low))
    at = s.box((OK[0], OK[1] + low, OK[2], OK[3] + low))
    assert ok is not None and at.contains(ok.cx, ok.cy)
    assert abs(ok.cx - (at.x1 + at.x2) / 2) <= 4 and abs(ok.cy - (at.y1 + at.y2) / 2) <= 4


@pytest.mark.parametrize("w, h", SHAPES + MORE_SHAPES)
def test_the_cabin_is_left_by_its_own_x_in_the_corner(w, h):
    """The X read by its look; EVENTS_PAGE_CLOSE, where the other pages have theirs, misses it
    at every shape (the page stayed open until 2026-12-24)."""
    s = EventScene(w, h)
    corner = s.box(PAGE_X, CORNER)
    x = close_x.top_right(_image("cabin", w, h))
    assert x is not None and corner.contains(x.cx, x.cy)
    old = Viewport(Rect(0, 0, w, h)).to_screen(
        atlas.EVENTS_PAGE_CLOSE.x, atlas.EVENTS_PAGE_CLOSE.y, atlas.EVENTS_PAGE_CLOSE.anchor
    )
    assert not corner.contains(*old)


def test_gifts_off_the_client_are_no_gift():
    """A client too small to draw anything on (a window being resized)."""
    speck = np.zeros((1, 1, 3), np.uint8)
    assert christmas_event.gift_shares(speck) == [0.0] * len(GIFTS)
    assert christmas_event.scene_matches(speck) == 0
    assert not christmas_event.open_shown(speck) and christmas_event.reward_ok(speck) is None


# -- a whole visit --------------------------------------------------------------------------------


def _visit(g, after=0.0):
    """One events step, `after` s later."""
    g.scene.clock.sleep(after)
    claim_events.claim_events(g)
    assert g.scene.state == "main"
    return g


def _states(s):
    """What was on screen at each tap."""
    return [state for state, _x, _y in s.taps]


@pytest.mark.parametrize(
    "w, h", [(1920, 1009), (1280, 720), (1000, 1000), (2560, 1080), (1366, 768), (3024, 1964)]
)
def test_the_gift_is_opened_and_the_next_event_claimed(monkeypatch, tmp_path, w, h):
    s = EventScene(w, h)
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert len(s.opened) == 1 and s.claimed == 1
    assert s.faults == [] and s.recovered == 0  # the list was closed by its X
    assert "Events: card 1 is the Christmas event, looking for the gift of the day" in g.lines
    assert OPENED in g.lines and CLAIMED in g.lines
    assert g.captures == []
    # a tap on the card, the gift, Open, OK, the X, then the other card's
    assert _states(s)[:5] == ["list", "cabin", "chosen", "rewards", "cabin"]
    # the bells are out: nothing is opened at the next cycles
    taps = len(s.taps)
    _visit(g, CYCLE)
    assert len(s.taps) == taps
    assert g.lines[-1] == "Events: no bell on the button, nothing to claim"
    # another challenge is finished: claimed at once
    s.cards[1].claimable = s.cards[1].bell = True
    _visit(g, CYCLE)
    assert s.claimed == 2


def test_safe_timing_opens_the_gift_too(monkeypatch, tmp_path):
    s = EventScene()
    g = _visit(event_game(monkeypatch, s, tmp_path, timing="safe"))
    assert len(s.opened) == 1 and s.claimed == 1 and s.faults == []
    assert OPENED in g.lines


@pytest.mark.parametrize("w, h", [(1920, 1009), (1280, 720), (1000, 1000)])
def test_the_gifts_opened_on_the_days_before_are_passed_over(monkeypatch, tmp_path, w, h):
    """Their places are empty: from the event's second day on, the first gift is not there."""
    s = EventScene(w, h, gone=(FIRST_OPENED,))
    _visit(event_game(monkeypatch, s, tmp_path))
    assert len(s.opened) == 1 and s.opened != [FIRST_OPENED] and s.faults == []


@pytest.mark.parametrize("phase", [0.5, 1.0, 1.5, 2.0, 2.5])
def test_the_outline_is_looked_for_over_a_whole_pulse(monkeypatch, tmp_path, phase):
    """The scene's outlines fade out completely once every 3 s, more than the game's: one read
    says "no gift"."""
    s = EventScene(phase=phase)
    _visit(event_game(monkeypatch, s, tmp_path))
    assert len(s.opened) == 1 and s.faults == []


@pytest.mark.parametrize("basic", ["1", "0"])
@pytest.mark.parametrize("lost", range(6))
def test_a_tap_the_game_does_not_take_is_made_again(monkeypatch, tmp_path, lost, basic):
    """In order: the card, the gift, Open, OK, the page's X, the next card. A card that did not
    open is visited at the next cycle, with the basic events off too: that lost tap put the
    gift off by 3 h."""
    s = EventScene(lose=frozenset({lost}))
    g = _visit(event_game(monkeypatch, s, tmp_path, Events=basic))
    assert len(s.opened) == (lost != 0) and s.recovered == 0
    assert ("Events: card 1 did not open" in g.lines) == (lost == 0)
    assert ("Events: card 2 did not open" in g.lines) == (lost == 5)
    assert not any("Challenges tab" in line for line in g.lines)  # nothing said of a page
    assert ("events-other-card-2.png" in g.captures) == (basic == "0" and lost != 5)
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and s.claimed == int(basic) and s.faults == []


@pytest.mark.parametrize("timing", ["fast", "safe"])
@pytest.mark.parametrize("slow", [1.0, 2.5, 4.0])
def test_a_slow_game_is_waited_for(monkeypatch, tmp_path, slow, timing):
    """The main screen shows until a page is ready: it was read as an event with nothing to
    claim after 3 s, at every cycle on a game that slow."""
    s = EventScene(slow=slow)
    g = _visit(event_game(monkeypatch, s, tmp_path, timing=timing))
    assert len(s.opened) == 1 and s.claimed == 1 and s.faults == []
    assert OPENED in g.lines and g.captures == []
    assert "main" not in _states(s)  # nothing is tapped meanwhile


@pytest.mark.parametrize("basic, kind", [("1", "cabin"), ("0", "cabin"), ("1", "wd")])
def test_a_page_slower_still_is_opened_again_at_the_next_cycle(monkeypatch, tmp_path, basic, kind):
    """Nothing is concluded from a page that was not seen: its card is not left alone."""
    s = EventScene(first_page=9.0, cards=[Card(kind)])
    g = _visit(event_game(monkeypatch, s, tmp_path, Events=basic))
    assert s.opened == [] and s.claimed == 0
    _visit(g, CYCLE)
    assert len(s.opened) == (kind == "cabin") and s.claimed == (kind == "wd") and s.faults == []


@pytest.mark.parametrize("basic", ["1", "0"])
def test_a_page_too_slow_to_be_left_is_tried_again_in_half_an_hour(monkeypatch, tmp_path, basic):
    """Its card is left alone, and with the basic events off the next look, which passes over
    it, was taken for one that found no Christmas event: the gift waited 3 h."""
    s = EventScene(first_page=20.0, cards=[Card("cabin")])
    g = _visit(event_game(monkeypatch, s, tmp_path, Events=basic))
    assert "Events: the page of card 1 did not close, back to the main screen" in g.lines
    _visit(g, CYCLE)
    assert s.opened == []
    _visit(g, 31 * 60)
    assert len(s.opened) == 1 and s.faults == []


def test_nothing_to_open_leaves_the_page_alone(monkeypatch, tmp_path):
    """The gift opened by hand, the card's bell lit by the Milestone avatar: nothing on the page
    is tapped but its X (Show me, right there, opens offers paid with real money), and the card
    is left alone for half an hour; one capture a game day."""
    s = EventScene(gift=False, milestone=True)
    g = _visit(event_game(monkeypatch, s, tmp_path))
    x = s.box(PAGE_X, CORNER)
    on_page = [(x_, y) for state, x_, y in s.taps if state == "cabin"]
    assert len(on_page) == 1 and x.contains(*on_page[0])
    assert s.faults == [] and s.opened == [] and s.claimed == 1
    assert NO_GIFT in g.lines and g.captures == ["christmas-no-gift.png"]
    # its bell keeps the main screen's lit: the list stays closed for ten minutes, the card for
    # half an hour
    assert "Events: nothing to do for now on the cards with a bell left (1)" in g.lines
    taps = len(s.taps)
    _visit(g, CYCLE)
    assert len(s.taps) == taps and g.lines[-1] == LEFT_ALONE
    _visit(g, 11 * 60)
    assert len(s.taps) == taps + 1 and _states(s).count("cabin") == 1  # the list's X
    _visit(g, 20 * 60)
    assert _states(s).count("cabin") == 2 and g.captures == ["christmas-no-gift.png"]
    _visit(g, CYCLE)  # and both start again
    assert _states(s).count("cabin") == 2 and g.lines[-1] == LEFT_ALONE
    # the next game day has its gift: the card is opened at once
    g.settings.set("LastTokenReset", "20261225100012")
    s.gift = True
    _visit(g)
    assert len(s.opened) == 1 and s.faults == []


def test_a_reward_on_another_card_waits_ten_minutes_at_most(monkeypatch, tmp_path):
    """The price of the list left closed on the bell of a card left alone."""
    s = EventScene(gift=False, milestone=True, cards=[Card("cabin"), Card("wd", bell=False)])
    g = _visit(event_game(monkeypatch, s, tmp_path))
    s.cards[1].bell = True
    _visit(g, CYCLE)
    assert s.claimed == 0 and g.lines[-1] == LEFT_ALONE
    _visit(g, 10 * 60)
    assert s.claimed == 1 and _states(s).count("cabin") == 1


def test_a_bell_that_went_out_ends_the_rest_of_its_card(monkeypatch, tmp_path):
    """A basic event's does once its page was seen (11 visits of 11 in the owner's log): the
    next one is a finished challenge, it waited half an hour."""
    s = EventScene(cards=[Card("wd", claimable=False, tab=False, fades=True)])
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert _states(s) == ["list", "wd", "list"] and s.claimed == 0
    s.cards[0] = Card("wd")
    _visit(g, CYCLE)
    assert s.claimed == 1 and s.faults == []


def test_a_list_that_does_not_show_ends_no_rest(monkeypatch, tmp_path):
    """No bell reads on the main screen where the cards have theirs."""
    s = EventScene(cards=[Card("dh")])
    g = _visit(event_game(monkeypatch, s, tmp_path))
    s.list_lost = 1
    _visit(g, 11 * 60)
    _visit(g, CYCLE)
    assert _states(s).count("dh") == 1


def test_no_bell_on_the_button_ends_the_rests(monkeypatch, tmp_path):
    """The player looked at the event: the next bell is a new one, on the same card too."""
    s = EventScene(cards=[Card("dh")])
    g = _visit(event_game(monkeypatch, s, tmp_path))
    s.cards[0].bell = False
    _visit(g, CYCLE)
    assert g.lines[-1] == "Events: no bell on the button, nothing to claim"
    s.cards[0].bell = True
    _visit(g, CYCLE)
    assert _states(s).count("dh") == 2


@pytest.mark.parametrize("hours, claimed", [(23.5, 1), (24.5, 1), (22.5, 0), (0.0, 0), (400.0, 0)])
def test_the_list_opens_at_every_cycle_before_the_reset(monkeypatch, tmp_path, hours, claimed):
    """A reward finished in an event's last minutes is lost with it. The cards left alone stay
    so; a reset not known (0) or long past says nothing."""
    s = EventScene(cards=[Card("dh"), Card("wd", bell=False)])
    g = _visit(event_game(monkeypatch, s, tmp_path, since_reset=hours))
    s.cards[1].bell = True
    _visit(g, CYCLE)
    assert s.claimed == claimed and _states(s).count("dh") == 1


def test_switch_off_the_event_is_left_to_the_player(monkeypatch, tmp_path):
    """Recognised and left by its own X: the next events are still claimed. Turned on, the
    switch acts at the next cycle, not half an hour later."""
    s = EventScene()
    g = _visit(event_game(monkeypatch, s, tmp_path, EventChristmas="0"))
    assert s.opened == [] and s.gift and s.faults == []
    assert "Events: card 1 is the Christmas event (switch off)" in g.lines
    assert s.claimed == 1 and g.captures == []
    assert _states(s).count("cabin") == 1
    taps = len(s.taps)
    _visit(g, CYCLE)
    assert len(s.taps) == taps and g.lines[-1] == LEFT_ALONE
    g.settings.set("EventChristmas", "1")
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and OPENED in g.lines


def test_basic_events_off_the_gift_alone_is_opened(monkeypatch, tmp_path):
    """The other events' bells stay lit: they open the list once per game day and every 3 h.
    Between two looks nothing is tapped nor written: the switch is on by default, and the event
    lasts two weeks a year."""
    s = EventScene()
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert g.lines[0] == (
        "Events: bell found, opening the events list to look for the Christmas event"
    )
    assert len(s.opened) == 1 and s.claimed == 0 and s.faults == []
    assert "Events: card 2 is another event, left (basic events are off)" in g.lines
    assert g.captures == ["events-other-card-2.png"]  # should next year's cabin look different
    taps, lines = len(s.taps), len(g.lines)
    for after in (CYCLE, 1 * HOUR, 1.9 * HOUR):
        _visit(g, after)
    assert len(s.taps) == taps and len(g.lines) == lines
    _visit(g, 0.1 * HOUR)
    assert len(s.taps) > taps and s.claimed == 0 and len(g.captures) == 1
    taps = len(s.taps)
    g.settings.set("LastTokenReset", "20261225100012")
    s.gift = s.cards[0].bell = True
    _visit(g)
    assert len(s.taps) > taps and len(s.opened) == 2 and s.faults == []


def test_basic_events_off_the_gift_opened_is_enough_for_3_h(monkeypatch, tmp_path):
    """Whatever happened on the cards after it."""
    s = EventScene(cards=[Card("cabin"), Card("winter")], no_way_out=("winter",))
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert len(s.opened) == 1 and s.recovered == 1
    taps = len(s.taps)
    _visit(g, CYCLE)
    assert len(s.taps) == taps


def test_basic_events_off_the_other_cards_are_left_alone(monkeypatch, tmp_path):
    """The Decorated Heroes switch alone: a bell opens the list, the basic events' cards were
    opened at every cycle."""
    s = EventScene(cards=[Card("dh", bell=False), Card("wd")])
    switches = {"Events": "0", "EventChristmas": "0", "EventDecoratedHeroes": "1"}
    g = _visit(event_game(monkeypatch, s, tmp_path, **switches))
    assert "Events: card 2 is another event, left (basic events are off)" in g.lines
    _visit(g, CYCLE)
    assert _states(s).count("wd") == 1
    _visit(g, 31 * 60)
    assert _states(s).count("wd") == 2 and s.claimed == 0 and s.faults == []
    assert g.settings.flag("EventDecoratedHeroes")


def test_basic_events_off_no_gift_is_looked_for_again_after_3_h(monkeypatch, tmp_path):
    """Opened by hand, the card's bell lit by the Milestone avatar."""
    s = EventScene(gift=False, milestone=True, cards=[Card("cabin")])
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert NO_GIFT in g.lines
    taps = len(s.taps)
    _visit(g, 2.9 * HOUR)
    assert len(s.taps) == taps
    _visit(g, 0.1 * HOUR)
    assert _states(s).count("cabin") == 2 and s.faults == []


def test_the_basic_events_turned_on_act_at_the_next_cycle(monkeypatch, tmp_path):
    """Their cards were left alone while the switch was off."""
    s = EventScene()
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert s.claimed == 0
    g.settings.set("Events", "1")
    _visit(g, CYCLE)
    assert s.claimed == 1


def test_a_list_that_did_not_show_is_opened_again_at_the_next_cycle(monkeypatch, tmp_path):
    """Taken for a look, it would put the gift off by 3 h."""
    s = EventScene(list_lost=1)
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert s.opened == []
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and s.faults == []


def test_a_look_that_may_have_missed_the_event_is_made_again_three_times(monkeypatch, tmp_path):
    """A game that takes no tap at all: the list is not opened at every cycle for it."""
    s = EventScene(lose=frozenset(range(10_000)))
    g = event_game(monkeypatch, s, tmp_path, Events="0")
    for _ in range(10):
        _visit(g, CYCLE)
    assert sum("opening the events list" in line for line in g.lines) == 3
    s.lose = frozenset()
    _visit(g, 3 * HOUR)
    assert len(s.opened) == 1


@pytest.mark.parametrize(
    "scene, looks", [({"light": 0.9}, 6), ({"no_way_out": ("winter",)}, 4), ({"slow": 8.0}, 6)]
)
def test_a_look_that_never_sees_every_page_is_made_every_3_h(monkeypatch, tmp_path, scene, looks):
    """The list's X does not read on a dimmed client, a page takes no tap, every page is too
    slow: the look after half an hour is made once a game day (at each one the list was opened
    90 to 250 times a day, all year, with the switches as they come: review 2026-12-24)."""
    s = EventScene(cards=[Card("winter"), Card("wd")], **scene)
    g = event_game(monkeypatch, s, tmp_path, Events="0")
    for _ in range(4):
        for after in (31 * 60, CYCLE, CYCLE, CYCLE):
            _visit(g, after)
    assert sum("opening the events list" in line for line in g.lines) == looks


def test_three_pages_slow_at_their_first_opening_put_the_gift_off_by_half_an_hour(
    monkeypatch, tmp_path
):
    """One of them stays open at each of the three looks in a row (the list of 2026-12-24)."""
    s = EventScene(cards=[Card("cabin"), Card("wd"), Card("winter")])
    g = event_game(monkeypatch, s, tmp_path, Events="0")
    for _ in range(3):
        s.first_page = 20.0
        _visit(g, CYCLE)
    assert s.opened == [] and _states(s).count("list") == 3
    _visit(g, 31 * 60)
    assert len(s.opened) == 1 and s.faults == []


@pytest.mark.parametrize("auto", ["0", "1"])
def test_turned_on_the_switch_acts_at_the_next_cycle(monkeypatch, tmp_path, auto):
    """The list left closed before, or opened (auto: a look for Decorated Heroes)."""
    s = EventScene()
    g = event_game(
        monkeypatch, s, tmp_path, Events="0", EventChristmas="0", EventDecoratedHeroesAuto=auto
    )
    _visit(g)
    assert s.opened == [] and s.claimed == 0 and s.faults == []
    if auto == "0":
        assert s.taps == [] and g.lines == [BASIC_OFF]
    g.settings.set("EventChristmas", "1")
    _visit(g, CYCLE)
    assert len(s.opened) == 1


def test_no_bell_with_the_christmas_switch_alone_writes_nothing(monkeypatch, tmp_path):
    """Every cycle of the year for a player who left the switches as they come."""
    s = EventScene(cards=[Card("wd", bell=False)])
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert s.taps == [] and g.lines == []


def test_no_christmas_event_nothing_changes(monkeypatch, tmp_path):
    """The rest of the year: found by its picture only, nothing to turn off."""
    s = EventScene(cards=[Card("wd"), Card("winter")])
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert s.claimed == 1 and s.opened == [] and s.faults == []
    assert not any("Christmas" in line for line in g.lines)


def test_the_rest_of_the_year_the_list_is_looked_at_every_3_h(monkeypatch, tmp_path):
    """The switches as they come (the basic events off): their bells stay lit."""
    s = EventScene(cards=[Card("wd"), Card("winter")])
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    taps, lines = len(s.taps), len(g.lines)
    for after in (CYCLE, 0.6 * HOUR, 2.2 * HOUR):
        _visit(g, after)
    assert len(s.taps) == taps and len(g.lines) == lines
    _visit(g, 0.2 * HOUR)
    assert _states(s).count("wd") == 2 and s.claimed == 0 and s.faults == []


def test_a_bell_of_the_challenges_tab_missed_once_is_read_again(monkeypatch, tmp_path):
    """The card is left alone for half an hour on that read."""
    s = EventScene(cards=[Card("wd")])
    g = event_game(monkeypatch, s, tmp_path)
    real, missed = bells.bell_in, []

    def bell_in(game, bell):
        if bell is atlas.EVENTS_CHALLENGES_TAB_BELL and not missed:
            missed.append(bell)
            return False
        return real(game, bell)

    monkeypatch.setattr(bells, "bell_in", bell_in)
    _visit(g)
    assert missed and s.claimed == 1


def test_a_card_with_nothing_on_its_challenges_tab_is_left_alone(monkeypatch, tmp_path):
    """Opened at every cycle for a week in September 2026 (its bell is for something else)."""
    s = EventScene(cards=[Card("wd", tab=False)])
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert "Events: card 1, no bell on its Challenges tab, nothing to claim" in g.lines
    assert g.captures == ["events-other-card-1.png"] and _states(s) == ["list", "wd", "list"]
    _visit(g, CYCLE)
    assert len(s.taps) == 3 and g.lines[-1] == LEFT_ALONE
    s.cards[0].tab = True  # a challenge finished meanwhile
    _visit(g, 31 * 60)
    assert s.claimed == 1 and s.faults == []


# -- when the page does not answer ------------------------------------------------------------------


@pytest.mark.parametrize("lose, since, line", [((), 0, "price"), ((2,), 3, "did not show")])
def test_a_price_on_open_is_never_pressed(monkeypatch, tmp_path, lose, since, line):
    """From the start, or drawn after a first tap on Open that the game did not take."""
    s = EventScene(gem_on_open=since, lose=frozenset(lose))
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert s.opened == [] and s.faults == []
    assert any("Christmas event" in text and line in text for text in g.lines)
    assert g.captures == ["christmas-gem-on-open.png" if since == 0 else "christmas-no-ok.png"]
    assert s.claimed == 1  # the page is left by its X, the next card visited


@pytest.mark.parametrize("basic", ["1", "0"])
@pytest.mark.parametrize(
    "lose, line, name",
    [
        ((1, 2), "a gift was chosen, its Open button did not show", "christmas-no-open.png"),
        ((2, 3), "Open was pressed, the reward's OK did not show", "christmas-no-ok.png"),
    ],
)
def test_a_page_that_does_not_answer_is_tried_again_in_half_an_hour(
    monkeypatch, tmp_path, lose, line, name, basic
):
    s = EventScene(cards=[Card("wd", bell=False), Card("cabin")], lose=frozenset(lose))
    g = _visit(event_game(monkeypatch, s, tmp_path, Events=basic))
    assert s.opened == [] and s.recovered == 0
    assert f"Christmas event: {line}" in g.lines and g.captures == [name]
    taps = len(s.taps)
    _visit(g, CYCLE)
    assert len(s.taps) == taps
    _visit(g, 31 * 60)
    assert len(s.opened) == 1 and s.faults == []


@pytest.mark.parametrize("basic", ["1", "0"])
def test_a_page_that_stays_is_left_alone_and_the_others_visited_next(monkeypatch, tmp_path, basic):
    """A page no X closes hid every card after it for two weeks: it is opened once, then left
    alone for half an hour, nothing tapped blind on it."""
    s = EventScene(cards=[Card("winter"), Card("cabin")], no_way_out=("winter",))
    g = _visit(event_game(monkeypatch, s, tmp_path, Events=basic))
    assert s.recovered == 1 and s.opened == [] and s.faults == []
    assert "Events: the page of card 1 did not close, back to the main screen" in g.lines
    assert "events-page-not-closed-1.png" in g.captures
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and s.recovered == 1 and s.faults == []
    if basic == "0":  # the gift found, the card passed over is none of this switch's business
        taps = len(s.taps)
        _visit(g, 31 * 60)
        assert len(s.taps) == taps


@pytest.mark.parametrize("basic", ["1", "0"])
def test_a_page_without_an_x_gets_one_tap_and_its_card_is_left_alone(monkeypatch, tmp_path, basic):
    """One tap where the other pages have their X, as before 2026-12-24, never a second one
    blind; the next cycle goes on with the cards after it."""
    s = EventScene(cards=[Card("blank"), Card("cabin")])
    g = _visit(event_game(monkeypatch, s, tmp_path, Events=basic))
    assert _states(s) == ["list", "blank"]
    assert s.recovered == 1 and s.opened == []
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and s.recovered == 1 and s.faults == []
    assert "blank" not in _states(s)[2:]


@pytest.mark.parametrize("w, h", [(1920, 1009), (1000, 1000)])
def test_a_dimmed_client_knows_the_list_by_its_x(monkeypatch, tmp_path, w, h):
    """The list's ring is read by one colour: 10 % darker it is not, and the list's own X, read
    by its look, was tapped as the page's ("did not close", one card a cycle)."""
    s = EventScene(w, h, cards=[Card("winter"), Card("cabin"), Card("wd")], light=0.9)
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert not g.found(atlas.EVENTS_CLOSE_X)
    assert len(s.opened) == 1 and s.recovered == 0 and s.faults == []
    assert _states(s).count("list") == 4  # three cards, then its X
    assert not any("did not close" in line for line in g.lines)


def test_a_dimmed_client_visits_a_card_that_did_not_open_at_the_next_cycle(monkeypatch, tmp_path):
    s = EventScene(light=0.9, lose=frozenset({0}))
    g = _visit(event_game(monkeypatch, s, tmp_path, Events="0"))
    assert s.opened == []
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and s.recovered == 0 and s.faults == []


def test_the_list_on_screen_is_not_left_for_a_page(monkeypatch, tmp_path):
    """Its ring tells it, should its X not read by its look."""
    s = EventScene()
    g = event_game(monkeypatch, s, tmp_path)
    s.state = "list"
    monkeypatch.setattr(event_pages, "_x_on_screen", lambda g: None)
    assert event_pages.close_page(g) and s.taps == []


# -- a reward left open ------------------------------------------------------------------------------


@pytest.mark.parametrize("scene", [{"reward_low": 45}, {"reward_low": 90}, {"opening": 7.0}])
def test_another_reward_is_closed_in_the_visit(monkeypatch, tmp_path, scene):
    s = EventScene(**scene)
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert len(s.opened) == 1 and s.claimed == 1 and s.recovered == 0
    assert OPENED in g.lines and s.faults == []
    assert _states(s).count("rewards") == 1  # its OK, not beside it


def test_a_reward_that_stays_open_is_said_and_captured(monkeypatch, tmp_path):
    s = EventScene(reward_stays=True)
    g = _visit(event_game(monkeypatch, s, tmp_path))
    assert len(s.opened) == 1 and s.faults == []
    assert "Christmas event: the gift is opened, its reward did not close" in g.lines
    assert "christmas-reward-open.png" in g.captures
    assert s.recovered == 1
    _visit(g)  # its bell is out: the next cycle goes on with the other events
    assert s.claimed == 1


def test_a_reward_too_late_for_the_visit_is_closed_on_the_way_out(monkeypatch, tmp_path):
    """Nothing but its OK closes it: every cycle after that ran blind over it."""
    s = EventScene(opening=14.0)
    g = _visit(event_game(monkeypatch, s, tmp_path, real_menu=True))
    assert "Christmas event: Open was pressed, the reward's OK did not show" in g.lines
    assert "Christmas event: a gift's reward was left open, pressing its OK" in g.lines
    assert len(s.opened) == 1 and s.faults == []
    _visit(g, CYCLE)
    assert s.claimed == 1


@pytest.mark.parametrize(
    "timing, cap", [("fast", "3"), ("safe", "3"), ("fast", "0"), ("fast", "1")]
)
@pytest.mark.parametrize("at", ["chosen", "opening", "rewards"])
def test_a_visit_cut_short_leaves_nothing_open(monkeypatch, tmp_path, at, timing, cap):
    """The mouse guard's pause that ends in a new cycle, or Stop then Start: the next steps go
    back to the main screen, and the gift is still looked for at the next cycle."""
    s = EventScene()
    g = event_game(
        monkeypatch, s, tmp_path, timing=timing, real_menu=True, SafetyCap=cap, Events="0"
    )

    def cut(game):
        s.tick()
        if s.state == at:
            raise UserInterrupted("restart")

    g.guard_check = cut
    with pytest.raises(UserInterrupted):
        claim_events.claim_events(g)
    g.guard_check = None
    s.clock.sleep(30)
    assert main_menu.main_menu(g) and s.state == "main"
    assert len(s.opened) == (at != "chosen") and s.faults == []
    _visit(g, CYCLE)
    assert len(s.opened) == 1 and s.faults == []


@pytest.mark.parametrize(
    "at, where", [("cabin", (488, 731, 1052, 896)), ("chosen", OPEN), ("rewards", OK)]
)
def test_a_button_is_read_again_after_a_pause_over_it(monkeypatch, tmp_path, at, where):
    """The mouse guard stops the bot between the move and the click; the player opens the gift
    and the paid offers, then lets the bot go on: its click was sent where the button was."""
    s = EventScene(gone=(0, 1, 2, *range(8, 15)))  # the gifts left are under the offers
    g = event_game(monkeypatch, s, tmp_path)
    paused = []

    def player(game):
        s.tick()
        x, y = s.pointer[0] - s.client.x, s.pointer[1] - s.client.y
        if s.state == at and not paused and s.box(where).contains(x, y):
            paused.append(at)
            s.state, s.gift, s.cards[0].bell = "offers", False, False

    g.guard_check = player
    _visit(g)
    assert paused and s.faults == []
    assert s.recovered == 0 and s.claimed == 1  # the offers left by their X, the visit goes on


def test_the_way_out_does_without_a_capture_that_failed(monkeypatch, tmp_path):
    s = EventScene()
    g = event_game(monkeypatch, s, tmp_path)
    s.state = "rewards"
    monkeypatch.setattr(g, "client_image", lambda: 1 / 0)
    assert not christmas_event.close_reward(g) and s.taps == []


def test_only_the_reward_is_answered_on_the_way_out(monkeypatch, tmp_path):
    """The offers opened by the player, the bot started over them: left by their X."""
    s = EventScene(gift=False)
    g = event_game(monkeypatch, s, tmp_path, real_menu=True)
    s.state, s.card = "offers", 0
    assert not christmas_event.close_reward(g) and s.taps == []
    assert main_menu.main_menu(g) and s.state == "main"
    assert _states(s) == ["offers", "cabin", "list"] and s.faults == []


# -- the Decorated Heroes event beside it ---------------------------------------------------------


@pytest.mark.parametrize("switch", ["0", "1"])
@pytest.mark.parametrize(
    "timing, slow", [("fast", 0.0), ("fast", 1.0), ("fast", 2.5), ("safe", 2.5)]
)
def test_the_cards_after_decorated_heroes_are_visited(monkeypatch, tmp_path, switch, timing, slow):
    """After its page's X the main screen shows for a moment: no bell was read on it, and the
    cards after it were not visited."""
    s = EventScene(cards=[Card("dh"), Card("wd")], slow=slow)
    g = event_game(monkeypatch, s, tmp_path, timing=timing, EventDecoratedHeroes=switch)
    _visit(g)
    assert s.claimed == 1 and s.recovered == 0 and s.faults == []
    if switch == "0":  # its bell stays lit: left alone, until the switch is turned on
        taps = len(s.taps)
        _visit(g, CYCLE)
        assert len(s.taps) == taps and g.lines[-1] == LEFT_ALONE
        g.settings.set("EventDecoratedHeroes", "1")
        lines = len(g.lines)
        _visit(g, CYCLE)
        assert _states(s).count("dh") == 2
        assert g.lines[lines] == "Events: bell found, opening the events list"


def test_the_x_of_decorated_heroes_is_tapped_again_when_lost(monkeypatch, tmp_path):
    s = EventScene(cards=[Card("dh"), Card("wd")], lose=frozenset({1}))
    _visit(event_game(monkeypatch, s, tmp_path, EventDecoratedHeroes="1"))
    assert _states(s)[:4] == ["list", "dh", "dh", "list"]
    assert s.claimed == 1 and s.recovered == 0 and s.faults == []


@pytest.mark.parametrize("w, h", [(1920, 1009), (1280, 720)])
def test_the_look_for_decorated_heroes_goes_past_the_cabin(monkeypatch, tmp_path, w, h):
    """The first card did not close: "the list did not come back", no verdict for as long as
    the Christmas event ran (the owner's log, 2026-12-24). At 16:9 its X stands where the
    Decorated Heroes page's does."""
    s = EventScene(w, h, gift=False, cards=[Card(k, bell=False) for k in ("cabin", "wd", "winter")])
    g = _visit(event_game(monkeypatch, s, tmp_path, EventDecoratedHeroesAuto="1"))
    assert "Decorated Heroes: not active in the events list yet, the switch stays off" in g.lines
    assert not g.settings.flag("EventDecoratedHeroes")
    assert s.faults == [] and g.captures == [] and s.recovered == 0
    assert _states(s) == ["list", "cabin", "list", "wd", "list", "winter", "list"]


def test_a_look_for_decorated_heroes_is_none_for_the_gift(monkeypatch, tmp_path):
    """Made without a bell, it says nothing of the gift, whose bell lights a little later."""
    s = EventScene(cards=[Card(k, bell=False) for k in ("wd", "cabin", "winter")])
    g = event_game(monkeypatch, s, tmp_path, Events="0", EventDecoratedHeroesAuto="1")
    _visit(g)
    s.cards[1].bell = True
    _visit(g, 5 * 60)
    assert len(s.opened) == 1 and s.faults == []


def test_decorated_heroes_over_during_the_christmas_event_is_turned_off(monkeypatch, tmp_path):
    s = EventScene(gift=False, cards=[Card(k, bell=False) for k in ("cabin", "wd", "winter")])
    g = _visit(event_game(monkeypatch, s, tmp_path, EventDecoratedHeroes="1"))
    assert not g.settings.flag("EventDecoratedHeroes")
    assert s.faults == [] and g.captures == ["decorated-heroes-gone.png"]


# -- the setting ------------------------------------------------------------------------------------


def test_the_switch_is_on_by_default_and_kept_when_turned_off(tmp_path):
    path = str(tmp_path / "settings.ini")
    assert christmas_event.on(Settings())
    s = Settings(path=path, loaded=True)
    s.set("EventChristmas", "0")
    s.save()
    assert not christmas_event.on(Settings.load(path))
