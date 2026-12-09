"""The mailbox of the December 2026 game update: its reader and the Mail step.

A game update replaced the mailbox (no "Claim all": a Claim, a rewards popup with an OK and a
bin per mail) and the bot's fixed points missed it: mail neither claimed nor deleted (players
on Steam and Epic, 2026-12-09).

Fixture mailbox-dec09.npz: real client captures of 2026-12-09 (BGR), black outside the parts the
reader looks at (the title bar beside "Mailbox", the X, three list items, the Claim and bin row,
the rewards popup's OK; the right title area and the X area only for the town):
- open: captures/dec09/mail-open (an "Arcane crystal" mail selected, its Claim green);
- claimed: captures/dec09/mail-after-ok (the same mail claimed, its Claim grey);
- popup: captures/dec09/mail-reward-popup ("Here are your rewards!" over the dimmed mailbox);
- notice: diagnostics 20261209-185010-screen-miss-mail_close_x (an event's notice selected: no
  Claim, a bin; a player's report of the same day);
- open_1280x720: captures/dec09/sizes/1280x720-mail (the owner's window resized);
- arena: captures/dec09/arena-stuck (its X near the mailbox's, its Fight buttons);
- town: captures/dec09/after-arena-x (its X in the corner, at the mailbox X's canvas place);
- scrolled: captures/dec09/mail-scrolled (the list scrolled by hand, the selected mail above it).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

from firestone_bot import daily
from firestone_bot.features import check_mail as cm
from firestone_bot.game import ScreenNotReached, StepAborted
from firestone_bot.platform.types import Rect
from firestone_bot.settings import Settings
from firestone_bot.vision import mailbox
from firestone_bot.vision.mailbox import Mailbox
from firestone_bot.vision.mission_popup import Box

FIX = np.load(Path(__file__).parent / "fixtures" / "mailbox-dec09.npz")
# mail-alike-dec09.npz: the list column of captures/dec09/mail-open and mail-after-trash, its
# items pasted so that the six mails in view are alike ("Arcane crystal", only their dates
# differ) before and after a deletion (as review2-tmp/mail/alike5.py, review of 2026-12-09),
# the client halved (960x504, nearest pixels), black elsewhere
ALIKE = np.load(Path(__file__).parent / "fixtures" / "mail-alike-dec09.npz")
Look = mailbox.Look


def near(box, x, y, tol=4):
    return box is not None and abs(box.cx - x) <= tol and abs(box.cy - y) <= tol


# --- the reader --------------------------------------------------------------------------
def test_an_open_mailbox_with_a_mail_to_claim():
    m = mailbox.read(FIX["open"])
    assert m.open and near(m.close, 1815, 46)
    assert near(m.claim, 1418, 881) and not m.claimed
    assert near(m.bin, 1734, 881)
    assert m.ok is None
    # the second and third mails of the list carry a "!", the selected first one is left out
    assert [b.cy for b in m.marks] == [299, 443]
    # its own "!" tells its rewards wait (the bin would delete them)
    assert m.waiting and m.selected


def test_a_claimed_mail_shows_a_grey_claim():
    m = mailbox.read(FIX["claimed"])
    assert m.open and m.claim is None and m.claimed and m.bin is not None
    assert not m.waiting and m.selected  # the "!" goes with the rewards


def test_the_rewards_popup_shows_its_ok_and_dims_the_mailbox():
    m = mailbox.read(FIX["popup"])
    assert not m.open and near(m.ok, 1172, 669)
    assert m.claim is None and m.bin is None


def test_a_notice_without_rewards_has_a_bin_and_no_claim():
    m = mailbox.read(FIX["notice"])
    assert m.open and m.claim is None and not m.claimed and m.bin is not None
    assert not m.waiting  # an event's notice has no "!"
    assert m.selected  # its item whole, its long title across the column read


def test_the_mailbox_at_1280x720():
    m = mailbox.read(FIX["open_1280x720"])
    assert m.open and near(m.claim, 966, 628) and near(m.bin, 1193, 628)
    assert len(m.marks) == 2 and m.waiting and m.selected
    assert m.item(m.marks[0], Box(0, 0, 1280, 720)) == (200, 214)


def test_a_list_scrolled_hides_the_selected_mail():
    m = mailbox.read(FIX["scrolled"])
    assert m.open and m.claim is not None and len(m.marks) == 3
    assert not m.selected and not m.waiting  # its "!" cannot be read


@pytest.mark.parametrize("key", ["arena", "town"])
def test_other_screens_are_no_mailbox(key):
    m = mailbox.read(FIX[key])
    assert not m.open and m.claim is None and m.bin is None and m.ok is None
    assert not m.waiting and not m.selected


def test_the_title_bar_tells_the_mailbox_from_the_town():
    """At 16:9 the town's X (window corner) falls in the area read for the mailbox's X: the
    steel blue title bar beside "Mailbox" is what tells them apart."""
    for key, lit in (("open", True), ("open_1280x720", True), ("town", False)):
        img = FIX[key]
        h, w = img.shape[:2]
        x1, y1, x2, y2 = mailbox._canvas(w, h, mailbox.TITLE_AREA)
        share = mailbox.title_mask(img[y1:y2, x1:x2]).mean()
        assert bool(share >= mailbox.TITLE_SHARE) is lit


def test_the_character_window_is_no_mailbox():
    """Its X is where the mailbox's is and its Statistics and Quests tabs are steel blue in
    the title area, with gaps: 0.571, 0.643 with their labels' text gone (a shorter label in
    another language; review, 2026-12-09), against the mailbox's 1.0."""
    img = FIX["character"]
    assert not mailbox.read(img).open
    h, w = img.shape[:2]
    x1, y1, x2, y2 = mailbox._canvas(w, h, mailbox.TITLE_AREA)
    bare = img.copy()
    bar = bare[y1:y2, x1:x2]
    text = bar.min(axis=2) > 170  # the labels' white text
    bar[text] = (152, 104, 64)  # the tabs' steel blue (BGR)
    assert mailbox.title_mask(bar).mean() > 0.6
    assert not mailbox.read(bare).open


