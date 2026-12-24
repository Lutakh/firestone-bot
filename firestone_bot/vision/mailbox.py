"""The mailbox of the December 2026 game update, read by its look on a client capture.

A game update (about December 5-8, 2026) replaced the mailbox: one panel across the canvas, the
mails listed on its left (the ones with something to claim first, marked "!"), the selected one
shown on the right with its rewards, a Claim button and a bin. "Claim all" and the old bin are
gone, and the bot's fixed points missed the new panel: "Expected screen (mail_close_x) did not
appear after the click", mail neither claimed nor deleted (players on Steam and Epic,
2026-12-09).

Measured on the owner's client (Epic, 2026-12-09) at 1920x1009 and resized to 1280x720,
1400x1009, 1600x1000 and 1920x800: the panel is centred on the 16:9 canvas at every client
shape. Canvas px (1920 x 1080):
- the panel 18..1902 x 16..1060, its X (1873, 51) over a steel blue title bar (64,104,152)
  (the arena's X is lower, (1859, 120), the town's in the window's corner: at 1920x1009 it
  falls at canvas (1909, 58), so the bar tells the mailbox);
- the list: items 61..548 wide, the first centred at y 203, then every 152; the selected item
  light orange (a gradient, (255,219,129) at its top to (247,185,88)), the others blue
  (8,128,248), each with a yellow "!" (248,192..207,72..87) at x ~525, 16..50 below the item's
  top, while rewards wait in it (gone once claimed; an event's notice has none);
- the selected mail: a green Claim (8,160,8) 1299..1600 x 907..982, grey (120..184) once
  claimed, none on a mail without rewards (an event's notice); a red bin (232,80,72) about 64
  across, centred (1790, 942). The bin deletes the selected mail at once, claimed or not, and
  selects the next one;
- Claim opens "Here are your rewards!" over the dimmed mailbox (its X dimmed too), its green
  OK 1046..1324 x 682..757.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from firestone_bot.vision import close_x, gems
from firestone_bot.vision.blobs import mask_blobs
from firestone_bot.vision.mission_popup import Box, green_mask, grey_mask, red_mask

# Search areas, canvas px (x1, y1, x2, y2)
X_AREA = (1820, 0, 1920, 100)  # the panel's X, centred (1873, 51)
# The title bar right of "Mailbox". Its left part (150..600) lies under the activity overlay
# where the overlay shows in the captures (gui/overlay.py: older Windows 10, a macOS
# fallback, the top-left strip of the client; review, 2026-12-09); the right part alone gave
# the same verdict as both over 573 local captures. Its steel blue fills it (1.0 on the 12
# mailbox captures of 2026-12-09, every size); elsewhere at most 0.606 (the main screen's sky
# at 1400x1009) and 0.571 for the character window's tabs, whose X is where the mailbox's
# is (0.643 with their labels' text gone, as a shorter label in another language).
TITLE_AREA = (1300, 25, 1750, 70)
TITLE_SHARE = 0.85  # of the title area in its steel blue
CLAIM_AREA = (1150, 875, 1700, 1015)
BIN_AREA = (1690, 875, 1885, 1015)
OK_AREA = (560, 380, 1700, 885)  # the rewards popup's OK; the mailbox's Claim lies below
MARK_AREA = (470, 110, 575, 1055)  # the "!" of the listed mails
ITEM_X = 300  # a list item's middle, canvas px (where a click selects it)
ITEM_BACK = (400, 460)  # canvas x range left of the "!": the item's own colour
# Sizes, canvas px: (min w, max w, min h, max h)
CLAIM_SIZE = (200, 400, 50, 100)  # 301 x 75
OK_SIZE = (230, 330, 55, 95)  # 278 x 75; the arena's Fight buttons are 197 wide
BIN_SIZE = (40, 95, 40, 95)  # 64
MARK_SIZE = (5, 40, 20, 75)  # the "!"'s bar, 15 x 43
CELL = 4  # canvas px of the blob cells
SOLID = 0.45  # a button's box is this full of its colour at least (its label aside)
ITEM_BLUE = 0.5  # share of blue left of a "!": a listed mail other than the selected one
ITEM_SELECTED = 0.4  # share of light orange left of a "!": the selected mail (1.0)
# The selected mail's item in view whole, so its "!" (16..50 canvas px below the item's top)
# can be read: rows of ITEM_BACK at least SELECTED_ROW light orange, over SELECTED_H canvas
# px with gaps of a title's line (SELECTED_GAP) at most. A whole item: 117 (137..254 for the
# first one, a notice's long title cutting 16 of them), at every size of 2026-12-09. Not
# whole: the list scrolled, or the activity overlay over its top where the overlay shows in
# the captures (review, 2026-12-09)
SELECTED_ROW = 0.5
SELECTED_H = 105
SELECTED_GAP = 30
LOOK_AREA = (61, 120, 1900, 1040)  # look(): the list and the selected mail
LOOK_CELL = 12  # canvas px of look()'s cells
LIST_AREA = (61, 120, 560, 1040)  # look(): the list alone, finer (its dates)
LIST_CELL = 4


@dataclass(frozen=True)
class Mailbox:
    """One read, screen px."""

    open: bool = False  # the mailbox's title bar and X, lit (a popup over it dims them)
    claim: Box | None = None  # the selected mail's green Claim
    claimed: bool = False  # a grey Claim: the selected mail's rewards were taken
    bin: Box | None = None  # the red bin (deletes the selected mail)
    ok: Box | None = None  # the rewards popup's green OK
    marks: tuple[Box, ...] = ()  # "!" of listed mails other than the selected one, top first
    close: Box | None = None  # the mailbox's X (its cross)
    waiting: bool = False  # the selected mail's own "!": its rewards are still to claim
    selected: bool = False  # the selected mail's item in view whole: its "!" would show

    def item(self, mark: Box, client: Box) -> tuple[int, int]:
        """Where a click selects the listed mail of `mark` (screen px)."""
        x0, _y0, s = close_x.canvas_origin(client.w, client.h)
        return round(client.x1 + x0 + ITEM_X * s), mark.cy


def _canvas(w: int, h: int, area: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    x0, y0, s = close_x.canvas_origin(w, h)
    x1, y1, x2, y2 = area
    return (
        max(0, round(x0 + x1 * s)),
        max(0, round(y0 + y1 * s)),
        min(w, round(x0 + x2 * s)),
        min(h, round(y0 + y2 * s)),
    )


def _boxes(img, area, mask_fn, size, s, solid=SOLID) -> list[Box]:
    """Boxes of `mask_fn`'s colour in a canvas area, of `size` (canvas px), client px."""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = _canvas(w, h, area)
    if x2 <= x1 or y2 <= y1:
        return []
    mask = mask_fn(img[y1:y2, x1:x2, :3])
    out = []
    for bx1, by1, bx2, by2, _n in mask_blobs(mask, max(1, round(CELL * s))):
        bw, bh = (bx2 - bx1) / s, (by2 - by1) / s
        if not (size[0] <= bw <= size[1] and size[2] <= bh <= size[3]):
            continue
        if solid and mask[by1:by2, bx1:bx2].mean() < solid:
            continue
        out.append(Box(x1 + bx1, y1 + by1, x1 + bx2, y1 + by2))
    return out


