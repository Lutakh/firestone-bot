"""Events: claim the challenge rewards of every active event (rework of ClaimEvents.ahk).

Layout measured 2026-09-04: the Events button is at the bottom left of the main screen with a
bell when something is claimable. The events list shows the active events first (one card per
event, a bell on the card when it has something to claim), then the upcoming ones greyed out.
Inside an event, the "Events" / "Challenges" tabs sit at the top; the Challenges tab carries a
bell and its page lists up to three challenges, each with a green Claim button in the same
column (the AHK probes/points still match this layout). Events without those two tabs are a
different kind: the Decorated Heroes page (decorated_heroes.py) and the Christmas event's
(christmas_event.py) have their own switch, the others are left. Every page is left by its own
X (event_pages.py), so a page of another kind does not hide the cards after it.
"""

from __future__ import annotations

from firestone_bot import daily
from firestone_bot.features import christmas_event, decorated_heroes, event_pages, event_watch
from firestone_bot.features.main_menu import main_menu
from firestone_bot.game import Game
from firestone_bot.vision import atlas, bells

MAX_EVENT_VISITS = 6  # rescans of the list; each visit handles one card with a bell


def _claim_challenges(g: Game) -> int:
    claimed = 0
    for probe, button in atlas.EVENTS_CHALLENGE_CLAIMS:
        if g.found(probe):
            g.tap(button)
            claimed += 1
    return claimed


def _first_card_with_bell(g: Game, skip: set[int] = frozenset()) -> int | None:
    for i, bell in enumerate(atlas.EVENTS_CARD_BELLS):
        if i in skip:
            continue
        # counted, not probed: the card bell is a red sprite whose exact shade drifts with the
        # canvas scale (it missed the RED_DOT probe at 2560x1302 on macOS, 2026-09-09)
        if bells.bell_in(g, bell):
            return i
    return None


def _challenges_bell(g: Game) -> bool:
    """The Challenges tab has a bell: read twice when it does not show, as the card is then
    left alone for a while."""
    if bells.bell_in(g, atlas.EVENTS_CHALLENGES_TAB_BELL):
        return True
    g.sleep(500)
    return bells.bell_in(g, atlas.EVENTS_CHALLENGES_TAB_BELL)


def _claim_basic(g: Game, idx: int, shown: bool) -> int:
    """The page of a basic event is open: claim its finished challenges. `shown`: its X was
    read; otherwise the game may still be loading it, and nothing is concluded from it."""
    if not _challenges_bell(g):
        # the tab is there (owner captures 2026-09-26/27): its bell is not, the card's
        # bell is for something else on the page
        g.status(f"Events: card {idx + 1}, no bell on its Challenges tab, nothing to claim")
        # the same card with a lit bell and nothing on its Challenges tab was opened and
        # captured at every cycle (~1000 a day, 2026-09-18..25)
        event_pages.capture_once(g, f"events-other-card-{idx + 1}.png")
        if shown:
            event_pages.rest_card(g, idx)
        return 0
    g.tap(atlas.EVENTS_CHALLENGES_TAB)
    n = _claim_challenges(g)
    g.status(f"Events: card {idx + 1}, {n} challenge reward(s) claimed")
    if n == 0:
        # A bell with no green Claim is normal (a new event, nothing finished yet),
        # but it is also what a mis-measured claim probe looks like on another
        # client: keep the page so the three rows can be checked.
        event_pages.capture_once(g, "events-no-claim.png")
    return n