@pytest.mark.parametrize("key", ["open", "open_1280x720"])
def test_the_activity_overlay_over_the_title_bar_leaves_the_mailbox_read(key):
    """Where the overlay shows in the captures (older Windows 10, a macOS fallback) it sits
    on the client's top-left strip, over the left part of the title bar (review, 2026-12-09):
    520 x 100 px at (12, 2), #101418 at 0.82."""
    m = mailbox.read(_overlaid(FIX[key]))
    assert m.open and m.claim is not None and m.waiting
    # at 1280x720 it reaches the first item's top (not its "!"): not whole, to be safe
    assert m.selected is (key == "open")


def _overlaid(img, h=100, w=520):
    """The activity overlay where it shows in the captures: w x h px at (12, 2), #101418 at
    0.82 (gui/overlay.py)."""
    out = img.astype(np.float32)
    panel = out[2 : 2 + h, 12 : 12 + w]
    panel[:] = panel * 0.18 + np.array([0x18, 0x14, 0x10], np.float32) * 0.82
    return out.astype(np.uint8)


def _shrunk(img, f):
    """The client f times smaller, the game's canvas with it (nearest pixels)."""
    h, w = img.shape[:2]
    ys = (np.arange(round(h * f)) / f).astype(int)
    xs = (np.arange(round(w * f)) / f).astype(int)
    return img[ys][:, xs]


