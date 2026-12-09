"""Port of Functions/CheckMail.ahk: claim the mail's rewards, delete the mail already read.

Since a game update of December 2026 the mailbox has no "Claim all": each mail has its own
Claim, which opens a rewards popup with an OK, and its own bin, which deletes the selected
mail at once, claimed or not, and selects the next one. The fixed points of the old mailbox
missed it ("Expected screen (mail_close_x) did not appear", mail neither claimed nor deleted,
players on Steam and Epic, 2026-12-09): the mailbox is read by its look (vision/mailbox.py),
one mail at a time. The bin is only clicked once the selected mail shows neither a green Claim
nor its "!" (its item in view whole, or its Claim grey), read again with the pointer already on
the bin, and the next one only once the deletion shows; with MailDelete off, each listed mail
marked "!" is selected and claimed in turn.
"""

from __future__ import annotations

import logging

import numpy as np

from firestone_bot import daily
from firestone_bot.features.big_close import big_close
from firestone_bot.game import Game, ScreenNotReached, StepAborted
from firestone_bot.vision import atlas, bells, mailbox

log = logging.getLogger("firestone_bot.check_mail")

MAX_DELETES = 20  # safety: mails deleted in one visit
MAX_STEPS = 60  # safety: clicks in one visit (claims, OKs, bins, list items)
MAX_PICKS = 8  # list items selected in a row without a claim (6 show, the selected one aside)
OPEN_MS = 6000  # patience for the mailbox to show after the click on its icon
POPUP_MS = 5000  # for the rewards popup after a Claim, then for the mailbox after its OK
DELETE_MS = 5000  # patience for a deletion to show (a slow server) before the visit ends
# mailbox.look() after a bin click, cells moved by more than DELETED_LEVELS: a deletion moved
# 477 of its coarse cells, one between mails alike (only their dates differ) 11..17 of them
# and 183..309 of the list's fine cells, a still mailbox none (captures of 2026-12-09; the
# "Expires in" of a notice moves 0..5 coarse cells, the list none)
DELETED_LEVELS = 25
DELETED_CELLS = 12
DELETED_ITEMS = 40
MARK_READS = 3  # reads of a "!" with no Claim on the selected mail before the visit ends
MARK_READ_MS = 500  # between them: the "!" of a mail just claimed can be slow to go
CLOSE_TRIES = 3  # big_close at the visit's end until the mailbox is gone (a popup first)


def _wait(g: Game, pred, max_ms: float) -> tuple[mailbox.Mailbox, object] | None:
    """Read the mailbox until `pred(read)` holds on two reads with the screen still between
    them (a panel or popup scaling in reads in the wrong place), at most `max_ms`."""
    waited = 0.0
    while True:
        m, client = mailbox.read_game(g)
        if pred(m):
            g.wait_still()
            m, client = mailbox.read_game(g)
            if pred(m):
                return m, client
        if waited >= max_ms:
            return None
        step = g.poll_ms()
        g.sleep(step)
        waited += step


def _open(g: Game) -> tuple[mailbox.Mailbox, object]:
    """Click the mail icon until the mailbox shows (twice, with a trip to the main screen in
    between, as open_screen does); ScreenNotReached when it never does."""
    from firestone_bot.features.main_menu import main_menu

    for attempt in range(2):
        g.tap(g.ms.mail_icon, 1000)
        read = _wait(g, lambda m: m.open, OPEN_MS)
        if read is not None:
            return read
        g.save_diagnostic(f"mail-not-open{attempt + 1}.png")
        if attempt == 0:
            g.status("Mail: the mailbox did not show, back to the main screen and once more")
            big_close(g)
            main_menu(g)
            g.focus()
    raise ScreenNotReached("mailbox")


def _tap(g: Game, box, settle_ms: float = 1000) -> None:
    g.tap_screen(box.cx, box.cy, settle_ms)


def _claim(g: Game, m: mailbox.Mailbox):
    """Claim the selected mail and close the rewards popup: the popup's OK, None when no
    popup came."""
    _tap(g, m.claim)
    popup = _wait(g, lambda r: r.ok is not None, POPUP_MS)
    if popup is None:
        return None
    _tap(g, popup[0].ok)
    return popup[0].ok