def _gem(img: np.ndarray, b: Box) -> bool:
    return gems.gem_share(img[b.y1 : b.y2, b.x1 : b.x2]) > gems.GEM_SHARE_MAX


def _px(img: np.ndarray):
    a = img[..., :3].astype(np.int16)
    return a[..., 2], a[..., 1], a[..., 0]


def mark_mask(img: np.ndarray) -> np.ndarray:
    """The "!" of a listed mail (248,192..207,72..87); not the selected item's light orange
    (240..248,184..208,88..112), whose blue is higher."""
    r, g, b = _px(img)
    return (r >= 225) & (g >= 170) & (g <= 215) & (b >= 40) & (b <= 87) & (r - b >= 150)


def item_blue_mask(img: np.ndarray) -> np.ndarray:
    """A listed mail's blue (8,128,248), not the selected one."""
    r, g, b = _px(img)
    return (b >= 200) & (r <= 70) & (g >= 90) & (g <= 175)


def item_selected_mask(img: np.ndarray) -> np.ndarray:
    """The selected mail's light orange in the list, a gradient from (255,219,129) at the
    item's top to (247,185,88) at its bottom; not the "!" (blue under 88)."""
    r, g, b = _px(img)
    return (r >= 232) & (g >= 178) & (g <= 230) & (b >= 88) & (b <= 140) & (r - b >= 100)


def _selected(img: np.ndarray) -> bool:
    """Whether the selected mail's item shows whole in the list (SELECTED_H)."""
    h, w = img.shape[:2]
    x0, _y0, s = close_x.canvas_origin(w, h)
    bx1 = max(0, round(x0 + ITEM_BACK[0] * s))
    bx2 = min(w, round(x0 + ITEM_BACK[1] * s))
    _x1, y1, _x2, y2 = _canvas(w, h, MARK_AREA)
    if bx2 <= bx1 or y2 <= y1:
        return False
    rows = np.flatnonzero(item_selected_mask(img[y1:y2, bx1:bx2]).mean(axis=1) >= SELECTED_ROW)
    if not rows.size:
        return False
    # runs of light rows, joined over a title's line, the longest one measured
    breaks = np.flatnonzero(np.diff(rows) > max(1, round(SELECTED_GAP * s)))
    starts = np.concatenate(([rows[0]], rows[breaks + 1]))
    ends = np.concatenate((rows[breaks], [rows[-1]]))
    return float((ends - starts + 1).max()) / s >= SELECTED_H


def title_mask(img: np.ndarray) -> np.ndarray:
    """The title bar's steel blue (56..72, 96..112, 136..160); dimmed under a popup it is not."""
    r, g, b = _px(img)
    return (r >= 40) & (r <= 90) & (g >= 82) & (g <= 128) & (b >= 120) & (b <= 180) & (b - r >= 60)