@pytest.mark.parametrize("f", [0.6, 0.5])
def test_the_activity_overlay_over_a_small_client_hides_the_selected_mail(f):
    """On a small client the overlay reaches the first item of the list and its "!" (review,
    2026-12-09: 1152x605 and 960x504 here): that item is not in view whole, so the bin waits
    for a grey Claim; a claimed mail still has one."""
    m = mailbox.read(_overlaid(_shrunk(FIX["open"], f)))
    assert m.open and m.claim is not None
    assert not m.waiting and not m.selected
    notice = mailbox.read(_overlaid(_shrunk(FIX["notice"], f)))
    assert notice.open and not notice.selected and not cm._binnable(notice)
    claimed = mailbox.read(_overlaid(_shrunk(FIX["claimed"], f)))
    assert claimed.open and not claimed.selected and cm._binnable(claimed)
    # without the overlay the same small client shows the selected mail whole
    assert mailbox.read(_shrunk(FIX["notice"], f)).selected


def test_the_look_of_the_mailbox_shows_a_claim_and_not_the_bin():
    """After a bin click the bot waits for the mailbox's look to change: the bin sinking under
    the click is left out, a Claim turning grey (as much as a deletion) is not."""
    still = mailbox.look(FIX["open"])
    assert cm._moved(mailbox.look(FIX["open"]).cells, still.cells) == 0
    pressed = FIX["open"].copy()
    h, w = pressed.shape[:2]
    x1, y1, x2, y2 = mailbox._canvas(w, h, mailbox.BIN_AREA)
    pressed[y1:y2, x1:x2] //= 2
    now = mailbox.look(pressed)
    assert cm._moved(now.cells, still.cells) == 0 and cm._moved(now.items, still.items) == 0
    assert cm._moved(mailbox.look(FIX["claimed"]).cells, still.cells) >= cm.DELETED_CELLS


def test_a_deletion_between_mails_alike_shows_in_the_list():
    """Between mails alike only the dates move: too little for the coarse cells (11 here,
    11..17 at other sizes), plenty for the list's fine ones (review, 2026-12-09)."""
    before, after = mailbox.look(ALIKE["alike_before"]), mailbox.look(ALIKE["alike_after"])
    assert cm._moved(after.cells, before.cells) < cm.DELETED_CELLS
    assert cm._moved(after.items, before.items) >= 4 * cm.DELETED_ITEMS
    again = mailbox.look(ALIKE["alike_before"].copy())
    assert cm._moved(again.items, before.items) == 0


class _Screen:
    """A Game for cm._changed: the same capture at every look."""

    def __init__(self, img):
        self.img = img

    def poll_ms(self):
        return 250

    def sleep(self, ms):
        pass

    def client_image(self):
        return self.img, None


def test_the_wait_after_the_bin_sees_a_deletion_between_mails_alike():
    before = mailbox.look(ALIKE["alike_before"])
    assert cm._changed(_Screen(ALIKE["alike_after"]), before, 1000)
    assert not cm._changed(_Screen(ALIKE["alike_before"]), before, 1000)


def test_boxes_are_screen_px():
    m = mailbox.read(FIX["open"], origin=(100, 23))
    assert near(m.claim, 1518, 904) and near(m.close, 1915, 69)
    assert m.item(m.marks[0], Box(100, 23, 2020, 1032)) == (443, 322)


# --- the Mail step, on a model of the mailbox ----------------------------------------------
CLOSE = Box(1797, 28, 1833, 64)
CLAIM = Box(1278, 849, 1558, 913)
BIN = Box(1694, 841, 1774, 921)
OK = Box(1042, 635, 1302, 703)
OTHER_GREEN = Box(842, 735, 1102, 803)  # a popup that no Claim brought up
CLIENT = Box(0, 0, 1920, 1009)
CLIENT_RECT = Rect(0, 0, 1920, 1009)  # Game.client_image()'s client


def mark(i):
    y = 190 + 142 * i
    return Box(540, y - 20, 560, y + 20)


@dataclass
class Shot:
    """A capture of the model: what mailbox.look() and mailbox.read() make of it."""

    look: np.ndarray
    mail: Mailbox


