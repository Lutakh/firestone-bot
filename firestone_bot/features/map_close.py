"""Port of Functions/subFunctions/MapClose.ahk: close a world-map mission popup; and the
popup reads that map_start and map_redeem share.

MapClose.ahk tapped a fixed point beside the popup (MAP_POPUP_CLOSE, through the thirds
rule): nothing checked that the popup went, and it was tapped whether a popup showed or not.
The popup is now read by its look (vision/mission_popup.py), closed by its own X or, without
one (the Mission Rewards dialog has none), by a tap beside the panel found, and the next
reads must show it gone. A popup that stays stops the map section: a map click through it
could land on its paid buttons or its Cancel, drawn over the middle of the map (several of
the fallback's fixed mission points do at 1920x1009, audit 2026-10-30).

The reader only knows the looks it was measured on. A popup it cannot see (another
interface style, a game update, a colour shift past its margins) must not be clicked
through either: the old blind close tap guarded against that (2026-10-22). So the centre of
the client, where every mission popup draws, is also compared before and after each click
on the map (look / changed): a change with no popup read is something open that the bot
does not know, closed beside where any popup draws and checked gone the same way, never
clicked through (review of 2026-10-31).

That tap beside lands on the map only while the map shows there. A click that opened a view
over the whole client (the shop: "it ends up in the shop ... stays in the shop for a few
seconds, closes it, and restarts its cycle", a player, 2026-12-15) took both close taps on the
view itself (a deal card's title on the shop's Daily deals, where a price button stands 270 px
lower), then the map section stopped and the runner's recovery closed it 12 to 22 s later. So
the look also keeps a strip of blocks around the tap beside (covered): a strip that no longer
shows the map's pattern is a view over it, closed by its own X read by its look (the shop's
sits where the map's does), never tapped blind; with no X read nothing is tapped and the map
section stops. A view changes the centre too (over_map): a strip that changed alone is no view
(a desktop notification slid over the client's bottom-right corner, where the map's own X
would have been tapped: review of 2026-12-15), the strip's bottom quarter, where those
notifications sit, is left out, and its top rows must change too (a stack of them, or one at
125 % and up on a small window, reaches them only 0.56..0.6 of the client's height tall; one
that does, or one at the top right of a small window at 150 % and up, is waited out before a
view is taken: map_start). A popup that dims the screen (the Squad popup) keeps the strip's
pattern, only darker, and is closed beside it as before; on a strip of open sea (no pattern)
it reads as a view, closed by its own X, its spot held: it opens from a click within the
squads counter's reach. Under a notification over the strip (from about 235 px at the bottom
right, 76..200 px at the top right, at 1920x1009) it reads as a view too, its spot held: closed
by its own X when the notification outlasts map_start's wait for one (one at the top right at
175 % hides that X: the map section stops), beside it once the notification has gone.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np

from firestone_bot.game import Game
from firestone_bot.vision import close_x, gems, mission_popup
from firestone_bot.vision.mission_popup import NONE, UNKNOWN, Popup
from firestone_bot.vision.viewport import CANVAS_W, canvas_scale

READ_PAIRS = 4  # reads after the first before a popup still moving is taken as unknown
GONE_POLLS = 12  # reads GONE_POLL_MS apart: about 3 s for a popup to go
GONE_POLL_MS = 250
CLOSE_TRIES = 2
CLOSE_TAP_MS = 500  # after a close tap: the screen-change wait (fast timing) or the sleep
STUCK_LINE = (
    "Map: a mission popup stays open (two close taps, or nowhere safe to tap); map section stopped"
)
UNREAD = "unread"  # read_after: the centre changed and no mission popup is read
# The centre's look: block means of the client's centre column band, LOOK_HALF_W of the
# canvas width each side of its middle (a popup is NOMINAL_W = 0.61 of it wide, centred,
# whatever the client's shape), LOOK_GRID blocks (rows over the client's height, columns
# over the band). The band changed when LOOK_CHANGED of its blocks moved by more than
# LOOK_LEVELS: a mission popup changes most of the rows it covers (a third of the band at
# least), the idle-squads banner or a timer a block or two.
LOOK_HALF_W = 0.2
LOOK_TOP = 0.08  # the top strip left out: a Linux overlay may sit there (gui/overlay.py)
LOOK_GRID = (24, 12)
LOOK_LEVELS = 40
LOOK_CHANGED = 0.12
UNREAD_DIAGNOSTIC = "mission-popup-unread.png"
# The strip around the tap beside (beside(): 0.3355 of the canvas width right of the middle),
# STRIP canvas widths right of the middle (a popup's X ring ends at 0.316), over the band's
# rows, in STRIP_COLS columns: kept after the band's columns in the look. It is covered when
# COVER_MOVED of its blocks moved by more than LOOK_LEVELS, COVER_TOP_MOVED of them in its top
# COVER_TOP rows, and its pattern (the blocks' brightness) no longer follows the one before
# (correlation under COVER_CORR); a strip of about one colour before or after (under
# COVER_FLAT levels between its blocks: open sea, a black screen) has no pattern to follow: it
# is covered when a pattern shows where it was of one colour (COVER_FLAT_VIEW levels between
# its blocks, also in the top rows when they did not move) or when COVER_FLAT_MOVED of it
# moved (a screen of one colour). Against flat strips of 40 to 140 levels, the moved share
# alone missed up to 12 of the 15 views (11 at the tests' levels, moved 0.17..0.48), the
# scrolled shop and the battle pass among them (review of 2026-12-15: report G8N62Y's strip of
# sea is flat); views with less of a pattern than COVER_FLAT_VIEW (the tavern's two, 0 and
# 5.9) move most of it.
# Measured on the 181 real captures of 1920x1009 (and G8N62Y's 1920x1017 maps) against 16 maps
# (the owner's 10, one dragged, and G8N62Y's 6; 2026-12-15): the 144 views (11 pages of the
# shop, the token and Rift shops, the battle pass, the merchants, the main screens and others)
# moved 0.22..1.00 of the rows counted and 7 of the top rows' 27 blocks at least, with a
# correlation of 0.76 at most (0.64 against the maps in place; over all the rows 0.54); no
# map covers another; the Squad popup, which dims the screen, moved 0.43 with 1.00 against the
# map it opened on; mission popups 0.00 against theirs, and on the bench at every shape. The
# owner's maps' strips vary by 7 to 9 levels over these rows, G8N62Y's sea by 2.3.
# Only the strip's upper COVER_ROWS rows count: a desktop notification over a maximised client
# (a Windows 11 toast, 364 px wide, 12 px from the corner; KDE's too) reached the strip from
# 130 px tall at 1920x1009 (90 at 1280x720), moving 0.17 of it with a correlation of 0.19..0.58
# while the centre kept still; left out, it needs 320 px (the Squad popup's dim with 230 px of
# it counted would read 0.59). A stack of them, or one at 125 % and up on a small window,
# still reached those rows, not the top ones: those need 0.58..0.6 of the client's height at
# 100 % (585..605 px at 1920x1009, 400..430 at 1366x697 and 1280x720, 440..460 at 1366x768;
# the lower figure for a light notification), 0.56..0.59 at 150..175 %, where the 181
# captures read the same (reviews of 2026-12-15).
STRIP = (0.325, 0.385)
STRIP_COLS = 3
COVER_ROWS = 18
COVER_TOP = 9
COVER_TOP_MOVED = 3
COVER_MOVED = 0.15
COVER_CORR = 0.8
COVER_FLAT = 3.0
COVER_FLAT_VIEW = 6.0
COVER_FLAT_MOVED = 0.5
COVERED = "covered"  # read_after: a view over the whole client, the strip covered too
VIEW_DIAGNOSTIC = "mission-other-screen.png"
VIEW_STUCK_LINE = (
    "Map: the other screen stays open (no X read, or it did not close); map section stopped"
)


class Watch:
    """The centre's look of the map with nothing open on it, kept from one map click to the
    next: a screen that differs from it before the next click shows something left open (a
    popup that opened late, after the reads of its own click). None after the map moved (a
    drag, an alignment): nothing to compare with."""

    def __init__(self) -> None:
        self.ref: np.ndarray | None = None
        # the map click `ref` was taken for (Game.now) and what it came to: a north-edge
        # point's drag (the fixed points of map_start's fallback) waits for that click's late
        # popup only when it showed nothing, and only until LATE_MS after it (unset when the
        # ref is the list tap's)
        self.clicked: float | None = None
        self.outcome: str | None = None
        # what holds that click's point when what it left open late is another screen
        # (map_start's on_other; None when the click came to something, or with no click)
        self.on_other: Callable[[str], str] | None = None
        # the last tap on the mission list when it showed nothing (Game.now when the tap
        # returned, its settle included): map_redeem waits until LATE_MS after it for a popup
        # it opens late, before its blind taps (the paid reset's confirm) and the visit's end
        self.listed: float | None = None


def look_of(img: np.ndarray) -> np.ndarray | None:
    """The centre's look of a capture of the client (see LOOK_*), the strip's blocks (see
    STRIP) after the band's columns."""
    h, w = img.shape[:2]
    cw = CANVAS_W * canvas_scale(w, h)
    half = LOOK_HALF_W * cw
    x1, x2 = max(0, round(w / 2 - half)), min(w, round(w / 2 + half))
    sx1, sx2 = min(w, round(w / 2 + STRIP[0] * cw)), min(w, round(w / 2 + STRIP[1] * cw))
    y0 = round(LOOK_TOP * h)
    rows, cols = LOOK_GRID
    bh, bw, sw = (h - y0) // rows, (x2 - x1) // cols, (sx2 - sx1) // STRIP_COLS
    if bh == 0 or bw == 0 or sw == 0:
        return None
    band = img[y0 : y0 + bh * rows, x1 : x1 + bw * cols, :3]
    strip = img[y0 : y0 + bh * rows, sx1 : sx1 + sw * STRIP_COLS, :3]
    return np.concatenate(
        [
            band.reshape(rows, bh, cols, bw, 3).mean(axis=(1, 3), dtype=np.float32),
            strip.reshape(rows, bh, STRIP_COLS, sw, 3).mean(axis=(1, 3), dtype=np.float32),
        ],
        axis=1,
    )


