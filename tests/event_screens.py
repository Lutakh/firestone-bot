"""A scene bench for the events list and the pages its cards open (a helper module: pytest does
not collect it): real crops of game 9.1.x (the owner's 1920x1009 Epic client, 2026-12-24;
fixture christmas-dec24.npz) drawn at any client shape by a model that knows nothing of the
atlas or the Viewport, so a wrong anchor in the bot fails here.

- canvas scale s = min(W / 1920, H / 1080), k = s / (1009 / 1080): the size of one reference
  client px (the captures') on the client;
- the list, the Frostfire Festival's cabin (the Christmas event), World domination (a basic
  event) and the Winter festival's market are centred: x' = W / 2 + (x - 960) k, y' = H / 2 +
  (y - 504.5) k. Measured on both seasonal pages at 13 shapes, within 1 px;
- the cabin's X keeps the window's top-right corner, its Milestone medallion the left edge at
  mid-height.

The crops are block means (LAYERS gives each one's rect in client px and its reduction) with 5
bits a colour (all of them for EXACT's, read by an exact colour); what shows outside them is
flat. A gift's outline pulses with the virtual clock, 3 s from one full glow to the next, and
goes out in between: the game's only grows thin (measured on the gift of 2026-12-24).

A click is answered by a model of the game: a card opens its page, a gift that can be opened
comes to the middle, its Open plays 1.5 s then shows the reward, OK gives the page back with
the card's bell out, an X leaves. Between the list and a page, both ways, the main screen shows
until the next picture is ready. "Show me" and the two offers behind it are real money, the
medallion opens a panel the bot knows nothing of: pressing one of them is a fault, and so are a
tap on a gift that cannot be opened and any tap on the other pages but on their tab, Claim and
X (the Winter market sells for candies and for money). `lose` holds the numbers of the taps the
game does not take (0 is the first); `slow` seconds pass before a page or a button answers.

The Decorated Heroes page was not captured with these: a stand-in, its X and its two first tabs
drawn where they were measured on 2026-09-25, enough for the real decorated_heroes.is_page.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from firestone_bot import game as game_mod
from firestone_bot.features import claim_events, event_watch
from firestone_bot.game import Game
from firestone_bot.platform import capture
from firestone_bot.platform.types import Rect, WindowInfo
from firestone_bot.settings import Settings
from firestone_bot.vision import layouts
from tests.screens import SHAPES, Clock, SBox, k_of, resample

__all__ = ["SHAPES", "EventGame", "EventScene", "event_game"]

FIXTURE = Path(__file__).parent / "fixtures" / "christmas-dec24.npz"
# name -> (rect in client px of the 1920x1009 captures, block-mean reduction)
LAYERS = {
    "page": ((0, 0, 1920, 1008), 4),  # the cabin once the gift of the day is opened
    "gifts_lit": ((64, 740, 1080, 1008), 2),  # the 15 gifts, their outlines at full glow
    "gifts_off": ((64, 740, 1080, 1008), 2),  # no outline, the opened gift's place empty
    "x_corner": ((1800, 6, 1892, 98), 1),
    "bubble": ((820, 160, 1480, 592), 4),  # "Choose your gift!"
    "no_bubble": ((820, 160, 1480, 592), 4),  # nobody speaks: a gift chosen, its reward
    "chosen": ((780, 330, 1140, 750), 2),  # the chosen gift and its Open
    "rewards": ((580, 70, 1340, 830), 4),  # "Here are your rewards!" and its OK
    "offers": ((440, 160, 1520, 920), 4),
    "list": ((408, 28, 1512, 1004), 4),
    "list_edge": ((1396, 8, 1532, 768), 2),  # its X and the cards' bells
    "wd": ((184, 0, 1760, 1008), 8),
    "wd_tabs": ((940, 0, 1340, 80), 2),  # the Challenges tab, selected, its bell
    "wd_claim": ((1330, 310, 1640, 410), 2),
    "wd_x": ((1670, 48, 1760, 138), 2),
    "winter": ((144, 16, 1824, 984), 8),
    "winter_x": ((1666, 16, 1776, 146), 2),
}
EXACT = ("wd_claim",)
CENTRE, CORNER, LEFT = "centre", "corner", "left"
# The gifts' boxes, measured on the captures (client px, their centres; half sizes 50 x 50)
GIFTS = (
    *((153, 803), (280, 781), (396, 803), (538, 818), (662, 822), (774, 811), (886, 814)),
    *((1002, 837), (142, 919), (273, 900), (392, 926), (542, 934), (680, 941), (800, 919)),
    (920, 927),
)
FIRST_OPENED = 0  # the gift opened on the captures: its place is empty on "gifts_off"
OPEN = (804, 656, 1116, 732)
OK = (916, 604, 1176, 668)
SHOW_ME = (1200, 308, 1420, 364)
OFFERS = (492, 192, 1428, 896)  # two cards, each one a button
OFFERS_X = (1475, 88, 1543, 156)
OFFERS_X_SHIFT = (1509 - 1846, 122 - 52)  # from the cabin's X, the same sprite
MILESTONE = (8, 446, 160, 604)
PAGE_X = (1812, 20, 1880, 88)
X_AREA = (1800, 6, 1892, 98)
WALL = (19, 30, 63)  # the cabin's wall, BGR
LIST_X = (1457, 16, 1521, 80)
CARDS = tuple((474, 262 + i * 172, 1444, 414 + i * 172) for i in range(3))
CARD_BELLS = tuple((1408, 254 + i * 172, 1462, 306 + i * 172) for i in range(3))
WD_TAB = (966, 14, 1298, 78)
WD_CLAIM = (1341, 322, 1629, 402)
WD_X = (1682, 60, 1748, 126)
WINTER_X = (1676, 36, 1766, 126)
DH_X = (1751, 41, 1819, 109)
DH_X_SHIFT = (1785 - 1846, 75 - 52)  # from the cabin's X, the same sprite
DH_TABS = (
    ((300, 160, 540, 192), (0x90, 0xD0, 0xE8)),  # Challenges, selected (BGR)
    ((580, 160, 800, 192), (0xF0, 0x90, 0x88)),  # Medals
)
PULSE_S = 3.0
OPENING_S = 1.5
LOAD_S = 0.3  # the main screen between the list and a page (0.1 to 0.5 s in the captures)
DIM = 0.5  # the page under a pop-up
FLAT = {
    **dict.fromkeys(("list", "wd", "winter", "blank", "dh"), (60, 50, 40)),
    "main": (52, 60, 70),
}
LAVENDER = (224, 172, 178)  # the list's background, BGR: a card's bell painted over
CAN_OPEN = ("cabin", "chosen")
PAGE_XS = {"wd": WD_X, "winter": WINTER_X, "dh": DH_X}

_FIX: dict[str, np.ndarray] = {}
# The last pictures drawn, for every scene: with what was read of each (EventScene.read_once)
_DRAWN: OrderedDict[tuple, tuple[np.ndarray, dict]] = OrderedDict()
DRAWN_BYTES = 120_000_000


def fixture(name: str) -> np.ndarray:
    if not _FIX:
        with np.load(FIXTURE) as z:
            _FIX.update({k: z[k] for k in z.files})
    return _FIX[name]


def _moved(rect, shift):
    (x1, y1, x2, y2), (dx, dy) = rect, shift
    return (x1 + dx, y1 + dy, x2 + dx, y2 + dy)


def _around(centre, reach):
    x, y = centre
    return (x - reach, y - reach, x + reach, y + reach)


@dataclass
class Card:
    """A card of the list: "cabin" (the Christmas event), "wd" (a basic event with one
    finished challenge), "winter", "dh" (Decorated Heroes, nothing to claim, its bell stays),
    or "blank" (a page nothing is known of: no X, and no tap leaves it)."""

    kind: str
    bell: bool = True
    claimable: bool = True  # wd: its first challenge
    tab: bool = True  # wd: the card's bell is on its Challenges tab too
    fades: bool = False  # its bell goes out once its page is opened


@dataclass
class EventScene:
    """The game around the events list, on a client of w x h at `origin` (1280x720 unless
    said: half the pixels of the captures' client, the visits' tests are twice as quick)."""

    w: int = 1280
    h: int = 720
    cards: list[Card] = field(
        default_factory=lambda: [Card("cabin"), Card("wd"), Card("winter", bell=False)]
    )
    gift: bool = True  # the free gift of the day is not opened yet
    lose: frozenset[int] = frozenset()  # taps not taken by the game, by number
    slow: float = 0.0  # s before a page or a button answers
    first_page: float = 0.0  # s more before the first page opened (read from the disk)
    opening: float = OPENING_S  # s between Open and its reward
    light: float = 1.0  # what the capture keeps of the colours (a dimming filter)
    phase: float = 0.0  # s into the outlines' pulse at time 0
    mode: str = "nearest"
    origin: tuple[int, int] = (37, 52)
    gone: tuple[int, ...] = ()  # gifts opened on the days before: their places are empty
    gem_on_open: int | None = None  # Open carries a price from this many taps on
    milestone: bool = False  # its bell keeps the cabin's card lit once the gift is opened
    no_way_out: tuple[str, ...] = ()  # pages whose X takes no tap
    reward_stays: bool = False  # the reward's OK takes no tap
    reward_low: int = 0  # reference px: a reward drawn this much lower than the captured one
    list_lost: int = 0  # openings of the list that do not bring it (open_screen gave up)

    def __post_init__(self):
        self.k = k_of(self.w, self.h)
        self.client = Rect(*self.origin, self.w, self.h)
        self.state = "main"  # main, list, a card's kind, chosen, opening, rewards, offers
        self.card: int | None = None
        self.tab = "events"  # wd
        self.centre_gift: int | None = None
        self.opened: list[int] = []  # gifts opened
        self.claimed = 0  # challenges
        self.pointer = (0, 0)
        self.taps: list[tuple[str, int, int]] = []  # (state, client x, y in reference px)
        self.faults: list[str] = []
        self.after: tuple[float, str] | None = None  # (time, the state coming)
        self.recovered = 0  # main_menu had something to close
        self.clock = Clock()

    # -- geometry (client px of this client) ------------------------------------------------
    def box(self, rect, anchor: str = CENTRE) -> SBox:
        k = self.k
        ox = {CENTRE: self.w / 2 - 960 * k, CORNER: self.w - 1920 * k, LEFT: 0.0}[anchor]
        oy = 0.0 if anchor == CORNER else self.h / 2 - 504.5 * k
        x1, y1, x2, y2 = rect
        return SBox(ox + x1 * k, oy + y1 * k, ox + x2 * k, oy + y2 * k)

    # -- drawing ----------------------------------------------------------------------------
    def _paint(
        self, img: np.ndarray, name: str, anchor: str = CENTRE, part=None, shift=(0, 0)
    ) -> None:
        """Draw a layer on the client image (`part`: only that rect of it; `shift`: drawn
        that far from its place; reference px)."""
        rect, f = LAYERS[name]
        b, src = self.box(_moved(rect, shift), anchor), fixture(name)
        clip = self.box(part, anchor) if part else b
        x1, y1 = max(0, round(clip.x1)), max(0, round(clip.y1))
        x2, y2 = min(self.w, round(clip.x2)), min(self.h, round(clip.y2))
        if x2 <= x1 or y2 <= y1:
            return
        step = 1 / (f * self.k)  # source px per client px
        x0, y0 = (x1 - b.x1) * step, (y1 - b.y1) * step
        if self.mode == "nearest":  # uint8 all through: the 4K scenes stay quick
            cols, rows = (
                np.clip(((np.arange(n) + 0.5) * step + at).astype(int), 0, size - 1)
                for n, at, size in ((x2 - x1, x0, src.shape[1]), (y2 - y1, y0, src.shape[0]))
            )
            img[y1:y2, x1:x2] = src[rows].take(cols, axis=1)
            return
        out = resample(src, x0, y0, step, x2 - x1, y2 - y1, self.mode)
        img[y1:y2, x1:x2] = np.rint(out).clip(0, 255).astype(np.uint8)

    def _fill(self, img: np.ndarray, rect, bgr, anchor: str = CENTRE) -> None:
        b = self.box(rect, anchor)
        img[max(0, round(b.y1)) : round(b.y2), max(0, round(b.x1)) : round(b.x2)] = bgr

    def glow(self) -> int:
        """The gifts' outlines, 0 (gone) to 4 (full glow)."""
        if not self.gift:
            return 0
        t = (self.clock.t + self.phase) / PULSE_S * 2 * np.pi
        return round(4 * min(1.0, max(0.0, 0.55 + 0.75 * float(np.cos(t)))))

    def _cabin(self, glow: int) -> np.ndarray:
        img = np.empty((self.h, self.w, 3), np.uint8)
        img[:] = WALL
        self._paint(img, "page")
        for rect in (X_AREA, MILESTONE):  # centred with the page: drawn at their own anchors
            self._fill(img, rect, WALL)
        self._paint(img, "page", LEFT, MILESTONE)
        if self.gift:
            self._paint(img, "gifts_off")
            if glow:
                off = img.copy()
                self._paint(img, "gifts_lit")
                for i in self.gone:
                    self._paint(img, "gifts_off", part=_around(GIFTS[i], 60))
                if glow < 4:
                    blend = off.astype(np.float32) * (1 - glow / 4)
                    blend += img.astype(np.float32) * (glow / 4)
                    img = np.rint(blend).astype(np.uint8)
            if self.state == "cabin":
                self._paint(img, "bubble")
        else:
            self._paint(img, "gifts_off")
        if self.state not in ("cabin", "offers"):
            self._paint(img, "no_bubble")
        self._paint(img, "x_corner", CORNER)
        return img

    def _picture(self, key: tuple) -> np.ndarray:
        img = self._draw(key)
        return img if self.light == 1 else np.rint(img * self.light).astype(np.uint8)

    def _draw(self, key: tuple) -> np.ndarray:
        state = key[0]
        if state in ("cabin", "chosen", "opening"):
            img = self._cabin(key[1])
            if state == "chosen":
                self._paint(img, "chosen")
                if self._priced():
                    self._fill(img, (1040, 684, 1066, 708), (159, 0, 157))
            return img
        if state in ("rewards", "offers"):
            img = np.rint(self._cabin(0) * DIM).astype(np.uint8)
            self._paint(img, state, shift=(0, self.reward_low if state == "rewards" else 0))
            if state == "offers":
                self._paint(img, "x_corner", shift=OFFERS_X_SHIFT)
            return img
        img = np.empty((self.h, self.w, 3), np.uint8)
        img[:] = FLAT[state]
        if state == "list":
            self._paint(img, "list")
            self._paint(img, "list_edge", part=(1396, 8, 1532, 92))
            for i, bell in enumerate(CARD_BELLS):
                self._paint(img, "list_edge", part=(1400, bell[1] - 6, 1470, bell[3] + 6))
                if i >= len(self.cards) or not self.cards[i].bell:
                    self._fill(img, bell, LAVENDER)
        elif state == "wd":
            self._paint(img, "wd")
            self._paint(img, "wd_tabs")
            self._paint(img, "wd_x")
            card = self.cards[self.card]
            if not (card.bell and card.tab):
                self._fill(img, (1280, 4, 1334, 52), FLAT["wd"])
            if self.tab == "challenges" and card.claimable:
                self._paint(img, "wd_claim")
            else:
                self._fill(img, (1330, 310, 1640, 410), (190, 200, 205))
        elif state == "winter":
            self._paint(img, "winter")
            self._paint(img, "winter_x")
        elif state == "dh":
            for rect, bgr in DH_TABS:
                self._fill(img, rect, bgr)
            self._paint(img, "x_corner", shift=DH_X_SHIFT)
        elif state == "main" and any(c.bell for c in self.cards):
            r = self.main_bell
            img[r.y : r.y + r.h, r.x : r.x + r.w] = (8, 10, 240)
        return img

    main_bell = Rect(0, 0, 1, 1)  # set by event_game: where the bot reads the Events bell

    def image(self) -> np.ndarray:
        """The client's pixels now (BGR), read-only."""
        return self._now()[0]

    def read_once(self, name: str, read):
        """`read()` once per picture: the same pixels give the same answer."""
        known = self._now()[1]
        if name not in known:
            known[name] = read()
        return known[name]

    def _now(self) -> tuple[np.ndarray, dict]:
        self.tick()
        cards = tuple((c.kind, c.bell, c.claimable, c.tab) for c in self.cards)
        glow = self.glow() if self.state in ("cabin", "chosen", "opening") else 0
        key = (self.state, glow, self.gift, self.tab, self.card, cards, self._priced())
        look = (self.w, self.h, self.mode, self.light, self.gone, self.reward_low, self.main_bell)
        if (key, look) not in _DRAWN:
            img = self._picture(key)
            img.flags.writeable = False
            while _DRAWN and sum(p.nbytes for p, _ in _DRAWN.values()) + img.nbytes > DRAWN_BYTES:
                _DRAWN.popitem(last=False)
            _DRAWN[key, look] = (img, {})
        _DRAWN.move_to_end((key, look))
        return _DRAWN[key, look]

    # -- the platform -----------------------------------------------------------------------
    def grab(self, r: Rect) -> np.ndarray:
        img, c = self.image(), self.client
        out = np.zeros((r.h, r.w, 3), np.uint8)
        x1, y1 = max(r.x, c.x), max(r.y, c.y)
        x2, y2 = min(r.x + r.w, c.x + c.w), min(r.y + r.h, c.y + c.h)
        if x2 > x1 and y2 > y1:
            if (x2 - x1, y2 - y1) == (r.w, r.h):
                return img[y1 - c.y : y2 - c.y, x1 - c.x : x2 - c.x]
            out[y1 - r.y : y2 - r.y, x1 - r.x : x2 - r.x] = img[
                y1 - c.y : y2 - c.y, x1 - c.x : x2 - c.x
            ]
        return out

    def window(self) -> WindowInfo:
        c = self.client
        return WindowInfo(
            handle=1,
            title="Firestone",
            pid=1,
            exe="Firestone.exe",
            outer=c,
            client=c,
            maximized=True,
            fullscreen=False,
        )

    # -- the game's answers -----------------------------------------------------------------
    def tick(self) -> None:
        if self.after is not None and self.clock.t >= self.after[0]:
            coming, self.after = self.after[1], None
            if coming == "rewards":
                self.gift = False
                self.opened.append(self.centre_gift)
                card = self.cards[self.card]
                card.bell = self.milestone
            self.state = coming

    def _go(self, state: str, delay: float = 0.0) -> None:
        if "list" in (self.state, state):  # what was on screen is put away at once
            if self.state == "list" and state != "main":
                delay, self.first_page = delay + self.first_page, 0.0
            self.state = "main"
            delay += LOAD_S
        self.after = (self.clock.t + self.slow + delay, state)
        self.tick()

    def _priced(self) -> bool:
        return self.gem_on_open is not None and len(self.taps) >= self.gem_on_open

    def _leave(self, page: str) -> None:
        if page not in self.no_way_out:
            self._go("list")

    def press(self) -> None:
        self.tick()
        x, y = self.pointer[0] - self.client.x, self.pointer[1] - self.client.y
        number = len(self.taps)
        at = lambda rect, anchor=CENTRE: self.box(rect, anchor).contains(x, y)
        self.taps.append((self.state, x, y))
        if self.state in ("cabin", "chosen", "opening", "rewards") and at(MILESTONE, LEFT):
            self.faults.append("the Milestone medallion pressed")
        if self.state == "cabin" and not self.gift and at(SHOW_ME):
            self.faults.append("Show me pressed (real-money offers)")
            self.state = "offers"
            return
        if self.state == "offers" and at(OFFERS):
            self.faults.append("a real-money offer pressed")
        if number in self.lose or self.after is not None:
            return
        if self.state == "list":
            for i, rect in enumerate(CARDS[: len(self.cards)]):
                if at(rect):
                    self.card, self.tab = i, "events"
                    self.cards[i].bell &= not self.cards[i].fades
                    self._go(self.cards[i].kind)
            if at(LIST_X):
                self._go("main")
        elif self.state in CAN_OPEN:
            if at(PAGE_X, CORNER):
                self._leave(self.state)
            elif self.state == "chosen" and at(OPEN):
                if self._priced():
                    self.faults.append("an Open with a price pressed")
                self.state = "opening"
                self._go("rewards", self.opening)
            else:
                for i, gift in enumerate(GIFTS):
                    if at(_around(gift, 50)):
                        if not self.gift or i in self.gone:
                            self.faults.append("a gift pressed with none to open")
                        else:
                            self.centre_gift = i
                            self._go("chosen", 0.4)
        elif self.state == "rewards":
            if at(_moved(OK, (0, self.reward_low))) and not self.reward_stays:
                self._go("cabin")
        elif self.state == "offers":
            if at(OFFERS_X):
                self._go("cabin")
        elif self.state == "wd" and at(WD_TAB):
            self.tab = "challenges"
        elif self.state == "wd" and at(WD_CLAIM):
            card = self.cards[self.card]
            if self.tab == "challenges" and card.claimable:
                self.claimed += 1
                card.claimable = card.bell = False
        elif self.state in PAGE_XS:
            if at(PAGE_XS[self.state]):
                self._leave(self.state)
            else:
                self.faults.append(f"a tap on the {self.state} page beside its X")