class MailModel:
    """The mailbox as the game answers clicks: `mails` are [rewards, claimed] pairs, the first
    selected; Claim opens the rewards popup, OK closes it, the bin deletes the selected mail
    (claimed or not) and selects the next, a list item selects its mail. `faults` records
    rewards lost to the bin and clicks that hit nothing.

    `lag`: a deletion shows only after that many looks at the screen (a slow server; clicks
    act on the game's real state meanwhile); `bin_works` off: the bin does nothing;
    `claim_hidden`: no Claim reads on a mail with rewards (its "!" still shows); `mark_lag`:
    a claimed mail's "!" stays for that many reads of the mailbox; `hidden`: list places
    whose item is not in view whole (the activity overlay over the first one), their "!"
    unread."""

    def __init__(
        self,
        mails,
        opens=True,
        popup_comes=True,
        stray_popup=False,
        lag=0,
        bin_works=True,
        claim_hidden=False,
        mark_lag=0,
        hidden=(),
    ):
        self.mails = [list(m) for m in mails]
        self.sel = 0
        self.opens, self.popup_comes, self.stray = opens, popup_comes, stray_popup
        self.lag, self.bin_works, self.claim_hidden = lag, bin_works, claim_hidden
        self.is_open = False
        self.popup = False
        self.ok = OK
        self.faults, self.clicks = [], []
        self.shown = None  # (mails, sel) still on screen while a deletion is slow to show
        self.late = 0
        self.mark_lag, self.mark_left = mark_lag, 0
        self.hidden = set(hidden)
        self.sticky = False  # big_close never closes the mailbox

    def view(self):
        """The mails and selection on screen (one look at it)."""
        if self.shown is not None:
            self.late -= 1
            if self.late >= 0:
                return self.shown
            self.shown = None
        return self.mails, self.sel

    def shot(self) -> Shot:
        """One capture: its look and its read, from one view of the screen."""
        mails, sel = self.view()
        # a deletion moves every cell by far more than cm.DELETED_LEVELS
        level = 0 if not self.is_open else 60 + 40 * self.popup + 70 * len(mails) + 30 * sel
        look = np.full((27, 48, 3), level % 250, np.float32)
        if not self.is_open:
            return Shot(look, Mailbox())
        if self.popup:
            return Shot(look, Mailbox(ok=self.ok))
        return Shot(look, self._read(mails, sel))

    def read(self) -> Mailbox:
        if not self.is_open:
            return Mailbox()
        if self.popup:
            return Mailbox(ok=self.ok)
        return self._read(*self.view())

    def _read(self, mails, sel) -> Mailbox:
        if not mails:
            return Mailbox(open=True, close=CLOSE)
        rewards, claimed = mails[sel]
        marks = tuple(
            mark(i)
            for i, (r, c) in enumerate(mails[:6])
            if i != sel and r and not c and i not in self.hidden
        )
        lingers = self.mark_left > 0
        self.mark_left = max(0, self.mark_left - 1)
        seen = sel not in self.hidden
        return Mailbox(
            open=True,
            claim=CLAIM if rewards and not claimed and not self.claim_hidden else None,
            claimed=rewards and claimed,
            bin=BIN,
            marks=marks,
            close=CLOSE,
            waiting=rewards and (not claimed or lingers) and seen,
            selected=seen,
        )

    def click(self, x, y):
        self.clicks.append((x, y))
        inside = lambda b: b.x1 <= x < b.x2 and b.y1 <= y < b.y2
        if self.popup:
            if inside(self.ok) and self.ok is OK:
                self.popup = False
                self.mark_left = self.mark_lag
                if self.stray:  # another popup comes up, with a green button elsewhere
                    self.popup, self.ok = True, OTHER_GREEN
            else:
                self.faults.append(("popup click", x, y))
            return
        if inside(CLAIM) and self.mails and self.mails[self.sel][0]:
            if self.popup_comes:
                self.mails[self.sel][1] = True
                self.popup = True
            return
        if inside(BIN) and self.mails:
            if not self.bin_works:
                return
            if self.lag:
                self.shown = ([list(m) for m in self.mails], self.sel)
                self.late = self.lag
            rewards, claimed = self.mails.pop(self.sel)
            if rewards and not claimed:
                self.faults.append("rewards deleted")
            self.sel = min(self.sel, max(0, len(self.mails) - 1))
            return
        for i in range(min(6, len(self.mails))):
            if 120 <= x < 575 and abs(y - (190 + 142 * i)) < 60:
                self.sel = i
                return
        self.faults.append(("click on nothing", x, y))