def look(g: Game) -> np.ndarray | None:
    """The centre's look now."""
    img, _client = g.client_image()
    return look_of(img)


def changed(before: np.ndarray | None, now: np.ndarray | None) -> bool:
    """The centre's look moved from `before` to `now` (False when either is missing)."""
    if before is None or now is None or before.shape != now.shape:
        return False
    cols = LOOK_GRID[1]
    diff = np.abs(now[:, :cols] - before[:, :cols]).mean(axis=2)
    return bool((diff > LOOK_LEVELS).mean() >= LOOK_CHANGED)


def covered(before: np.ndarray | None, now: np.ndarray | None) -> bool:
    """The strip around the tap beside no longer shows what it showed in `before` (the map):
    a view over the whole client, not a popup on the map. A popup that dims the screen moves
    the strip's blocks but keeps their pattern. False when either look is missing."""
    if before is None or now is None or before.shape != now.shape:
        return False
    cols = LOOK_GRID[1]
    a, b = before[:COVER_ROWS, cols:], now[:COVER_ROWS, cols:]
    moves = np.abs(b - a).mean(axis=2) > LOOK_LEVELS
    moved = float(moves.mean())
    if moved < COVER_MOVED:
        return False
    la, lb = a.mean(axis=2), b.mean(axis=2)
    if moves[:COVER_TOP].sum() < COVER_TOP_MOVED and not (
        la[:COVER_TOP].std() < COVER_FLAT and lb[:COVER_TOP].std() >= COVER_FLAT_VIEW
    ):
        return False  # the top rows still show the map: a notification over the bottom corner
    la, lb = la.ravel(), lb.ravel()
    if la.std() < COVER_FLAT or lb.std() < COVER_FLAT:
        # no pattern to follow: a pattern where the strip was of one colour, or most of it moved
        return (la.std() < COVER_FLAT and lb.std() >= COVER_FLAT_VIEW) or moved >= COVER_FLAT_MOVED
    return float(np.corrcoef(la, lb)[0, 1]) < COVER_CORR