def claim_events(g: Game) -> None:
    """Claim the event rewards. `Events` claims the basic events (Challenges tab); the
    Decorated Heroes switch claims that event's page, the Christmas one opens its gift of the
    day. Each card with a bell is opened once per visit: a card of another kind no longer stops
    the scan (the Decorated Heroes card, active since 2026-09-18, was opened and left at every
    cycle and hid the cards after it; the Christmas event's page, active since 2026-12-10, was
    not even left). A card with nothing for the bot on its page (no bell on its Challenges tab,
    an event whose switch is off) is then left alone for a while, and the list stays closed when
    only such cards have a bell (event_pages.rest_card, note_idle), but not in the hour before
    the daily reset, which ends events: a reward finished then would be lost. With the Christmas
    switch alone, a lit bell opens the list once per game day and every 3 h
    (christmas_event.look_due), as other events may keep it lit; the cycles between write
    nothing, as that switch is on by default and the event lasts two weeks a year.

    With the Decorated Heroes switch on, the list is also opened without a bell when the
    event's presence is due a check (event_watch): the bot turns the switch off once the event
    is not active. With the switch off and EventDecoratedHeroesAuto on, it is opened when a
    look for the event's start is due, and the event's page, seen that way or through its bell,
    turns the switch on (owner request 2026-09-29); through the bell, its challenges are
    claimed in the same visit. The runner calls this again right after a shop visit that
    detected the daily reset, where the new game day makes either look due (the event starts
    and ends at the reset)."""
    basic = g.settings.flag("Events")
    event = daily.event_on(g.settings)
    auto = event_watch.auto_on(g.settings)
    g.focus()
    check = event_watch.check_due(g)
    start = event_watch.start_due(g)
    christmas = christmas_event.look_due(g)
    # The bell opens the list only for what claims there. With the auto switch alone, the
    # basic events stay unclaimed and their bell stays lit: the list was opened at every
    # cycle for weeks between two events (review 2026-09-29). The start looks find the event.
    lit = bells.bell_in(g, g.ms.events_bell)
    if not lit:
        event_pages.forget(g)
    idle = lit and (basic or event) and event_pages.idle(g) and not event_watch.last_hour(g)
    if idle:
        seen_bell = "only cards left alone have a bell"
    else:
        seen_bell = "basic events are off" if lit else "no bell on the button"
    if lit and (basic or event) and not idle:
        g.status("Events: bell found, opening the events list")
    elif check:
        g.status(
            f"Events: {seen_bell}, opening the events list to check that the "
            "Decorated Heroes event is still on"
        )
    elif start:
        g.status(
            f"Events: {seen_bell}, opening the events list to see whether the "
            "Decorated Heroes event has started"
        )
    elif idle:
        g.status(f"Events: {seen_bell}, the list stays closed")
        return
    elif lit and christmas:
        g.status("Events: bell found, opening the events list to look for the Christmas event")
    elif lit:
        if auto or not christmas_event.on(g.settings):
            g.status("Events: bell on the button, but basic events are off: nothing to claim")
        return
    else:
        if basic or event or auto:
            g.status("Events: no bell on the button, nothing to claim")
        return
    # open events
    g.open_screen(g.ms.events_icon, atlas.EVENTS_CLOSE_X)
    whole = event_pages.list_shown(g)  # every card with a bell showed its page
    gift = None  # what the Christmas event's page gave
    total = 0
    seen = False  # the Decorated Heroes page, opened through its card's bell
    stuck = False  # a page that could not be left
    opened = event_pages.resting_cards(g)
    skipped = bool(opened)  # one of them may be the Christmas event (note_look)
    for _ in range(MAX_EVENT_VISITS):
        idx = _first_card_with_bell(g, opened)
        if idx is None:
            break
        opened.add(idx)
        g.tap(atlas.EVENTS_CARDS[idx])
        g.wait_still()  # the page scales in
        shown = event_pages.wait_page(g)
        whole = whole and shown
        if not shown and g.found(atlas.EVENTS_CLOSE_X):
            # not tapped again in this visit: on a game that hangs, both taps are taken once
            # it answers, the second one on whatever the page has there
            g.status(f"Events: card {idx + 1} did not open")
            continue
        if decorated_heroes.is_page(g):
            seen = True
            event_watch.note_seen(g)
            if not event and auto:
                event_watch.switch_on(g, idx)
                event = True  # its challenges are claimed right away
            if event and decorated_heroes.open_challenges(g):
                total += decorated_heroes.claim_page(g)
            elif event:
                g.status("Events: the Decorated Heroes challenges did not show")
                g.save_diagnostic("decorated-heroes-page.png")
            else:
                g.status(f"Events: card {idx + 1} is the Decorated Heroes event (switch off)")
                event_pages.rest_card(g, idx)
            g.tap(atlas.DH_PAGE_CLOSE)
            if event_pages.list_shown(g):
                continue
        elif christmas_event.is_page(g):
            gift = christmas_event.visit(g, idx)
        elif basic:
            total += _claim_basic(g, idx, shown)
        elif shown:
            g.status(f"Events: card {idx + 1} is another event, left (basic events are off)")
            # coarse: enough to see that the Christmas event's page was not recognised
            event_pages.capture_once(g, f"events-other-card-{idx + 1}.png", 4)
            event_pages.rest_card(g, idx)
        if not event_pages.close_page(g):
            # nothing more is tapped on a page that stays: main_menu below leaves it, and the
            # card is left alone for a while so the next cycle visits the ones after it
            g.status(f"Events: the page of card {idx + 1} did not close, back to the main screen")
            event_pages.capture_once(g, f"events-page-not-closed-{idx + 1}.png")
            event_pages.rest_card(g, idx)
            stuck = True
            break
    if lit:
        christmas_event.note_look(g, gift, whole and not stuck, skipped)
    if not stuck:
        event_pages.note_idle(g)
    if check and not seen:
        event_watch.check_list(g)
    elif start and not seen and not daily.event_on(g.settings):
        event_watch.look_for_start(g)
    if not stuck:
        g.tap(atlas.EVENTS_LIST_CLOSE)
    g.toast("Main Menu Check", "Checking to ensure we are on main screen after claiming events", 2)
    main_menu(g)
