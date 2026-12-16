"""Black bars around the game's picture in a frameless window (Windows), taken out of the
client rect so that the atlas maps onto the picture (report 89H9TQ, 2026-12-15).

That player's game, in fullscreen on a 1920x1080 screen, drew a 1920x1010 picture between two
black bars 35 px tall (why is not known: docs/MEASUREMENTS.md 2026-12-16; the owner's
fullscreen fills its screen, 4.2). The bot took the whole client for the picture: the
interface style read as classic, the X's not found, the reads and taps up to 60 px off (32 px
at the dialogs' X), until the player went back to a maximised window. The macOS backend
measures its own bars on the window's own image (platform/mac/window.py); here they are
measured on a capture of the screen, so only while the game is in front, and kept for the
window's geometry: measured again at a read of the window made with the game already in front
TTL s or more after (Game.focus during a cycle, the environment checks; once focus() or the
foreground guard has brought the game forward, only a window without bars taken out is read
again), so a feature that runs longer without such a read keeps its reading that long.

A window with a frame draws its picture over its whole client (Unity's windowed modes): it is
never measured. A capture whose bars could be a dark screen (a loading screen, bars on both
axes or on one end only, a picture whose first line is mostly black, an unlikely shape) reads
as no bars: the bot then works as before this change. A bar line is judged on its middle part:
an overlay in a corner of the screen over a bar (an FPS counter, a voice chat's widget) leaves
it a bar line. A change is read again on a second capture SETTLE s later, which decides: the
first one may show the screen of the window that was in front a moment before. Bars once read
are kept for a reading without bars while one of their places stays black (a notification over
one of them, a dark screen), and for one a rounding away; a reading with other bars replaces
them (a picture whose edge rows are black reads as bigger bars, until a later reading).

The bot's activity overlay is left out of captures from Windows 10 2004 on (gui/overlay.py);
before, it sits in the client's top strip, so over a top bar, and the bars are not found.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import replace

import numpy as np

from .types import Rect, WindowInfo

log = logging.getLogger(__name__)

Bars = tuple[int, int, int, int]  # (top, bottom, left, right), physical px

NO_BARS: Bars = (0, 0, 0, 0)
BLACK_MAX = 12  # a bar pixel: every channel below this (the bars are drawn 0, 0, 0)
LINE_DARK = 0.995  # a bar line (a row or a column): this share of it black at least
MIN_BAR = 2  # px: thinner is the rounding of a picture that fills its screen
NEAR = 2  # px: the picture is centred, its two bars differ by a rounding at most
EDGE_CONTENT = 0.5  # the picture's first line inside a bar: this share of it not black at least
ASPECT = (1.2, 2.6)  # the picture's width over its height: 5:4 to a maximised ultrawide
GONE = 0.5  # a bar's place showing the game over this share of it: the bar went
CORNER = 0.2  # share of a line left out at each end when judged a bar line (corner overlays)
TTL = 10.0  # s: a geometry's bars (or none) are measured again after this, the game in front
SETTLE = 0.25  # s: a change is read again after this, on a second capture


def _ends(lines: np.ndarray) -> tuple[int, int]:
    """The runs of True at both ends of a 1-D mask (all True: its length and 0)."""
    n = len(lines)
    if n == 0:
        return 0, 0
    if lines.all():
        return n, 0
    return int(np.argmin(lines)), int(np.argmin(lines[::-1]))


def _pair(a: int, b: int) -> bool:
    """Whether two runs at both ends of an axis are a picture's bars."""
    return a >= MIN_BAR and b >= MIN_BAR and abs(a - b) <= NEAR


def _dark(img: np.ndarray) -> np.ndarray:
    """Black pixels: every channel below BLACK_MAX (BGR or BGRA, the alpha left out)."""
    return np.maximum(np.maximum(img[..., 0], img[..., 1]), img[..., 2]) < BLACK_MAX


def _middle(n: int) -> slice:
    """The middle part of a line of n px: CORNER of it left out at each end."""
    m = int(n * CORNER)
    return slice(m, n - m)