def over_map(before: np.ndarray | None, strip: np.ndarray | None, now: np.ndarray | None) -> bool:
    """A view over the map: the strip covered since `strip` (a look whose strip showed the
    map) and, with `before` (the centre's look of the map before the click), the centre
    changed too (every view measured moved 0.33 of the band at least: a notification over the
    client's corner moves the strip alone)."""
    return covered(strip, now) and (before is None or changed(before, now))


def _map_back(g: Game, before: np.ndarray | None, strip: np.ndarray | None) -> bool:
    """The centre looks as in `before` and no view covers the map since `strip` (each when
    given)."""
    if before is None and strip is None:
        return True
    now = look(g)
    return not changed(before, now) and not over_map(before, strip, now)


def read_popup(g: Game) -> Popup:
    """The mission popup on screen, read until two reads CONFIRM_MS apart agree: a popup
    scaling in reads smaller and its boxes move. A gem seen in any of the reads counts, as
    in gems.shows_gem (a gem drawn late is never taken for free). Reads that never agree
    and saw a panel are an unknown popup, whatever the last one read."""
    reads = [mission_popup.read_game(g)]
    for _ in range(READ_PAIRS):
        g.sleep(gems.CONFIRM_MS)
        reads.append(mission_popup.read_game(g))
        if reads[-1].same_as(reads[-2]):
            return replace(
                reads[-1],
                green_gem=any(r.green_gem for r in reads),
                orange_gem=any(r.orange_gem for r in reads),
                orange_label=any(r.orange_label for r in reads),
                okay_row_gem=any(r.okay_row_gem for r in reads),
                gem=any(r.gem for r in reads),
            )
    seen = [r for r in reads if r.kind != NONE]
    if not seen:
        return reads[-1]
    return replace(
        seen[-1],
        kind=UNKNOWN,
        green_gem=any(r.green_gem for r in reads),
        orange_gem=any(r.orange_gem for r in reads),
        orange_label=any(r.orange_label for r in reads),
        okay_row_gem=any(r.okay_row_gem for r in reads),
        gem=any(r.gem for r in reads),
    )


