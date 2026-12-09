"""Close X's read by their look, and big_close clicking the one it reads (2026-12-09).

A game update closed the Arena of Kings by its X only, and its X follows the 16:9 canvas where
BIG_CLOSE clicks the window's corner: the bot stayed on the arena after its battles ("missclicks
constantly in the upper right corner above the actual closing X", players, 2026-12-09).

Fixture close-x-dec09.npz: crops of real captures (BGR), "<key>_at" = (x, y, client w, client h)
of the crop's top-left corner:
- arena: captures/dec09/arena-stuck (the arena after its battles, the owner's 1920x1009);
- town: captures/dec09/after-arena-x (the town's X in the window's corner);
- town_shaded: captures/after_alchemist.png (2026-09: the ring's lighter top lost, 68 x 44);
- half_res: captures/dec09/arena-end/185632-011.png (the arena at 960x505);
- buy_popup: captures/dec09/arena-buy/4-after-opponent (the arena's "get 5 tokens" popup);
- look-alikes: the mail icon's envelope (captures/steam_after_mail.png), map art
  (captures/after_cycle.png), an event card (diagnostics 20261205-040725-events-no-claim),
  orange reward tiles (captures/ev3_challenges.png), small map art at 1440x900
  (captures/sizes-20261031/map-1440x900.png);
- main screens, orange art in big_close's top-right area and no X: a red moon, a "Sale" chest
  and the corner's gear (captures/ev0_main.png), a chest on snow (captures/after_main_menu.png),
  a dragon and its red swirl at 1920x800 (captures/dec09/sizes/1920x800-main).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from firestone_bot.features import big_close as big_close_mod
from firestone_bot.platform.window import Rect
from firestone_bot.vision import close_x, layouts
from firestone_bot.vision.atlas import BIG_CLOSE
from firestone_bot.vision.viewport import Viewport

FIX = np.load(Path(__file__).parent / "fixtures" / "close-x-dec09.npz")
S0 = 1009 / 1080  # canvas scale of the captures' 1920x1009 client
ARENA_X = (1859, 120)  # the arena's X, canvas px
CENTRES = {  # the X's centre in the source capture, client px
    "arena": (1800, 110),
    "town": (1846, 52),
    "town_shaded": (1846, 52),
    "half_res": (900, 55),
    "buy_popup": (1353, 332),
}
LOOK_ALIKES = ("mail_icon", "map_art", "event_card", "reward_tiles", "map_small")
MAIN_SCREEN = ("main_moon", "main_sale", "main_gear", "snow_chest", "dragon")


def client_with(key: str) -> np.ndarray:
    """The crop pasted at its place on a black client of its capture's size."""
    x, y, w, h = (int(v) for v in FIX[key + "_at"])
    crop = FIX[key]
    img = np.zeros((h, w, 3), np.uint8)
    img[y : y + crop.shape[0], x : x + crop.shape[1]] = crop
    return img


def scaled(crop: np.ndarray, k: float) -> np.ndarray:
    """Nearest-neighbour resize by `k`."""
    h, w = crop.shape[:2]
    ys = np.minimum((np.arange(round(h * k)) / k).astype(int), h - 1)
    xs = np.minimum((np.arange(round(w * k)) / k).astype(int), w - 1)
    return crop[ys][:, xs]


def arena_client(w: int, h: int) -> np.ndarray:
    """A w x h client with the arena's X drawn at its canvas place and scale."""
    x0, y0, s = close_x.canvas_origin(w, h)
    crop = scaled(FIX["arena"], s / S0)
    cx, cy = x0 + ARENA_X[0] * s, y0 + ARENA_X[1] * s
    # the crop's X centre sits 60 px from its corner at 1920x1009
    left = round(cx - 60 * s / S0)
    top = round(cy - 60 * s / S0)
    img = np.zeros((h, w, 3), np.uint8)
    img[top : top + crop.shape[0], left : left + crop.shape[1]] = crop[: h - top, : w - left]
    return img


@pytest.mark.parametrize("key", sorted(CENTRES))
def test_a_real_x_is_found_at_its_centre(key):
    found = close_x.find_all(client_with(key))
    assert len(found) == 1
    cx, cy = CENTRES[key]
    assert abs(found[0].cx - cx) <= 3 and abs(found[0].cy - cy) <= 3


@pytest.mark.parametrize("key", LOOK_ALIKES)
def test_look_alikes_are_no_x(key):
    assert close_x.find_all(client_with(key)) == []


@pytest.mark.parametrize("key", MAIN_SCREEN)
def test_the_main_screen_shows_no_x(key):
    """big_close clicks the corner there: the gear opens the settings window, the sign of the
    main screen that main_menu waits for (review, 2026-12-09)."""
    img = client_with(key)
    assert close_x.find_all(img) == [] and close_x.top_right(img) is None