class EventGame(Game):
    """The real Game on an EventScene: captures, input, window and time are the scene's."""

    def __init__(self, scene: EventScene, settings: Settings):
        super().__init__(settings)
        self.scene = scene
        self.style = "new"
        self.lines: list[str] = []
        self.status_cb = self.lines.append
        self.captures: list[str] = []
        self.window = scene.window()

    def save_diagnostic(self, name: str, block: int = 1) -> None:
        self.captures.append(name)

    def _thumbnail(self):
        return self.scene.read_once("thumbnail", super()._thumbnail)

    def open_screen(self, p, expect, *a, **k) -> bool:
        """The Events icon of the main screen (its place is another test's business)."""
        assert self.scene.state == "main", self.scene.state
        if self.scene.list_lost:
            self.scene.list_lost -= 1
            self.sleep(2 * self.EXPECT_TIMEOUT_MS)
            return False
        self.scene._go("list")
        self.sleep((self.scene.slow + LOAD_S) * 1000 + 100)
        return self.found(expect)


def event_game(
    monkeypatch,
    scene: EventScene,
    tmp_path,
    timing="fast",
    real_menu=False,
    since_reset=2.0,
    **settings,
) -> EventGame:
    """An EventGame with the platform patched, on the main screen. `real_menu`: the real
    main_menu closes what is open (the scene only says when the main screen is reached).
    `since_reset`: hours since the last daily reset, whatever LastTokenReset and today's date."""
    s = Settings(path=str(tmp_path / "settings.ini"), loaded=True)
    for key, value in {"Events": "1", "LastTokenReset": "20261224100012", **settings}.items():
        s.set(key, value)
    g = EventGame(scene, s)
    g.timing = timing

    def move(x, y):
        scene.pointer = (x, y)

    inp = SimpleNamespace(
        move=move, click=scene.press, drag=None, wheel=lambda n, interval=0: None, key=None
    )

    def main_menu(game):
        scene.tick()
        scene.recovered += scene.state != "main"
        scene.state, scene.after = "main", None
        return True

    monkeypatch.setattr(game_mod, "inp", inp)
    monkeypatch.setattr(capture, "grab", scene.grab)
    monkeypatch.setattr(game_mod, "find_game_window", scene.window)
    monkeypatch.setattr(game_mod, "activate", lambda win: True)
    monkeypatch.setattr(game_mod, "time", scene.clock)
    monkeypatch.setattr(event_watch, "_now_ms", lambda: int(scene.clock.t * 1000))
    monkeypatch.setattr(event_watch, "hours_since", lambda stamp: since_reset)
    if real_menu:
        on_main = lambda game: scene.tick() or scene.state == "main"
        monkeypatch.setattr(layouts, "on_new_main_screen", on_main)
    else:
        monkeypatch.setattr(claim_events, "main_menu", main_menu)
    g.refresh_window()
    r = g._viewport().probe_rect_screen(g.ms.events_bell)
    scene.main_bell = Rect(r.x - scene.client.x, r.y - scene.client.y, r.w, r.h)
    return g