class MailGame:
    """`user_picks`: list items the user selects, one each time a calm click is held for
    their input (the guards' pause comes in the next wait)."""

    def __init__(self, model, path, delete=True, style="new", user_picks=()):
        self.model = model
        self.settings = Settings(path=path, loaded=True)
        self.settings.set("MailDelete", 1 if delete else 0)
        self.style = style
        self.ms = type("MS", (), {"mail_icon": "MAIL_ICON"})()
        self.lines, self.diagnostics, self.icon_taps = [], [], 0
        self.user_picks = list(user_picks)
        self.held = 0

    def focus(self):
        pass

    def tap(self, p, settle_ms=1500, expect=None):
        assert p == "MAIL_ICON"
        self.icon_taps += 1
        if self.model.opens:
            self.model.is_open = True

    def tap_screen(self, sx, sy, settle_ms=1000):
        self.model.click(sx, sy)

    def move_screen(self, sx, sy):
        self.pointer = (sx, sy)

    def hover(self):
        pass

    def click_screen(self, sx, sy):
        if self.user_picks:  # the user picked a mail meanwhile: a plain click goes out anyway
            self.model.sel = self.user_picks.pop(0)
        self.model.click(sx, sy)

    def click_screen_if_calm(self, sx, sy):
        if self.user_picks:  # the user picked a mail after the read: the click is held
            self.model.sel = self.user_picks.pop(0)
            self.held += 1
            return False
        self.model.click(sx, sy)
        return True

    def client_image(self):
        return self.model.shot(), CLIENT_RECT

    def sleep(self, ms):
        pass

    def poll_ms(self):
        return 250

    def wait_still(self, max_ms=1500):
        return True

    def status(self, text):
        self.lines.append(text)

    def save_diagnostic(self, name, block=1):
        self.diagnostics.append(name)


def _big_close(game):
    """One layer closed: the popup over the mailbox, else the mailbox (unless it sticks)."""
    game.lines.append("big_close")
    model = game.model
    if model.popup:
        model.popup = False
    elif not model.sticky:
        model.is_open = False


@pytest.fixture
def mail(monkeypatch, tmp_path):
    def make(model, **kw):
        g = MailGame(model, str(tmp_path / "settings.ini"), **kw)
        monkeypatch.setattr(cm.mailbox, "read_game", lambda game: (game.model.read(), CLIENT))
        monkeypatch.setattr(cm.mailbox, "read", lambda img, origin=(0, 0): img.mail)
        monkeypatch.setattr(cm.mailbox, "look", lambda img: Look(img.look, img.look))
        monkeypatch.setattr(cm.bells, "has_bell", lambda *a, **k: True)
        monkeypatch.setattr(cm, "big_close", _big_close)
        return g

    return make


def test_every_mail_is_claimed_then_deleted(mail):
    model = MailModel([(True, False), (True, False), (False, False), (True, True)])
    g = mail(model)
    cm.check_mail(g)
    assert model.mails == [] and model.faults == []
    assert "Mail: 2 mail claimed" in g.lines and "Mail: 4 read mail deleted" in g.lines
    assert daily.mail_swept(g.settings)
    assert g.lines[-1] == "big_close"


def test_without_mail_delete_each_marked_mail_is_claimed_and_kept(mail):
    model = MailModel([(True, False), (False, False), (True, False), (True, False)])
    g = mail(model, delete=False)
    cm.check_mail(g)
    assert model.faults == []
    assert [m[1] for m in model.mails] == [True, False, True, True]
    assert len(model.mails) == 4 and "Mail: 3 mail claimed" in g.lines


