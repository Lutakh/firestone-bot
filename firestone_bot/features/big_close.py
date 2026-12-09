"""Port of Functions/subFunctions/BigClose.ahk: click the big X that closes menus.

The X is read by its look first (vision/close_x.py), BIG_CLOSE is the fallback. Since a game
update of December 2026 the Arena of Kings closes by its X only, and its X follows the 16:9
canvas (as the new mailbox's does) where BIG_CLOSE clicks the window's top-right corner: the
bot stayed on the arena after its battles (players on Steam and Epic, 2026-12-09)."""

from __future__ import annotations

import logging

from firestone_bot.game import Game
from firestone_bot.vision.atlas import BIG_CLOSE

log = logging.getLogger("firestone_bot.big_close")

# An X read this far (in canvas px) from BIG_CLOSE is another button than the corner's: said
# in the status line, so a log tells which X was clicked.
AWAY = 40


def big_close(g: Game) -> None:
    # New adventure style: the settings gear sits where the X of a dialog would be, so a
    # BigClose on the main screen would open Options (keys are ignored while it is up).
    if g.style == "new":
        from firestone_bot.vision import layouts

        if layouts.on_new_main_screen(g):
            g.status("BigClose: already on the main screen, nothing to close")
            return
    from firestone_bot.vision import close_x

    try:
        spot = close_x.find_top_right(g)
    except Exception:  # a capture that failed: the fixed point, as before
        log.debug("close X not read", exc_info=True)
        spot = None
    if spot is None:
        # nothing that looks like an X: the corner (on the classic main screen, the gear
        # that opens the settings window, which main_menu reads as the main screen)
        g.tap(BIG_CLOSE)
        return
    vp = g._viewport()
    bx, by = vp.to_screen(BIG_CLOSE.x, BIG_CLOSE.y, BIG_CLOSE.anchor)
    if max(abs(spot[0] - bx), abs(spot[1] - by)) > AWAY * vp.scale:
        # the X follows the game picture (the arena, the character page, the mailbox...):
        # usual on most window shapes, not worth a line of the activity log every cycle
        log.debug("BigClose: the X is not in the corner, clicking it where it shows")
    g.tap_screen(spot[0], spot[1], 1500)
