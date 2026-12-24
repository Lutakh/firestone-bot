"""The events list and the pages its cards open: a slow page waited for, a page left by its
own X, a card left alone for a while.

The pages do not close at one place (client px on the owner's 1920x1009 client): the basic
events' X is at (1715,93), the Winter festival's at (1721,79), Decorated Heroes' at (1785,75),
the Frostfire Festival's at (1846,52), in the window's corner. claim_events tapped (1715,93)
for all of them but Decorated Heroes, so the Frostfire page stayed open: first in the list from
December 10 to 25, 2026, it hid every card after it at every cycle (a finished World domination
challenge was never claimed: the owner's log and game, 2026-12-24), and the look for the
Decorated Heroes event stopped on it too. The X is now read by its look (vision/close_x.py):
the only one found on the Frostfire and Winter pages at the 13 window shapes captured on
2026-12-24 (1000x1000 to 1920x540), and on World domination's; the old point is the fallback. A
page is left only when the list shows again: the callers say what to do when it does not.

Between the list and a page, both ways, the game shows the main screen until the next picture
is ready: 0.1 to 0.5 s on the owner's PC (2026-12-24), longer on a slow one. Neither the list
nor an X reads meanwhile, so both are waited for.
"""

from __future__ import annotations

import logging

from firestone_bot.game import Game
from firestone_bot.vision import atlas, bells, close_x

log = logging.getLogger("firestone_bot.event_pages")

POLL_MS = 500
POLLS = 12  # reads of the list, or of a page's X, before going on without it: 5.5 s, about
# the patience of Game.EXPECT_TIMEOUT_MS for the other screens
CLOSE_TRIES = 2  # a pop-up over the page takes the first tap, a slow game loses one
LIST_X_NEAR = 20  # logical px around the list's own X: the nearest other one is 72 away
REST_MS = 30 * 60 * 1000  # a card left alone: rest_card (up to IDLE_MS more, the list closed)
IDLE_MS = 10 * 60 * 1000  # the list left closed on the bells of such cards: note_idle
# What the bot does on a page depends on them: one turned on acts at the next cycle.
SWITCHES = ("Events", "EventDecoratedHeroes", "EventDecoratedHeroesAuto", "EventChristmas")


def list_shown(g: Game, polls: int = POLLS) -> bool:
    """The events list is on screen, nothing over it (its own X ring). Count-based polls:
    safe timing and a slow game behave the same."""
    for i in range(polls):
        if g.found(atlas.EVENTS_CLOSE_X):
            return True
        if i < polls - 1:
            g.sleep(POLL_MS)
    return False


def _x_on_screen(g: Game) -> tuple[int, int] | None:
    """The screen point of the X on screen, a page's or the list's; None when none reads."""
    try:
        return close_x.find_top_right(g)
    except Exception:  # a capture that failed: the fixed point, as before
        log.debug("event page X not read", exc_info=True)
        return None


def _is_list_x(g: Game, spot: tuple[int, int]) -> bool:
    """That X is the list's own: the list shows, its ring in a colour list_shown does not know
    (a dimmed or colour-shifted client). A tap on it would close the list."""
    vp, x = g._viewport(), atlas.EVENTS_LIST_CLOSE
    at = vp.to_screen(x.x, x.y, x.anchor)
    return max(abs(spot[0] - at[0]), abs(spot[1] - at[1])) <= LIST_X_NEAR * vp.rel_scale


def wait_page(g: Game) -> bool:
    """After a tap on a card: wait for its page, its X drawn (a slow game reads a page from the
    disk the first time it opens). False when none showed: the tap was lost, the game is slower
    still, or nothing on the page reads as an X; the callers read what is on screen."""
    for i in range(POLLS):
        if not g.found(atlas.EVENTS_CLOSE_X):
            spot = _x_on_screen(g)
            if spot is not None and not _is_list_x(g, spot):
                return True
        if i < POLLS - 1:
            g.sleep(POLL_MS)
    return False


def close_page(g: Game) -> bool:
    """Leave the event page on screen by its own X. True when the events list shows again
    (also when no page covers it: nothing is tapped then)."""
    for i in range(CLOSE_TRIES):
        if g.found(atlas.EVENTS_CLOSE_X):
            return True
        spot = _x_on_screen(g)
        if spot is None:
            if i > 0:
                return False  # no second blind tap
            g.tap(atlas.EVENTS_PAGE_CLOSE)  # nothing that looks like an X: as before
        elif _is_list_x(g, spot):
            return True
        else:
            g.tap_screen(spot[0], spot[1], 1500)
        if list_shown(g):
            return True
    return False


def capture_once(g: Game, name: str, block: int = 1) -> None:
    """A diagnostic capture, once per game day and name: what the bot met on a card is met
    again at every cycle. `block`: a coarse one (Game.save_diagnostic)."""
    key = f"events_capture:{name}:{g.settings.get('LastTokenReset')}"
    if not g.vars.get(key):
        g.vars[key] = 1
        g.save_diagnostic(name, block)


# -- cards left alone ----------------------------------------------------------------------------


def _key(g: Game, what: str) -> str:
    # per game day (the list's cards change at the reset, a slot then holds another event) and
    # per state of the switches
    state = (str(g.settings.get(key)) for key in ("LastTokenReset", *SWITCHES))
    return ":".join((what, *state))


def rest_card(g: Game, slot: int) -> None:
    """The bot has nothing to do on the page of the list's card `slot` (0..3), or could not
    leave it. When the card's bell stays lit it was opened again at every cycle (a cycle takes
    about a minute): it is left alone for REST_MS, or until its bell goes out (note_idle)."""
    g.vars.setdefault(_key(g, "events_rest"), {})[slot] = g.now()


def resting_cards(g: Game) -> set[int]:
    """The cards of the list not to open now (rest_card)."""
    now, rests = g.now(), g.vars.get(_key(g, "events_rest"), {})
    return {slot for slot, at in rests.items() if now - at < REST_MS / 1000}


def note_idle(g: Game) -> None:
    """The cards of the list are visited. A card whose bell went out (the basic events' and the
    Winter festival's do once their page was seen) is left alone no more: its next bell is a new
    one. When the only bells left are on cards left alone, they keep the main screen's lit too:
    the list was opened and closed at every cycle for nothing. It then stays closed for IDLE_MS;
    a reward finished meanwhile on another card waits that long at most."""
    lit = [i for i, bell in enumerate(atlas.EVENTS_CARD_BELLS) if bells.bell_in(g, bell)]
    if list_shown(g, 1):  # not another screen, where no bell reads
        rests = g.vars.get(_key(g, "events_rest"), {})
        for slot in set(rests).difference(lit):
            del rests[slot]
    if lit and resting_cards(g).issuperset(lit):
        g.vars[_key(g, "events_idle")] = g.now()
        cards = ", ".join(str(i + 1) for i in lit)
        g.status(f"Events: nothing to do for now on the cards with a bell left ({cards})")


def forget(g: Game) -> None:
    """No bell on the main screen's Events button: no card has one, the next one is new."""
    for what in ("events_rest", "events_idle"):
        g.vars.pop(_key(g, what), None)


def idle(g: Game) -> bool:
    """The main screen's Events bell was last seen lit by cards left alone only (note_idle)."""
    at = g.vars.get(_key(g, "events_idle"))
    return at is not None and g.now() - at < IDLE_MS / 1000