def measure(img: np.ndarray) -> Bars:
    """The black bars around the game's picture in a capture of the client (BGR or BGRA);
    NO_BARS when there are none, or when they could be a dark screen's: bars on both axes (a
    loading screen's logo), or on one end only, or unequal, a picture whose first line inside
    a bar is mostly black, a picture's shape no game window has."""
    h, w = img.shape[:2]
    if h == 0 or w == 0:
        return NO_BARS
    dark = _dark(img)
    top, bottom = _ends(dark[:, _middle(w)].mean(axis=1) >= LINE_DARK)
    left, right = _ends(dark[_middle(h)].mean(axis=0) >= LINE_DARK)
    rows, cols = _pair(top, bottom), _pair(left, right)
    if rows == cols:
        return NO_BARS
    if rows:
        bars = (top, bottom, 0, 0)
        edges = (dark[top], dark[h - 1 - bottom])
    else:
        bars = (0, 0, left, right)
        edges = (dark[:, left], dark[:, w - 1 - right])
    if any(1.0 - float(e.mean()) < EDGE_CONTENT for e in edges):
        return NO_BARS  # a game picture fills its edge lines (the HUD, the map, a view)
    pw, ph = w - bars[2] - bars[3], h - bars[0] - bars[1]
    if not ASPECT[0] <= pw / ph <= ASPECT[1]:
        return NO_BARS
    return bars


def gone(img: np.ndarray, bars: Bars) -> bool:
    """Whether the places of `bars` show the game now, each of them mostly not black (in the
    middle part of its lines, as measure() reads them): the bars went (another resolution),
    rather than hidden in part by a window in front (a notification over a corner) or dark
    with the screen."""
    h, w = img.shape[:2]
    top, bottom, left, right = bars
    dark = _dark(img)
    across, down = _middle(w), _middle(h)
    places = [
        dark[:top, across],
        dark[h - bottom :, across],
        dark[down, :left],
        dark[down, w - right :],
    ]
    sizes = (top, bottom, left, right)
    places = [p for p, n in zip(places, sizes, strict=True) if n and p.size]
    return bool(places) and all(1.0 - float(p.mean()) >= GONE for p in places)


def near(a: Bars, b: Bars) -> bool:
    """Whether two readings are the same bars give or take a rounding (a dark first line of
    the picture reads as a bar line)."""
    return any(a) and any(b) and all(abs(x - y) <= NEAR for x, y in zip(a, b, strict=True))


def inside(client: Rect, bars: Bars) -> Rect:
    """The client rect without its bars."""
    top, bottom, left, right = bars
    return Rect(client.x + left, client.y + top, client.w - left - right, client.h - top - bottom)


def describe(bars: Bars) -> str:
    """The bars in words, for the status line and the environment."""
    top, bottom, left, right = bars
    if top or bottom:
        return f"{top} px at the top and {bottom} px at the bottom"
    return f"{left} px on the left and {right} px on the right"


class Letterbox:
    """The bars of the game's window: measured while the game is in front, kept for the
    window's geometry and measured again at a read TTL s or more after (in front). A reading
    that differs from what is kept is read again SETTLE s later, on a second capture, which
    decides. Bars kept are not dropped for a reading without them while one of their places
    stays black (gone()), nor changed for one a rounding away (near()); other bars replace
    them."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._key: tuple | None = None  # (handle, outer, client) of the geometry kept
        self._bars = NO_BARS
        self._until = 0.0  # monotonic time the reading is kept until

    def _read(self, c: Rect, grab: Callable[[Rect], np.ndarray], kept: Bars | None):
        """The bars on a capture of the client, the ones kept when the capture does not show
        them gone or shows them a rounding away; None when the capture failed."""
        try:
            img = grab(c)
        except Exception:
            log.debug("letterbox: capture failed", exc_info=True)
            return None
        if img is None or img.shape[:2] != (c.h, c.w):
            return None
        bars = measure(img)
        if kept is None or not any(kept):
            return bars
        return kept if near(bars, kept) or (not any(bars) and not gone(img, kept)) else bars

    def fit(
        self,
        win: WindowInfo,
        grab: Callable[[Rect], np.ndarray],
        in_front: Callable[[], bool],
        now: Callable[[], float] = time.monotonic,
        pause: Callable[[float], None] = time.sleep,
    ) -> WindowInfo:
        """`win` with its bars taken out of its client and noted in `bars`; `win` itself for a
        window with a frame or a minimised one, and while a geometry never measured cannot
        be (the game not in front, the capture failed)."""
        c = win.client
        if c.w <= 0 or c.h <= 0 or win.outer != c:
            return win
        key = (win.handle, win.outer, c)
        with self._lock:
            known = key == self._key
            kept = self._bars if known else None
            if (not known or now() >= self._until) and in_front():
                bars = self._read(c, grab, kept)
                if bars is not None and bars != kept:
                    pause(SETTLE)  # the first capture may be of the window in front before
                    bars = self._read(c, grab, kept) if in_front() else None
                if bars is not None:
                    if bars != (kept if known else NO_BARS):
                        log.info("letterbox: bars %s inside client %s", bars, c)
                    self._key, self._bars, self._until = key, bars, now() + TTL
                    known = True
            bars = self._bars if known else NO_BARS
        if not any(bars):
            return win
        return replace(win, client=inside(c, bars), bars=bars)