def read_after(g: Game, before: np.ndarray | None) -> Popup:
    """What a click on the map opened (`before`: the centre's look just before it): the
    popup, read until two reads agree; kind NONE when nothing shows and the centre looks as
    before; kind COVERED when no mission popup is read and a view covers the map (close it
    with close_view, by its own X); kind UNREAD when the centre changed but no mission popup
    is read (close it with close_unread, never click through it)."""
    img, client = g.client_image()
    p = mission_popup.read(img, (client.x, client.y))
    if p.kind == NONE:
        now = look_of(img)
        if before is None or not (changed(before, now) or covered(before, now)):
            return p
        g.wait_still()  # something is drawing: a popup scaling in late, or a look not known
    p = read_popup(g)
    if p.kind == NONE and before is not None:
        now = look(g)
        if over_map(before, before, now):
            return replace(p, kind=COVERED)
        if changed(before, now):
            return replace(p, kind=UNREAD)
    return p


def wait_gone(
    g: Game,
    polls: int = GONE_POLLS,
    before: np.ndarray | None = None,
    strip: np.ndarray | None = None,
) -> tuple[bool, Popup]:
    """Reads until no panel shows twice in a row and, with `before` (the centre's look
    before the click that opened it), the centre looks as it did, and with `strip` (a look
    whose strip shows the map: `before` when not given), no view covers the map; at most
    `polls` reads GONE_POLL_MS apart, the last one confirmed too (a popup that went at the
    last read was taken for one that stays before 2026-12-15). (gone, the last read)."""
    ref = strip if strip is not None else before
    p = mission_popup.read_game(g)
    for i in range(polls + 1):
        if p.kind == NONE:
            g.sleep(gems.CONFIRM_MS)
            p = mission_popup.read_game(g)
            if p.kind == NONE and _map_back(g, before, ref):
                return True, p
        if i == polls:
            break
        g.sleep(GONE_POLL_MS)
        p = mission_popup.read_game(g)
    return False, p


def beside(g: Game) -> tuple[int, int]:
    """A screen point right of where any mission popup draws, at the client's middle height:
    a tap there closes a popup the reader cannot see (the tap beside the panel that closes
    the popups at 1920x1009), and lands on the map, left of its right-hand buttons."""
    c = g._viewport().client
    cw = CANVAS_W * canvas_scale(c.w, c.h)
    dx = (0.5 + mission_popup.OUTSIDE) * mission_popup.NOMINAL_W * cw
    return round(c.x + c.w / 2 + dx), round(c.y + c.h / 2)


def _view_x(g: Game) -> tuple[int, int] | None:
    """The X of a view over the whole client, read by its look in the top-right area (the
    shop's sits where the map's own X does); None when none is read, and on the new style's
    main screen (the map itself gone; its settings gear sits there): nothing is tapped blind
    on a view."""
    if g.style == "new":
        from firestone_bot.vision import layouts

        if layouts.on_new_main_screen(g):
            return None
    return close_x.find_top_right(g)