def _same_place(a, b) -> bool:
    return abs(a.cx - b.cx) <= a.w // 4 and abs(a.cy - b.cy) <= a.h // 2


def _binnable(m: mailbox.Mailbox) -> bool:
    """Whether the selected mail can go in the bin: no popup, no green Claim, no "!" on its
    item, and that item in view whole so its "!" would show, or a grey Claim (its rewards
    taken). An item not in view whole (the list scrolled, the activity overlay over its top
    where the overlay shows in the captures) hides its "!" (review of 2026-12-09)."""
    return (
        m.open
        and m.ok is None
        and m.claim is None
        and not m.waiting
        and (m.selected or m.claimed)
        and m.bin is not None
    )


def _look(g: Game) -> mailbox.Look | None:
    """mailbox.look() on a fresh capture, None when the capture fails."""
    try:
        img, _client = g.client_image()
    except Exception:  # a failed capture: the caller waits or gives up
        log.debug("mailbox look not read", exc_info=True)
        return None
    return mailbox.look(img)


def _moved(a: np.ndarray, b: np.ndarray) -> int:
    return int((np.abs(a - b).max(axis=2) > DELETED_LEVELS).sum())


def _changed(g: Game, before: mailbox.Look | None, max_ms: float) -> bool:
    """Whether the mailbox's look changed from `before` as a deletion changes it, within
    `max_ms`. False when it cannot tell (no capture, the window resized): the visit ends."""
    if before is None:
        return False
    waited = 0.0
    while waited < max_ms:
        step = g.poll_ms()
        g.sleep(step)
        waited += step
        now = _look(g)
        if now is None:
            continue
        if now.cells.shape != before.cells.shape or now.items.shape != before.items.shape:
            return False
        if (
            _moved(now.cells, before.cells) >= DELETED_CELLS
            or _moved(now.items, before.items) >= DELETED_ITEMS
        ):
            return True
    return False


def _delete(g: Game, m: mailbox.Mailbox) -> bool | None:
    """Delete the selected mail with its bin. The bin deletes a mail even with its rewards
    waiting, then selects the next one: the pointer goes onto the bin first, the mailbox is
    read again from there (_binnable, the bin where it was) and the click follows that read
    at once, so a late deletion cannot slip the next mail under a click decided on the one
    before; then the deletion is waited for, so the bin is never clicked twice on the same
    mail (review of 2026-12-09: a server slow to show a deletion, then a hover, deleted the
    next mail with its rewards). The read and
    the look the deletion is measured from come from one capture, and the click is held when
    the user's input or a trip of the game back to the front came after that capture (the
    user may have picked another mail meanwhile). None: nothing clicked (the read did not
    clear the mail, or the click was held); False: the mailbox did not change."""
    g.move_screen(m.bin.cx, m.bin.cy)
    g.hover()
    try:
        img, client = g.client_image()
    except Exception:  # a failed capture: nothing clicked, the visit reads again
        log.debug("mailbox not read before the bin", exc_info=True)
        return None
    again = mailbox.read(img, (client.x, client.y))
    if not (_binnable(again) and _same_place(again.bin, m.bin)):
        return None
    before = mailbox.look(img)
    if not g.click_screen_if_calm(m.bin.cx, m.bin.cy):
        return None
    return _changed(g, before, DELETE_MS)


def _close(g: Game) -> None:
    """Close the mailbox at the visit's end and make sure it is gone: each big_close takes one
    layer (a popup over the mailbox first), and the next steps click fixed points, the classic
    bag icon falling on the bin at some screen shapes (critic of 2026-12-09). Still there,
    StepAborted: the runner's recovery clears the screen before the next step. A popup left
    over the mailbox dims it and takes the next click itself."""
    for _ in range(CLOSE_TRIES):
        big_close(g)
        g.wait_still()
        m, _client = mailbox.read_game(g)
        if not m.open:
            return
    raise StepAborted("the mailbox did not close")


