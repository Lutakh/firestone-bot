"""Close X buttons read by their look on a capture of the whole client (2026-12-09).

A game update (about December 5-8, 2026) changed how the Arena of Kings closes: a click beside
its panel used to close it, now only its X does. The arena is a centred panel whose X follows
the 16:9 canvas (canvas px (1859, 120)), while BIG_CLOSE clicks the window's top-right corner,
where the X of a full-screen view (the town, the guild) stays: the bot stayed on the arena
after its battles, its main-menu check gave up, and the next steps ran blind ("missclicks
constantly in the upper right corner above the actual closing X", players on Steam and Epic,
2026-12-09). The new mailbox is such a panel too (its X at canvas px (1873, 51)).

An X is an orange ring (DIALOG_RING 0xFF6109; a lighter top on some screens) around a cream
cross (DIALOG_X_CROSS 0xFFF9CE). Measured on 604 captures of 2026-09..12, 9 client sizes from
960x505 to 1920x1080: the ring is 72 canvas px wide (64..68 px at a canvas scale of 0.934, 48
at 0.667, 32 at 0.468), its top lost to the lighter shade on some screens (68 x 44), the cross
36 x 36 at 0.934 (0.53..0.56 of the ring's width) in its middle. Look-alikes turned down by the
rules below, all on the world map and the events screen: map art (a ship's wheel, a volcano:
cream wider than the ring, or an orange shape 2.4 to 3 times as long as wide), event cards
(cream wider than the ring), orange reward tiles (a speck of cream in a 92 px ring). An X
dimmed under a popup does not read (its ring is too dark): the popup goes first, by its own X
or button.

Checked live on the owner's client (Epic, 2026-12-09) at 1920x1009 and resized to 1280x720,
1400x1009, 1600x1000 and 1920x800: the mailbox, the arena and the town closed by the X found
here at every size.
"""

from __future__ import annotations

import numpy as np

from firestone_bot.vision.blobs import Blob, mask_blobs
from firestone_bot.vision.mission_popup import Box, cross_mask, ring_mask
from firestone_bot.vision.viewport import CANVAS_H, CANVAS_W, canvas_scale

RING = 72  # canvas px, the ring's width
RING_W = (0.75, 1.35)  # the ring's width, of RING (0.95..1.04 measured)
RING_H = (0.55, 1.25)  # the ring's height, of its width (its top can be lost to the shade)
CROSS = (0.4, 0.7)  # the cross's width and height, of the ring's width
CROSS_SQUARE = (0.75, 1.33)  # the cross's height, of its width (the mail icon: 0.65)
CROSS_OFF = 0.15  # the cross's centre off the ring's, of its width (horizontally)
# Where big_close looks: the canvas's top-right part, out to the window's corner, in canvas
# shares. The arena's X is at (0.968, 0.111) of the canvas, the mailbox's at (0.976, 0.047),
# the tavern's beer page's at (0.85, 0.25); a full-screen view's X sits in the window's
# corner, right of the canvas on a client wider than 16:9 and above it on a taller one.
TOP_RIGHT = (0.62, 0.30)


def canvas_origin(w: int, h: int) -> tuple[float, float, float]:
    """(x0, y0, s): the 16:9 canvas's top-left corner in a w x h client and its scale."""
    s = canvas_scale(w, h)
    return (w - CANVAS_W * s) / 2, (h - CANVAS_H * s) / 2, s


def find_all(img: np.ndarray, area: tuple[int, int, int, int] | None = None) -> list[Box]:
    """The close X's of a client capture (BGR), as the boxes of their crosses in client px
    (the X's centre is the cross's), top to bottom. `area`: client px (x1, y1, x2, y2)."""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = area or (0, 0, w, h)
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return []
    crop = img[y1:y2, x1:x2, :3]
    ring_px = RING * canvas_scale(w, h)
    rings = [Blob(*b) for b in mask_blobs(ring_mask(crop), max(2, round(ring_px / 18)))]
    crosses = [Blob(*b) for b in mask_blobs(cross_mask(crop), max(1, round(ring_px / 36)))]
    out = []
    for r in rings:
        if not RING_W[0] * ring_px <= r.w <= RING_W[1] * ring_px:
            continue
        if not RING_H[0] * r.w <= r.h <= RING_H[1] * r.w:
            continue
        fits = [c for c in crosses if _cross_of(c, r)]
        if fits:
            c = max(fits, key=lambda b: b.pixels)
            out.append(Box(x1 + c.x1, y1 + c.y1, x1 + c.x2, y1 + c.y2))
    return sorted(out, key=lambda b: (b.y1, b.x1))


def _cross_of(c: Blob, r: Blob) -> bool:
    """Whether the cream blob `c` can be the cross of the ring `r`: in its middle, of a
    cross's size and shape. A cream panel around the X (the arena's buy popup) is a blob of
    its own whose centre can fall in the ring too."""
    return (
        r.x1 <= c.cx <= r.x2
        and r.y1 <= c.cy <= r.y2
        and abs(c.cx - r.cx) <= CROSS_OFF * r.w
        and CROSS[0] * r.w <= c.w <= CROSS[1] * r.w
        and CROSS[0] * r.w <= c.h <= CROSS[1] * r.w
        and CROSS_SQUARE[0] * c.w <= c.h <= CROSS_SQUARE[1] * c.w
    )


def top_right_area(w: int, h: int) -> tuple[int, int, int, int]:
    """Client px of the area big_close reads (TOP_RIGHT)."""
    x0, y0, s = canvas_origin(w, h)
    return round(x0 + TOP_RIGHT[0] * CANVAS_W * s), 0, w, round(y0 + TOP_RIGHT[1] * CANVAS_H * s)


def top_right(img: np.ndarray) -> Box | None:
    """The X of the view or big panel on screen: the one in the top-right area nearest the
    client's top-right corner (the corner's own X wins over a dialog's below it)."""
    h, w = img.shape[:2]
    found = find_all(img, top_right_area(w, h))
    if not found:
        return None
    return min(found, key=lambda b: (w - b.cx) + b.cy)


def find_top_right(g) -> tuple[int, int] | None:
    """top_right() on a fresh capture of the game's client, as a screen point."""
    img, client = g.client_image()
    x = top_right(img)
    return None if x is None else (client.x + x.cx, client.y + x.cy)
