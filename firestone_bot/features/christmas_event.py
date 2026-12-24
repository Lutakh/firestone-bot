"""Christmas event, "Frostfire Festival" in the game: open the free gift of the day (owner
request 2026-12-24: found by the bot when the event is there, one switch in the launcher).

The event runs once a year (December 10 to 25 in 2026). Its card is in the events list like
any other and opens a page of its own kind: a cabin with 15 gifts on the floor, one of them
free each day. Nothing is turned on or off when it starts or ends: claim_events opens the cards
with a bell, the cabin is recognised by its picture (is_page), and with the switch
EventChristmas on (the default: the gift costs nothing) its gift is opened. The rest of the
year no card opens that page. With the basic events off, any event's bell still opens the list
and the cards with a bell to look for it, at the first one of a game day and then every 3 h
(look_due).

Measured on the owner's client (Epic, 1920x1009), where the bot opened the gift of 2026-12-24,
and read at 12 other window shapes (docs/MEASUREMENTS.md):
- while a gift can be opened, each gift left has a gold outline and Santa says "Choose your
  gift!". The outline pulses, about 3 s from one full glow to the next, thin and dark for about
  half a second in between. The best gift reads 0.87 or more of its outline in gold at every
  moment, 0.34 at most when none can be opened; it is looked for over 4 s all the same, should
  another client show less of the faintest moment;
- a tap on a gift brings it to the middle with a green "Open" under it (0.5 s); Open plays its
  animation (1.5 s), then "Here are your rewards!" with a green "OK"; OK gives the page back,
  the outlines gone, the opened gift's place empty and the card's bell out;
- from then on a green "Show me" in Crystal's bubble opens two offers paid with REAL MONEY
  ($0.99 and $1.99 on 2026-12-24): the bot only ever taps a gift, that Open, that OK and the
  page's X, each one after it was seen (when no X reads, once where the other events' pages
  have theirs: bare wall here);
- a pop-up dims the page to half its light. The reward has no X, only its OK is known to close
  it: one left open (the bot stopped or paused between Open and OK, a reward that came late) is
  closed by main_menu.py on the way to the main screen. The offers and the Milestone's panel
  have an X of their own, so a dimmed page with no X and an OK is the reward (reward_ok);
- "Milestone", on the left, gives an avatar after gifts on 7 different days: its claim could not
  be seen (docs/BACKLOG.md). Its bell would stay lit: the card is then left alone for a while
  (event_pages.rest_card).

The Winter festival is the season's other event: its candies are collected by the game itself
during the battle, and what they are exchanged for is the player's choice. Nothing to do there.
"""

from __future__ import annotations

import logging
from itertools import pairwise

import numpy as np

from firestone_bot.features import event_pages
from firestone_bot.features.decorated_heroes import green_share
from firestone_bot.game import Game
from firestone_bot.platform.types import Rect
from firestone_bot.settings import Settings
from firestone_bot.vision import atlas, close_x, gems, mailbox
from firestone_bot.vision.mission_popup import Box
from firestone_bot.vision.viewport import Viewport

log = logging.getLogger("firestone_bot.christmas_event")

LOOK_MS = 3 * 60 * 60 * 1000  # the list opened for this event alone (basic events off)
LOOK_TRIES = 3  # looks at consecutive cycles that may have missed it, then LOOK_MS
# The page's picture: a patch's mean colour is within 3 levels of the atlas's on the page (13
# shapes), 32 or more away once a pop-up dims it. On other screens one or two of the six are
# near by chance, three on one of them at half light (docs/MEASUREMENTS.md): hence SCENE_MIN.
SCENE_LEVELS = 24
SCENE_MIN = 4  # of the six patches: a character or a pop-up may stand before one
DIMMED = 0.5  # the light left on the page under a pop-up
OUTLINE_STEP = 3  # logical px between two points of a gift's outline
OUTLINE_REACH = 1.5  # logical px around each of them
OUTLINE_MIN = 0.6  # share of the outline drawn in gold: a gift that can be opened
GIFT_READS = 12  # every GIFT_POLL_MS: over a whole pulse of the outline (3 s)
GIFT_POLL_MS = 350
GIFT_TRIES = 2  # taps on a gift before giving up
BUTTON_GREEN_MIN = 0.5  # each side of the word on Open (0.95 seen, 0.13 at most without)
POLL_MS = 500
OPEN_POLLS = 8
OK_POLLS = 16  # the gift's animation first
OPEN_AGAIN = 6  # Open still there this many polls after its tap: the tap was lost
PAGE_POLLS = 8