def _title(img: np.ndarray) -> bool:
    h, w = img.shape[:2]
    x1, y1, x2, y2 = _canvas(w, h, TITLE_AREA)
    crop = img[y1:y2, x1:x2]
    return bool(crop.size) and title_mask(crop).mean() >= TITLE_SHARE


def reward_ok(img: np.ndarray) -> Box | None:
    """The green OK of a "Here are your rewards!" pop-up on a client capture (BGR), client px.
    The mails' and the Christmas gifts' have the same one, not at the same place. A green button
    priced in gems is no OK."""
    h, w = img.shape[:2]
    s = close_x.canvas_origin(w, h)[2]
    oks = [b for b in _boxes(img, OK_AREA, green_mask, OK_SIZE, s) if not _gem(img, b)]
    return max(oks, key=lambda b: b.w * b.h) if oks else None


def read(img: np.ndarray, origin: tuple[int, int] = (0, 0)) -> Mailbox:
    """The mailbox on a capture of the whole client (BGR), boxes in screen px (`origin`: the
    client's top-left corner on the screen)."""
    h, w = img.shape[:2]
    _x0, _y0, s = close_x.canvas_origin(w, h)
    xs = close_x.find_all(img, _canvas(w, h, X_AREA)) if _title(img) else []
    close = xs[0] if xs else None
    # a green button priced in gems is no Claim or OK (an offer over the mailbox)
    claims = [b for b in _boxes(img, CLAIM_AREA, green_mask, CLAIM_SIZE, s) if not _gem(img, b)]
    greys = _boxes(img, CLAIM_AREA, grey_mask, CLAIM_SIZE, s)
    bins = _boxes(img, BIN_AREA, red_mask, BIN_SIZE, s, solid=0.3)
    marks = []
    waiting = False
    for m in _boxes(img, MARK_AREA, mark_mask, MARK_SIZE, s, solid=0):
        bx1 = round(_x0 + ITEM_BACK[0] * s)
        bx2 = round(_x0 + ITEM_BACK[1] * s)
        back = img[max(0, m.y1) : m.y2, max(0, bx1) : bx2]
        if not back.size:
            continue
        if item_blue_mask(back).mean() >= ITEM_BLUE:
            marks.append(m)
        elif item_selected_mask(back).mean() >= ITEM_SELECTED:
            # the selected mail keeps its "!" until its rewards are claimed (an event's
            # notice has none): its bin would delete them (2026-12-09)
            waiting = True
    dx, dy = origin

    def moved(b: Box | None) -> Box | None:
        return None if b is None else Box(b.x1 + dx, b.y1 + dy, b.x2 + dx, b.y2 + dy)

    return Mailbox(
        open=close is not None,
        claim=moved(max(claims, key=lambda b: b.w * b.h)) if claims else None,
        claimed=bool(greys) and not claims,
        bin=moved(max(bins, key=lambda b: b.w * b.h)) if bins else None,
        ok=moved(reward_ok(img)) if close is None else None,
        marks=tuple(moved(m) for m in sorted(marks, key=lambda b: b.y1)),
        waiting=waiting and close is not None,
        selected=close is not None and _selected(img),
        close=moved(close),
    )


class Look(NamedTuple):
    """look(): cells of mean BGR."""

    cells: np.ndarray  # the list and the selected mail, LOOK_CELL canvas px, the bin blanked
    items: np.ndarray  # the list alone, LIST_CELL canvas px


def _cells(crop: np.ndarray, n: int) -> np.ndarray:
    gh, gw = crop.shape[0] // n, crop.shape[1] // n
    return crop[: gh * n, : gw * n].reshape(gh, n, gw, n, 3).mean(axis=(1, 3))


def look(img: np.ndarray) -> Look:
    """The mailbox of a client capture (BGR) as cells, the bin's area blanked (the bin sinks
    under its click). After a bin click a deletion shows by its cells moved by more than 25
    levels (captures of 2026-12-09): from one mail to the next 477 of `cells`; between mails
    alike only their dates differ, 11..17 of `cells` and 183..309 of `items` (the whole list
    alike, 854x480 to 3840x2160; review, 2026-12-09); none on a still mailbox a second
    apart."""
    h, w = img.shape[:2]
    _x0, _y0, s = close_x.canvas_origin(w, h)
    x1, y1, x2, y2 = _canvas(w, h, LOOK_AREA)
    crop = img[y1:y2, x1:x2, :3].astype(np.float32)
    bx1, by1, bx2, by2 = _canvas(w, h, BIN_AREA)
    crop[max(0, by1 - y1) : max(0, by2 - y1), max(0, bx1 - x1) : max(0, bx2 - x1)] = 0
    lx1, ly1, lx2, ly2 = _canvas(w, h, LIST_AREA)
    items = img[ly1:ly2, lx1:lx2, :3].astype(np.float32)
    return Look(
        _cells(crop, max(2, round(LOOK_CELL * s))),
        _cells(items, max(1, round(LIST_CELL * s))),
    )


def read_game(g) -> tuple[Mailbox, Box]:
    """read() on a fresh capture of the game's client, and the client (screen px)."""
    img, client = g.client_image()
    c = Box(client.x, client.y, client.x + client.w, client.y + client.h)
    return read(img, (client.x, client.y)), c