def test_the_arena_x_is_read_in_the_top_right_area():
    x = close_x.top_right(client_with("arena"))
    assert x is not None and abs(x.cx - 1800) <= 3 and abs(x.cy - 110) <= 3


def test_the_corner_x_wins_over_a_dialog_x_below_it():
    # the town's corner X pasted alone over the arena: both X's on screen, the corner's wins
    # (pasting the whole corner covered the arena's X: the rule was not tested, review of
    # 2026-12-09)
    img = client_with("arena")
    town = client_with("town")
    img[14:90, 1810:1884] = town[14:90, 1810:1884]
    assert len(close_x.find_all(img)) == 2
    x = close_x.top_right(img)
    assert abs(x.cx - 1846) <= 3 and abs(x.cy - 52) <= 3


def test_the_arena_buy_popup_x_is_below_the_top_right_area():
    img = client_with("buy_popup")
    assert close_x.top_right(img) is None
    assert len(close_x.find_all(img)) == 1


@pytest.mark.parametrize(
    "w,h",
    [
        (1920, 1009),
        (1920, 1080),
        (1280, 720),
        (1400, 1009),
        (1600, 1000),
        (1920, 800),
        (2560, 1080),
        (3840, 2160),
        (1024, 768),
    ],
)
def test_the_arena_x_is_found_at_every_client_shape(w, h):
    img = arena_client(w, h)
    x0, y0, s = close_x.canvas_origin(w, h)
    x = close_x.top_right(img)
    assert x is not None
    assert abs(x.cx - (x0 + ARENA_X[0] * s)) <= 4 * s / S0
    assert abs(x.cy - (y0 + ARENA_X[1] * s)) <= 4 * s / S0


# --- big_close ------------------------------------------------------------------------------
class Closer:
    """big_close's view of the game: a client image at `origin`, taps recorded."""

    def __init__(self, img, style="classic", origin=(0, 0), fail=False):
        self.img, self.style, self.fail = img, style, fail
        h, w = img.shape[:2]
        self.client = Rect(origin[0], origin[1], w, h)
        self.vp = Viewport(self.client)
        self.taps, self.lines = [], []

    def client_image(self):
        if self.fail:
            raise OSError("capture failed")
        return self.img, self.client

    def _viewport(self):
        return self.vp

    def tap(self, p, settle_ms=1500, expect=None):
        self.taps.append(("point", p))

    def tap_screen(self, sx, sy, settle_ms=1000):
        self.taps.append(("screen", sx, sy))

    def status(self, text):
        self.lines.append(text)


def test_big_close_clicks_the_arena_x_where_it_shows():
    g = Closer(client_with("arena"), origin=(0, 23))
    big_close_mod.big_close(g)
    ((kind, sx, sy),) = g.taps
    assert kind == "screen" and abs(sx - 1800) <= 3 and abs(sy - 23 - 110) <= 3
    assert not g.lines  # usual on most window shapes: no line of the activity log


def test_big_close_clicks_the_town_x_quietly():
    g = Closer(client_with("town"))
    big_close_mod.big_close(g)
    assert g.taps[0][0] == "screen" and not g.lines


def test_big_close_clicks_the_gear_of_the_main_screen():
    g = Closer(client_with("main_gear"))
    big_close_mod.big_close(g)
    assert g.taps == [("point", BIG_CLOSE)] and not g.lines


def test_big_close_falls_back_on_the_corner_without_an_x():
    g = Closer(np.zeros((1009, 1920, 3), np.uint8))
    big_close_mod.big_close(g)
    assert g.taps == [("point", BIG_CLOSE)]


def test_big_close_falls_back_on_the_corner_when_the_capture_fails():
    g = Closer(client_with("arena"), fail=True)
    big_close_mod.big_close(g)
    assert g.taps == [("point", BIG_CLOSE)]


def test_big_close_does_nothing_on_the_new_main_screen(monkeypatch):
    monkeypatch.setattr(layouts, "on_new_main_screen", lambda g: True)
    g = Closer(client_with("arena"), style="new")
    big_close_mod.big_close(g)
    assert g.taps == []


def test_big_close_reads_the_x_on_the_new_style_too(monkeypatch):
    monkeypatch.setattr(layouts, "on_new_main_screen", lambda g: False)
    g = Closer(client_with("arena"), style="new")
    big_close_mod.big_close(g)
    assert g.taps[0][0] == "screen"


def test_top_right_area_reaches_the_window_corner():
    for w, h in [(1920, 1009), (2560, 1080), (1400, 1009)]:
        x1, y1, x2, y2 = close_x.top_right_area(w, h)
        assert (y1, x2) == (0, w)
        # the arena's X is inside, the corner too
        x0, cy0, s = close_x.canvas_origin(w, h)
        assert x1 < x0 + ARENA_X[0] * s < x2 and cy0 + ARENA_X[1] * s < y2
        assert x1 < w - 40 and y2 > 40