def on(settings: Settings) -> bool:
    return settings.flag("EventChristmas")


# -- when the list is opened for this event alone -----------------------------------------------


def _look_key(g: Game) -> str:
    # per game day: a new gift each day, the first bell after the reset is looked at
    return f"xmas_look:{g.settings.get('LastTokenReset')}"


def look_due(g: Game) -> bool:
    """The switch is on and a lit Events bell is worth opening the list for this event alone
    (the basic events off, their bells stay lit): the first one of the game day, then one
    every LOOK_MS (note_look)."""
    due, _misses = g.vars.get(_look_key(g), (0.0, 0))
    return on(g.settings) and g.now() >= due


def note_look(g: Game, gift: bool | None, whole: bool, skipped: bool = False) -> None:
    """A lit bell opened the list and its cards with a bell were visited: when to look again.
    `gift`: what visit() gave, None when no card opened this event's page. `whole`: every card
    showed its page and gave the list back. A look that may have missed the event (a tap the
    game did not take, a page that stayed open over the cards after it) is made again at the
    next cycles, LOOK_TRIES in a row: noted before the visit, one lost tap put the gift off by
    3 h (review 2026-12-24). A page that did not answer is tried again once its card has rested.
    So are, once a game day, the cards passed over because an earlier visit left them alone
    (`skipped`): a page that took too long to load was not known for this event's. A visit cut
    short (the bot stopped or paused) notes nothing: the look is still due."""
    if not on(g.settings):
        return
    key = _look_key(g)
    misses = g.vars.get(key, (0.0, 0))[1] + 1
    if gift is None and not whole and misses < LOOK_TRIES:
        g.vars[key] = (g.now(), misses)
        return
    again = gift is False
    if gift is None and skipped:  # once a game day: on some clients no look sees every page
        again = not g.vars.get(key + ":again")
        g.vars[key + ":again"] = 1
    g.vars[key] = (g.now() + (event_pages.REST_MS if again else LOOK_MS) / 1000, 0)


# -- what is on screen ---------------------------------------------------------------------------


def _viewport(img: np.ndarray) -> Viewport:
    h, w = img.shape[:2]
    return Viewport(Rect(0, 0, w, h))


def _crop(img: np.ndarray, rect: tuple[int, int, int, int], anchor) -> np.ndarray:
    """The pixels of a logical rect of a client capture (its part inside the client)."""
    vp = _viewport(img)
    left, top = vp.to_screen(rect[0], rect[1], anchor)
    right, bottom = vp.to_screen(rect[2], rect[3], anchor)
    return img[max(0, top) : max(0, bottom), max(0, left) : max(0, right), :3]


def scene_matches(img: np.ndarray, light: float = 1.0) -> int:
    """How many of the page's fixed patches (atlas.XMAS_SCENE) show on a client capture, the
    page at that share of its light (DIMMED: under a pop-up)."""
    count = 0
    for rect, anchor, colour in atlas.XMAS_SCENE:
        patch = _crop(img, rect, anchor)
        if patch.size:
            mean = patch.reshape(-1, 3).mean(axis=0)[::-1]  # BGR, the atlas RGB
            count += bool(np.abs(mean - np.multiply(colour, light)).max() <= SCENE_LEVELS)
    return count


def is_page(g: Game) -> bool:
    """The event's page is on screen, nothing over it."""
    img, _client = g.client_image()
    return scene_matches(img) >= SCENE_MIN


def gold_mask(img: np.ndarray) -> np.ndarray:
    """The gold of the outline around a gift (its middle 0x94650F): the wooden floor is
    lighter in blue, the gifts' ribbons are brighter."""
    px = img[:, :, :3].astype(np.int16)
    b, gr, r = px[:, :, 0], px[:, :, 1], px[:, :, 2]
    warm = r - gr
    return (r >= 105) & (b <= 45) & (warm >= 20) & (warm <= 85) & (gr - b >= 45)