def _close_point(
    g: Game,
    p: Popup,
    attempt: int,
    before: np.ndarray | None = None,
    strip: np.ndarray | None = None,
) -> tuple[int, int] | None:
    """Where to tap to close `p`: its X first; on a view that covers the map (over_map:
    `before`, the centre's look of the map; `strip`, a look whose strip showed it), the view's
    own X or nowhere; then beside its panel (inside the client), or beside where any popup
    draws when none is read."""
    if p.close is not None and not attempt:
        return p.close.cx, p.close.cy
    if over_map(before, strip, look(g)):
        return _view_x(g)
    if p.panel is not None:
        return p.outside()
    return beside(g)


def map_close(
    g: Game,
    p: Popup | None = None,
    stuck_line: str = STUCK_LINE,
    stuck_diagnostic: str = "mission-popup-stuck.png",
    before: np.ndarray | None = None,
    strip: np.ndarray | None = None,
) -> bool:
    """Close the mission popup that shows (`p`: as just read; `before`: the centre's look
    before the click that opened it, which must come back; `strip`: a look whose strip shows
    the map, `before` when not given): its X, or a tap beside the panel (without an X, and at
    the second try: a tap outside closed the popups at 1920x1009, the owner's logs
    2026-10-30); a view over the map, by its own X only; True once the reads show no panel
    (or none showed). One that stays after CLOSE_TRIES taps, or with nowhere safe to tap, is
    said and captured, and False: the caller clicks nothing more."""
    ref = strip if strip is not None else before
    if p is None:
        p = mission_popup.read_game(g)
    if p.kind == NONE and _map_back(g, before, ref):
        return True
    for attempt in range(CLOSE_TRIES):
        point = _close_point(g, p, attempt, before, ref)
        if point is None:
            break  # no X, and beside the panel is off the client or a view: nothing safe to tap
        g.focus()
        g.tap_screen(*point, CLOSE_TAP_MS)
        gone, p = wait_gone(g, before=before, strip=ref)
        if gone:
            return True
    g.status(stuck_line)
    g.save_diagnostic(stuck_diagnostic)
    return False


def close_unread(g: Game, before: np.ndarray | None, what: str) -> bool:
    """`what` changed the centre of the screen but no mission popup is read (`before`: its
    look before): something open that the bot does not know, captured once a run and closed
    beside where any popup draws, until the centre looks as before. False when it stays."""
    g.status(f"Map: {what} opened something the bot cannot read; closing it")
    diagnostic_once(g, UNREAD_DIAGNOSTIC)
    return map_close(
        g,
        replace(Popup(), kind=UNREAD),
        "Map: what opened stays open (two close taps, or nowhere safe to tap); map section stopped",
        before=before,
    )


def close_view(
    g: Game,
    before: np.ndarray | None,
    what: str,
    strip: np.ndarray | None = None,
    diagnostic: str = VIEW_DIAGNOSTIC,
) -> bool:
    """`what` opened a view over the whole client (read_after's COVERED; `before`: the
    centre's look before it, `strip`: a look whose strip shows the map, `before` when not
    given): captured once a run (`diagnostic`) and, while it covers the strip, closed by its
    own X read by its look, never tapped elsewhere; beside, like a popup, once the strip
    shows the map again (the Squad popup's dim, a notification over it gone during
    map_start's wait). False when no X is read or it stays (the map section stops)."""
    g.status(f"Map: {what} opened another screen; closing it")
    diagnostic_once(g, diagnostic)
    return map_close(g, replace(Popup(), kind=COVERED), VIEW_STUCK_LINE, before=before, strip=strip)


def map_clear(g: Game, watch: Watch | None = None) -> bool:
    """Before a map click or a search of the map: no mission popup left open, or it is closed
    first; with a `watch`, a centre that changed since the last map click with no popup read
    is closed as something unknown, or by its X when it covers the map. False when it stays
    (the map section stops)."""
    ref = watch.ref if watch is not None else None
    p = read_after(g, ref)
    if p.kind == NONE:
        return True
    if p.kind == COVERED:
        return close_view(g, ref, "something since the last map click")
    if p.kind == UNREAD:
        return close_unread(g, ref, "something since the last map click")
    g.status(f"Map: a mission popup ({p.kind}) is open before a map click, closing it")
    return map_close(g, p, before=ref)


def diagnostic_once(g: Game, name: str) -> None:
    """One capture of a kind a run: the popups of today's interface, at the players' shapes."""
    key = f"map_diag:{name}"
    if not g.vars.get(key):
        g.vars[key] = 1
        g.save_diagnostic(name)