def check_mail(g: Game) -> None:
    """Claim the rewards and, when MailDelete is on, delete the mail already read.

    The bell on the icon only means unclaimed mail: mail that was read (by the bot when it
    claimed, or by the player) leaves no bell, so gating the whole visit on the bell left it
    in the box forever (owner, 2026-09-09). The visit happens on the bell and, when deleting
    is on, once per game day so the box is swept.
    """
    g.focus()
    bell = g.style != "new" or bells.has_bell(g, atlas.NS_MAIL_BELL, anchor=atlas.NS_MAIL_ANCHOR)
    delete = g.settings.flag("MailDelete")
    sweep = delete and not daily.mail_swept(g.settings)
    if not bell and not sweep:
        g.status("Mail: no bell on the mail icon, nothing to claim")
        return
    g.status("Mail: opening the mailbox" if bell else "Mail: daily sweep of the read mail")
    m, client = _open(g)
    claimed = deleted = picks = marked = 0
    swept = False
    last_ok = None
    for _ in range(MAX_STEPS):
        if m.ok is not None:
            if last_ok is None or not _same_place(m.ok, last_ok):
                # a green button over the mailbox that no Claim of ours brought up
                g.status("Mail: an unknown popup over the mailbox, nothing clicked")
                g.save_diagnostic("mail-unknown-popup.png")
                break
            # the rewards popup still up (a slow game): its OK once more
            _tap(g, m.ok)
        elif not m.open:
            g.status("Mail: the mailbox is gone from the screen")
            g.save_diagnostic("mail-lost.png")
            break
        elif m.claim is not None:
            last_ok = _claim(g, m)
            if last_ok is None:
                g.status("Mail: no rewards popup after Claim, the mailbox is left as it is")
                g.save_diagnostic("mail-claim-no-popup.png")
                break
            claimed += 1
            picks = marked = 0
        elif m.waiting:
            # the selected mail's "!" and no green Claim: a "!" slow to go after its claim,
            # read again; still there, its rewards wait with no Claim to take them first,
            # and its bin is never clicked
            if marked >= MARK_READS:
                g.status("Mail: the selected mail has rewards but no Claim shows, left as it is")
                g.save_diagnostic("mail-rewards-no-claim.png")
                break
            marked += 1
            g.sleep(MARK_READ_MS)
        elif delete and _binnable(m):
            if deleted >= MAX_DELETES:
                break
            gone = _delete(g, m)
            if gone is False:
                g.status("Mail: the bin changed nothing, the mailbox is left as it is")
                g.save_diagnostic("mail-bin-no-effect.png")
                break
            if gone:
                deleted += 1
                marked = 0
        elif m.marks and picks < MAX_PICKS:
            # MailDelete off: each mail marked "!" in turn; on: the selected one cannot be
            # binned (its item not in view whole, no grey Claim), the marked ones go first
            x, y = m.item(m.marks[0], client)
            g.tap_screen(x, y, 1000)
            picks += 1
            marked = 0
        elif delete and m.bin is not None:
            # the selected mail's item not in view whole and no grey Claim: its "!" cannot be
            # read, read again (a list still moving); still so, its bin is never clicked and
            # the day's sweep ends there (an event's notice left until it expires)
            if marked >= MARK_READS:
                g.status("Mail: the selected mail is not in view whole, its bin is not clicked")
                g.save_diagnostic("mail-selected-hidden.png")
                swept = True
                break
            marked += 1
            g.sleep(MARK_READ_MS)
        else:
            swept = True
            break
        read = _wait(g, lambda r: r.open or r.ok is not None, POPUP_MS)
        if read is None:
            g.status("Mail: the mailbox is gone from the screen")
            g.save_diagnostic("mail-lost.png")
            break
        m, client = read
    if claimed:
        g.status(f"Mail: {claimed} mail claimed")
    if deleted:
        g.status(f"Mail: {deleted} read mail deleted")
    if delete and (swept or deleted >= MAX_DELETES):
        daily.note_mail_swept(g.settings)
    if not claimed and not deleted:
        g.status("Mail: nothing to claim or delete")
    _close(g)