def _outline() -> np.ndarray:
    """Points along atlas.XMAS_GIFT_OUTLINE, OUTLINE_STEP apart: (dx, dy) from the gift's
    centre."""
    line = atlas.XMAS_GIFT_OUTLINE
    points = []
    for (x1, y1), (x2, y2) in pairwise(line):
        n = max(2, round(float(np.hypot(x2 - x1, y2 - y1)) / OUTLINE_STEP))
        points += [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n)]
    return np.array([*points, line[-1]])


_OUTLINE = _outline()


def gift_shares(img: np.ndarray) -> list[float]:
    """For each gift of atlas.XMAS_GIFTS, the share of its outline drawn in gold on a client
    capture: about 1 while it can be opened, about 0 otherwise."""
    vp = _viewport(img)
    h, w = img.shape[:2]
    reach = max(1, round(OUTLINE_REACH * vp.rel_scale))
    pad = reach + 1
    spots = []
    for gift in atlas.XMAS_GIFTS:
        x0, y0 = vp.to_screen_f(gift.x, gift.y, gift.anchor)
        spots.append(np.rint(_OUTLINE * vp.rel_scale + (x0, y0)).astype(int))
    every = np.concatenate(spots)
    left, top = np.maximum(every.min(axis=0) - pad, 0)
    right, bottom = np.minimum(every.max(axis=0) + pad + 1, (w, h))
    if right <= left or bottom <= top:
        return [0.0] * len(spots)
    gold = gold_mask(img[top:bottom, left:right])
    # summed area table: any gold within `reach` of a point, whatever the size of the client
    area = np.pad(gold.astype(np.int32), ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    shares = []
    for spot in spots:
        x, y = spot[:, 0] - left, spot[:, 1] - top
        x1, x2 = (np.clip(v, 0, right - left) for v in (x - reach, x + reach + 1))
        y1, y2 = (np.clip(v, 0, bottom - top) for v in (y - reach, y + reach + 1))
        shares.append(float((area[y2, x2] - area[y1, x2] - area[y2, x1] + area[y1, x1] > 0).mean()))
    return shares


def find_gift(g: Game) -> int | None:
    """Index of a gift that can be opened now (its outline drawn), None when none is after a
    whole pulse of the outlines."""
    for i in range(GIFT_READS):
        img, _client = g.client_image()
        shares = gift_shares(img)
        best = int(np.argmax(shares))
        if shares[best] >= OUTLINE_MIN:
            return best
        if i < GIFT_READS - 1:
            g.sleep(GIFT_POLL_MS)
    return None


def open_shown(img: np.ndarray) -> bool:
    """The chosen gift's green Open is on a client capture: both sides of its word (another
    green over one of them, the offers' card, is not it)."""
    return all(
        green_share(_crop(img, rect, atlas.ANCHOR_CENTER)) >= BUTTON_GREEN_MIN
        for rect in atlas.XMAS_OPEN_SIDES
    )


def _priced(g: Game) -> bool:
    """A gem on Open, a price: never pressed."""
    (left, top, *_), (*_, right, bottom) = atlas.XMAS_OPEN_SIDES
    return gems.shows_gem(g, (left, top, right, bottom), atlas.ANCHOR_CENTER)


def _under_reward(img: np.ndarray) -> bool:
    """The page is dimmed under a pop-up that has no X in the client's top right part, where the
    offers paid with real money and the Milestone's panel have theirs."""
    return scene_matches(img, DIMMED) >= SCENE_MIN and close_x.top_right(img) is None


def reward_ok(img: np.ndarray) -> Box | None:
    """The OK of a gift's reward on a client capture, client px: read by its look (a reward of
    more items may well draw it lower, as the mails' does), and only under a reward: the other
    pop-ups are never answered by their buttons."""
    return mailbox.reward_ok(img) if _under_reward(img) else None


# Each tap on the page looks at it again right before its click (`hold`): the mouse guard may
# pause the bot over a button, and the player open the paid offers before letting it go on
# (review 2026-12-24). At the page and not at the button, drawn lighter under the pointer.


def _press_ok(g: Game, ok: Box, client: Rect) -> None:
    gone = lambda: not _under_reward(g.client_image()[0])
    g.tap_screen(client.x + ok.cx, client.y + ok.cy, 1000, hold=gone)


def _press_open(g: Game) -> None:
    g.tap(atlas.XMAS_OPEN, 1000, hold=lambda: not is_page(g))


def close_reward(g: Game) -> bool:
    """Press the OK of a gift's reward left open. True when it was there."""
    try:
        img, client = g.client_image()
        ok = reward_ok(img)
    except Exception:  # a capture that failed: main_menu goes on as without this event
        log.debug("gift's reward not read", exc_info=True)
        return False
    if ok is None:
        return False
    g.status("Christmas event: a gift's reward was left open, pressing its OK")
    _press_ok(g, ok, client)
    return True


def _wait_open(g: Game) -> bool:
    for i in range(OPEN_POLLS):
        if open_shown(g.client_image()[0]):
            return True
        if i < OPEN_POLLS - 1:
            g.sleep(POLL_MS)
    return False


def _choose(g: Game, gift: int) -> bool:
    """Tap a gift that can be opened: True once its Open button shows. A lost tap is made
    once more, on a gift whose outline still shows."""
    for i in range(GIFT_TRIES):
        spot = gift if i == 0 else find_gift(g)
        if spot is None:
            return False
        g.tap(atlas.XMAS_GIFTS[spot], 1000, hold=lambda: not is_page(g))
        if _wait_open(g):
            return True
    return False


def _take_reward(g: Game) -> bool:
    """After a tap on Open: press the reward's OK once it shows; a lost tap on Open is made
    once more."""
    for i in range(OK_POLLS):
        img, client = g.client_image()
        ok = reward_ok(img)
        if ok is not None:
            _press_ok(g, ok, client)
            return True
        if i == OPEN_AGAIN and open_shown(img) and not _priced(g):
            _press_open(g)
        if i < OK_POLLS - 1:
            g.sleep(POLL_MS)
    return False


def _wait_back(g: Game) -> bool:
    """After a tap on OK: the page without the reward over it, a lost tap made once more."""
    for i in range(PAGE_POLLS):
        img, client = g.client_image()
        if scene_matches(img) >= SCENE_MIN:
            return True
        ok = reward_ok(img) if i == PAGE_POLLS // 2 else None
        if ok is not None:
            _press_ok(g, ok, client)
        if i < PAGE_POLLS - 1:
            g.sleep(POLL_MS)
    return False


# -- the gift ------------------------------------------------------------------------------------


def _missed(g: Game, what: str, name: str) -> None:
    g.status(f"Christmas event: {what}")
    event_pages.capture_once(g, f"christmas-{name}.png")


def open_gift(g: Game) -> bool | None:
    """The event's page is open: open the gift of the day. True = opened, its reward taken;
    False = no gift can be opened now; None = the page did not answer as measured (a status
    line and a capture say where)."""
    gift = find_gift(g)
    if gift is None:
        return False
    if not _choose(g, gift):
        _missed(g, "a gift was chosen, its Open button did not show", "no-open")
        return None
    if _priced(g):
        _missed(g, "the Open button shows a price in gems, not pressed", "gem-on-open")
        return None
    _press_open(g)
    if not _take_reward(g):
        _missed(g, "Open was pressed, the reward's OK did not show", "no-ok")
        return None
    if not _wait_back(g):
        _missed(g, "the gift is opened, its reward did not close", "reward-open")
        return None
    return True


def visit(g: Game, slot: int) -> bool:
    """The event's page is open, through the bell of the list's card `slot`. False when it did
    not answer: the gift may still be there (note_look)."""
    if not on(g.settings):
        g.status(f"Events: card {slot + 1} is the Christmas event (switch off)")
        event_pages.rest_card(g, slot)
        return True
    g.status(f"Events: card {slot + 1} is the Christmas event, looking for the gift of the day")
    opened = open_gift(g)
    if opened:
        g.status("Christmas event: the gift of the day is opened")
        return True
    if opened is False:
        # the outline did not read, or the bell is for something else: the player is told where
        _missed(g, "no gift to open now, its bell may be for the Milestone avatar", "no-gift")
    event_pages.rest_card(g, slot)
    return opened is False