def test_the_bin_is_never_clicked_while_a_claim_waits(mail):
    # the Claim answers nothing: the visit ends there, the mail is kept
    model = MailModel([(True, False), (False, False)], popup_comes=False)
    g = mail(model)
    cm.check_mail(g)
    assert model.faults == [] and len(model.mails) == 2
    assert "mail-claim-no-popup.png" in g.diagnostics
    assert not daily.mail_swept(g.settings)


def test_an_unknown_popup_over_the_mailbox_is_left_alone(mail):
    model = MailModel([(True, False), (True, False)], stray_popup=True)
    g = mail(model)
    cm.check_mail(g)
    # the Claim and its OK, then nothing: the other popup's green is not clicked
    assert len(model.clicks) == 2 and model.faults == []
    assert "mail-unknown-popup.png" in g.diagnostics
    # closed layer by layer: the popup, then the mailbox under it, so that the next step's
    # fixed clicks never meet its bin (critic, 2026-12-09)
    assert g.lines.count("big_close") == 2 and not model.is_open and not model.popup


def test_a_mailbox_that_does_not_close_aborts_the_step(mail):
    model = MailModel([(False, False)])
    model.sticky = True
    g = mail(model)
    with pytest.raises(StepAborted):
        cm.check_mail(g)
    assert g.lines.count("big_close") == cm.CLOSE_TRIES


def test_a_deletion_slow_to_show_is_waited_for(mail):
    # the bin's deletion shows a few looks late: the next mail, with rewards, is claimed
    # first, never binned under a click decided on the one before (review, 2026-12-09)
    model = MailModel([(False, False), (True, False), (False, False), (True, False)], lag=3)
    g = mail(model)
    cm.check_mail(g)
    assert model.mails == [] and model.faults == []
    assert "Mail: 2 mail claimed" in g.lines and "Mail: 4 read mail deleted" in g.lines


def test_a_mail_the_user_picks_after_the_bin_read_is_never_binned(mail):
    # the bin read clear on a claimed mail, then the user picks a mail with rewards before the
    # click: the click is held, the mailbox read again, the picked mail claimed before its bin
    # (review, 2026-12-09)
    model = MailModel([(True, True), (True, False), (False, False)])
    g = mail(model, user_picks=[1])
    cm.check_mail(g)
    assert model.faults == [] and model.mails == [] and g.held == 1
    assert "Mail: 1 mail claimed" in g.lines and "Mail: 3 read mail deleted" in g.lines


def test_a_bin_that_changes_nothing_ends_the_visit(mail):
    model = MailModel([(False, False), (True, False)], bin_works=False)
    g = mail(model)
    cm.check_mail(g)
    assert len(model.clicks) == 1 and model.faults == []
    assert "mail-bin-no-effect.png" in g.diagnostics
    assert not daily.mail_swept(g.settings)


def test_a_selected_mail_whose_rewards_wait_is_never_binned(mail):
    # its "!" shows but no Claim reads: the mail is kept, the visit ends there
    model = MailModel([(True, False), (False, False)], claim_hidden=True)
    g = mail(model)
    cm.check_mail(g)
    assert model.clicks == [] and len(model.mails) == 2
    assert "mail-rewards-no-claim.png" in g.diagnostics
    assert not daily.mail_swept(g.settings)


def test_a_selected_mail_out_of_view_is_binned_on_a_grey_claim_only(mail):
    # the activity overlay over the first item, where the overlay shows in the captures: a
    # claimed mail (its Claim grey) goes in the bin, an event's notice there is left, the
    # day's sweep ends with it (review, 2026-12-09)
    model = MailModel([(True, False), (False, False), (False, False)], hidden={0})
    g = mail(model)
    cm.check_mail(g)
    assert model.faults == [] and model.mails == [[False, False], [False, False]]
    assert "Mail: 1 mail claimed" in g.lines and "Mail: 1 read mail deleted" in g.lines
    assert "mail-selected-hidden.png" in g.diagnostics
    assert daily.mail_swept(g.settings)


def test_a_mail_out_of_view_whose_claim_does_not_read_is_never_binned(mail):
    # no green Claim reads and its "!" lies under the overlay: nothing tells its rewards
    # taken, its bin is not clicked (review, 2026-12-09: they were deleted)
    model = MailModel([(True, False), (False, False)], claim_hidden=True, hidden={0})
    g = mail(model)
    cm.check_mail(g)
    assert model.faults == [] and model.clicks == [] and len(model.mails) == 2


def test_the_marked_mails_go_first_when_the_selected_one_is_out_of_view(mail):
    model = MailModel([(False, False), (True, False), (True, False)], hidden={0})
    g = mail(model)
    cm.check_mail(g)
    assert model.faults == [] and model.mails == [[False, False]]
    assert "Mail: 2 mail claimed" in g.lines and "Mail: 2 read mail deleted" in g.lines


def test_a_mark_slow_to_go_after_a_claim_is_read_again(mail):
    model = MailModel([(True, False), (True, False), (False, False)], mark_lag=3)
    g = mail(model)
    cm.check_mail(g)
    assert model.mails == [] and model.faults == []
    assert "Mail: 2 mail claimed" in g.lines and "Mail: 3 read mail deleted" in g.lines
    assert "mail-rewards-no-claim.png" not in g.diagnostics


def test_deletes_stop_at_the_cap(mail):
    model = MailModel([(False, False)] * (cm.MAX_DELETES + 5))
    g = mail(model)
    cm.check_mail(g)
    assert len(model.mails) == 5 and model.faults == []
    assert daily.mail_swept(g.settings)  # swept for the day: the cap is a visit's share


def test_a_mailbox_that_never_shows_is_skipped_after_two_tries(mail, monkeypatch):
    import firestone_bot.features.main_menu as mm

    monkeypatch.setattr(mm, "main_menu", lambda game: game.lines.append("main_menu") or True)
    model = MailModel([(True, False)], opens=False)
    g = mail(model)
    with pytest.raises(ScreenNotReached):
        cm.check_mail(g)
    assert g.icon_taps == 2 and "main_menu" in g.lines


def test_no_bell_and_no_sweep_due_means_no_visit(mail, monkeypatch):
    model = MailModel([(True, False)])
    g = mail(model)
    monkeypatch.setattr(cm.bells, "has_bell", lambda *a, **k: False)
    daily.note_mail_swept(g.settings)
    cm.check_mail(g)
    assert g.icon_taps == 0


# --- the mail icon of the new style keeps its place above the bottom edge -----------------
@pytest.mark.parametrize(
    "w,h,icon,badge",
    [
        (1920, 1009, (55, 575), (110, 548)),
        (1600, 1000, (48, 610), (98, 590)),
        (1400, 1009, (42, 668), (87, 650)),
        (1920, 800, (44, 456), None),
        (1280, 720, (39, 410), None),
    ],
)
def test_the_mail_icon_and_its_bell_follow_the_bottom_edge(w, h, icon, badge):
    """Measured on the owner's window resized (captures/dec09/sizes, 2026-12-09): the icon
    and the red badge counting the mails."""
    from firestone_bot.platform.window import Rect
    from firestone_bot.vision import atlas
    from firestone_bot.vision.viewport import Viewport

    vp = Viewport(Rect(0, 0, w, h))
    p = atlas.NS_MAIL_ICON
    x, y = vp.to_screen(p.x, p.y, p.anchor)
    assert abs(x - icon[0]) <= 4 and abs(y - icon[1]) <= 6
    if badge:
        x1, y1, x2, y2 = atlas.NS_MAIL_BELL
        sx1, sy1 = vp.to_screen(x1, y1, atlas.NS_MAIL_ANCHOR)
        sx2, sy2 = vp.to_screen(x2, y2, atlas.NS_MAIL_ANCHOR)
        assert sx1 <= badge[0] <= sx2 and sy1 <= badge[1] <= sy2
