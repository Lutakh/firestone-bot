"""Black bars around the game's picture (platform/letterbox.py). Report 89H9TQ (2026-12-15): a
game in fullscreen on a 1920x1080 screen drew a 1920x1010 picture between two bars 35 px tall
(why is not known); the bot took the whole client for the picture. The pictures here are
synthetic (the repo's real captures are black outside the parts their tests read): colour
everywhere, a black block inside as a game's shadows; numpy only."""

from __future__ import annotations

import logging
import sys
from dataclasses import replace

import numpy as np
import pytest

from firestone_bot import game as game_mod
from firestone_bot import report
from firestone_bot.game import Game
from firestone_bot.platform import letterbox as lb
from firestone_bot.platform.letterbox import NO_BARS, Letterbox, gone, measure, near
from firestone_bot.platform.types import Rect, WindowInfo
from firestone_bot.settings import Settings


def picture(h: int, w: int, seed: int = 0) -> np.ndarray:
    """A game picture, BGR: colour to its edges, a pure black block inside."""
    rng = np.random.default_rng(seed)
    y = np.linspace(40, 200, h)[:, None]
    x = np.linspace(30, 220, w)[None, :]
    img = np.empty((h, w, 3), np.uint8)
    img[..., 0] = ((y + x) / 2).astype(np.uint8)
    img[..., 1] = ((y + 250 - x) / 2).astype(np.uint8)
    img[..., 2] = rng.integers(20, 230, (h, w), dtype=np.uint8)
    img[h // 3 : h // 2, w // 4 : w // 2] = 0
    return img


def pad(img: np.ndarray, top=0, bottom=0, left=0, right=0) -> np.ndarray:
    """`img` between black bars, BGRA as the capture gives it."""
    h, w = img.shape[:2]
    out = np.zeros((h + top + bottom, w + left + right, 4), np.uint8)
    out[top : top + h, left : left + w, :3] = img[:, :, :3]
    out[:, :, 3] = 255
    return out


BARS = (35, 35, 0, 0)
BARRED = pad(picture(1010, 1920), top=35, bottom=35)  # the report's screen
FILLED = pad(picture(1080, 1920, seed=1))  # the same game at the screen's resolution
SIDES = (0, 0, 240, 240)
PILLARS = pad(picture(1080, 1440, seed=2), left=240, right=240)  # 4:3 on a 16:9 screen


def frameless(handle=0x51, w=1920, h=1080) -> WindowInfo:
    r = Rect(0, 0, w, h)
    return WindowInfo(handle, "Firestone", 77, "Firestone.exe", r, r, False, True)


def framed() -> WindowInfo:
    return WindowInfo(
        0x51, "Firestone", 77, "Firestone.exe", Rect(0, 0, 1920, 1040), Rect(0, 23, 1920, 1009),
        True, False,
    )  # fmt: skip


class Grabs:
    """The captures in turn (then the last again); an exception in the list is raised."""

    def __init__(self, *imgs):
        self.imgs = list(imgs)
        self.calls = 0

    def __call__(self, rect):
        self.calls += 1
        img = self.imgs.pop(0) if len(self.imgs) > 1 else self.imgs[0]
        if isinstance(img, Exception):
            raise img
        return img


class Clock:
    def __init__(self):
        self.t = 0.0
        self.paused: list[float] = []

    def now(self):
        return self.t

    def pause(self, s):
        self.paused.append(s)
        self.t += s


def fit(box, win, grab, clock, front=True):
    in_front = front if callable(front) else (lambda: front)
    return box.fit(win, grab, in_front, now=clock.now, pause=clock.pause)


# -- the reading ------------------------------------------------------------------------------
def test_the_bars_of_the_report_are_read():
    assert measure(BARRED) == BARS
    assert measure(BARRED[:, :, :3]) == BARS  # BGR as well as BGRA


@pytest.mark.parametrize(
    ("client", "bars"),
    [
        ((1920, 1080), (35, 36, 0, 0)),  # a 1920x1009 picture: the odd px in a bar
        ((1280, 720), (12, 12, 0, 0)),
        ((2560, 1440), (47, 47, 0, 0)),
        ((1920, 1200), (95, 95, 0, 0)),  # 16:10: a 1920x1010 picture
        ((1920, 1080), (0, 0, 240, 240)),  # a 4:3 picture: bars at the sides
        ((2560, 1080), (0, 0, 280, 280)),  # ultrawide, a 16:9 picture
    ],
)
def test_bars_are_read_at_every_size_and_on_either_axis(client, bars):
    w, h = client
    top, bottom, left, right = bars
    img = pad(picture(h - top - bottom, w - left - right), top, bottom, left, right)
    assert measure(img) == bars


def test_a_picture_that_fills_its_client_has_no_bars():
    assert measure(FILLED) == NO_BARS
    assert measure(np.zeros((0, 0, 4), np.uint8)) == NO_BARS


def test_dark_screens_are_not_read_as_bars():
    black = np.zeros((1080, 1920, 4), np.uint8)
    assert measure(black) == NO_BARS  # a loading screen
    logo = black.copy()
    logo[440:640, 760:1160, :3] = 200  # its logo: black on both axes
    assert measure(logo) == NO_BARS
    wide = black.copy()
    wide[390:690, 210:1710, :3] = 200  # a wide one: black columns, the edge column mostly black
    assert measure(wide) == NO_BARS
    band = black.copy()
    band[300:780, :, :3] = 200  # a band across: a shape no game window has (4:1)
    assert measure(band) == NO_BARS
    flat = pad(picture(680, 1920), top=200, bottom=200)  # a picture no game window has (2.8:1)
    assert measure(flat) == NO_BARS
    box = pad(picture(900, 1600), 90, 90, 160, 160)  # black on both axes around a picture
    assert measure(box) == NO_BARS


def test_bars_on_one_end_or_unequal_are_not_read():
    pic = picture(1010, 1920)
    assert measure(pad(pic, top=70)) == NO_BARS
    assert measure(pad(pic, top=40, bottom=30)) == NO_BARS
    assert measure(pad(pic, top=35, bottom=37)) == (35, 37, 0, 0)  # a rounding apart
    thin = pad(picture(1078, 1920), top=1, bottom=1)
    assert measure(thin) == NO_BARS  # 1 px: the rounding of a picture that fills its screen


def test_a_picture_whose_first_line_is_dark_is_not_read():
    img = BARRED.copy()
    img[35, :1300, :3] = 0  # its first line two-thirds black: a dark screen's edge
    assert measure(img) == NO_BARS


def test_an_overlay_in_a_corner_over_a_bar_leaves_the_bars_read():
    """An FPS counter, a voice chat's widget, a performance widget: drawn over a bar in a
    corner of the screen, for as long as they are on. A bar line is judged on its middle
    part (review of the letterbox fix, 2026-12-16: their lit rows read as none, after every
    relaunch too)."""
    box, clock = Letterbox(), Clock()
    for x, y, w, h in [(4, 4, 24, 12), (0, 0, 180, 90), (10, 10, 220, 60), (1600, 960, 300, 120)]:
        img = BARRED.copy()
        img[y : y + h, x : x + w, :3] = 230
        assert measure(img) == BARS, (x, y, w, h)
        assert not gone(img, BARS)
        clock.t += lb.TTL
        assert fit(box, frameless(), Grabs(img), clock).bars == BARS  # read from the first sight
    pillars = pad(picture(1080, 1440), left=240, right=240)  # bars at the sides, a widget at
    pillars[1000:1060, 20:200, :3] = 230  # the bottom left
    assert measure(pillars) == (0, 0, 240, 240)


def test_a_window_over_a_bar_breaks_the_reading_not_the_bars_kept():
    note = BARRED.copy()
    note[1050:1070, 1500:1800, :3] = 180  # a notification over the bottom bar, to its middle
    assert measure(note) == NO_BARS
    assert not gone(note, BARS)
    assert not gone(np.zeros_like(BARRED), BARS)  # a black screen: the bars may be there
    assert gone(FILLED, BARS)  # the picture fills the client: they went
    over_top = BARRED.copy()
    over_top[:40, :, :3] = 150  # a window across the top, the bottom bar still black
    assert not gone(over_top, BARS)
    assert not gone(FILLED, NO_BARS)


def test_near_readings():
    assert near((35, 35, 0, 0), (36, 35, 0, 0))
    assert not near((35, 35, 0, 0), (38, 35, 0, 0))
    assert not near((35, 35, 0, 0), NO_BARS) and not near(NO_BARS, NO_BARS)


# -- the window -------------------------------------------------------------------------------
def test_the_bars_are_read_twice_with_the_game_in_front_then_kept_for_the_geometry():
    box, clock, win = Letterbox(), Clock(), frameless()
    grab = Grabs(BARRED)
    out = fit(box, win, grab, clock)
    assert out.client == Rect(0, 35, 1920, 1010) and out.bars == BARS
    assert out.outer == win.outer and out.fullscreen and out.handle == win.handle
    assert grab.calls == 2 and clock.paused == [lb.SETTLE]  # read again, the second decides
    clock.t = 5.0
    assert fit(box, win, grab, clock, front=False) == out  # kept, nothing captured
    assert fit(box, win, grab, clock) == out
    assert grab.calls == 2
    clock.t = 5.0 + lb.TTL
    assert fit(box, win, grab, clock) == out  # measured again: the same, not read twice
    assert grab.calls == 3 and clock.paused == [lb.SETTLE]
    clock.t = 100.0
    assert fit(box, win, grab, clock, front=False) == out  # kept while it cannot be measured
    assert grab.calls == 3


def test_a_window_with_a_frame_or_minimised_is_never_measured():
    grab, clock = Grabs(BARRED), Clock()
    small = replace(frameless(), client=Rect(0, 0, 0, 0))
    for win in (framed(), small):
        assert fit(Letterbox(), win, grab, clock) is win
    assert grab.calls == 0


def test_a_geometry_never_measured_is_whole_while_the_game_is_not_in_front():
    grab, clock, win = Grabs(BARRED), Clock(), frameless()
    box = Letterbox()
    assert fit(box, win, grab, clock, front=False) is win
    assert grab.calls == 0
    assert fit(box, win, grab, clock).bars == BARS  # once in front


def test_a_first_capture_of_the_window_that_was_in_front_is_read_again():
    stale = np.full((1080, 1920, 4), 90, np.uint8)  # the bot's own window, say
    grab, clock = Grabs(stale, BARRED), Clock()
    assert fit(Letterbox(), frameless(), grab, clock).bars == BARS
    grab = Grabs(BARRED, FILLED)  # and the other way: bars only on the stale capture
    win = frameless()
    assert fit(Letterbox(), win, grab, clock) is win and grab.calls == 2


def test_bars_kept_stay_through_a_dark_screen_and_a_window_over_one():
    box, clock, win = Letterbox(), Clock(), frameless()
    fit(box, win, Grabs(BARRED), clock)
    note = BARRED.copy()
    note[1050:1070, 1500:1800, :3] = 180
    first_dark = BARRED.copy()
    first_dark[35] = 0  # the picture's first line black: read 36 px, a rounding away
    for img in (np.zeros_like(BARRED), note, first_dark):
        clock.t += lb.TTL
        clock.paused.clear()
        grab = Grabs(img)
        assert fit(box, win, grab, clock).bars == BARS
        assert grab.calls == 1 and clock.paused == []  # no change: not read twice


@pytest.mark.parametrize("judged", ["both", "top", "bottom"])
def test_overlays_in_the_corners_of_a_dark_screen_leave_the_bars_kept(judged):
    """A dark screen (no reading) with overlays in the corners over both bars, on more than
    half of their lines but mostly outside their middle parts: the bars are kept, gone()
    judging the middle part as measure() does (review of the letterbox fix, 2026-12-16). With
    the other bar lit across (a window over it), each decides alone (third review)."""
    box, clock, win = Letterbox(), Clock(), frameless()
    fit(box, win, Grabs(BARRED), clock)
    dark = np.zeros_like(BARRED)
    top, bottom = slice(0, 35), slice(1045, 1080)
    for rows in (top, bottom):
        dark[rows, :576, :3] = 230
        dark[rows, 1344:, :3] = 230
    if judged != "both":
        dark[bottom if judged == "top" else top, :, :3] = 230
    assert measure(dark) == NO_BARS and not gone(dark, BARS)
    clock.t += lb.TTL
    grab = Grabs(dark)
    assert fit(box, win, grab, clock).bars == BARS and grab.calls == 1


@pytest.mark.parametrize("judged", ["both", "left", "right"])
def test_overlays_in_the_corners_of_a_dark_screen_leave_side_bars_kept(judged):
    """The same with bars at the sides (a 4:3 picture on a 16:9 screen), each judged on its
    middle rows; with the other one lit all the way down (a window over it), each decides
    alone (second review of the letterbox fix, 2026-12-16)."""
    box, clock, win = Letterbox(), Clock(), frameless()
    assert fit(box, win, Grabs(PILLARS), clock).bars == SIDES
    dark = np.zeros_like(PILLARS)
    left, right = slice(0, 240), slice(1680, 1920)
    for cols in (left, right):
        dark[:300, cols, :3] = 230  # 56 % of the bar lit, 26 % of its middle rows
        dark[780:, cols, :3] = 230
    if judged != "both":
        dark[:, right if judged == "left" else left, :3] = 230
    assert measure(dark) == NO_BARS and not gone(dark, SIDES)
    clock.t += lb.TTL
    grab = Grabs(dark)
    assert fit(box, win, grab, clock).bars == SIDES and grab.calls == 1


def test_black_is_dark_in_every_colour_channel():
    """A pixel is black when its blue, green and red are all dark, whatever its alpha: a
    picture lit in one channel only is no bar (second review of the letterbox fix,
    2026-12-16: the mask's rewrite with np.maximum was pinned by no test)."""
    px = np.array([[[0, 0, 200, 255], [0, 200, 0, 255], [200, 0, 0, 255], [5, 5, 5, 0]]], np.uint8)
    assert lb._dark(px).tolist() == [[False, False, False, True]]
    assert lb._dark(px[:, :, :3]).tolist() == [[False, False, False, True]]
    for ch in range(3):
        one = np.zeros((1010, 1920, 3), np.uint8)
        one[..., ch] = picture(1010, 1920)[..., ch]
        assert measure(pad(one, top=35, bottom=35)) == BARS, ch


def test_bars_that_went_are_dropped_on_the_second_capture():
    box, clock, win = Letterbox(), Clock(), frameless()
    fit(box, win, Grabs(BARRED), clock)
    clock.t += lb.TTL
    grab = Grabs(FILLED, BARRED)  # the second capture shows them: kept
    assert fit(box, win, grab, clock).bars == BARS and grab.calls == 2
    clock.t += lb.TTL
    grab = Grabs(FILLED)
    assert fit(box, win, grab, clock) is win and grab.calls == 2
    clock.t += 1.0
    assert fit(box, win, grab, clock) is win and grab.calls == 2  # "none" kept as well


def test_other_bars_replace_the_ones_kept():
    box, clock, win = Letterbox(), Clock(), frameless()
    fit(box, win, Grabs(BARRED), clock)
    clock.t += lb.TTL
    sides = pad(picture(1080, 1440), left=240, right=240)  # another resolution, 4:3
    assert fit(box, win, Grabs(sides), clock).bars == (0, 0, 240, 240)


def test_nothing_is_kept_from_a_failed_capture_or_a_game_gone_from_the_front():
    clock, win = Clock(), frameless()
    for grab in (Grabs(OSError("capture")), Grabs(np.zeros((10, 10, 4), np.uint8))):
        box = Letterbox()
        assert fit(box, win, grab, clock) is win and grab.calls == 1
        assert fit(box, win, Grabs(BARRED), clock).bars == BARS  # measured at the next call
    fronts = iter([True, False, True, True])  # it left the front during the pause
    box, grab = Letterbox(), Grabs(BARRED)
    assert fit(box, win, grab, clock, front=lambda: next(fronts)) is win and grab.calls == 1
    assert fit(box, win, grab, clock, front=lambda: next(fronts)).bars == BARS


def test_another_geometry_is_measured_anew():
    box, clock = Letterbox(), Clock()
    fit(box, frameless(), Grabs(BARRED), clock)
    relaunched = frameless(handle=0x52)  # the handle changes when the game is relaunched
    grab = Grabs(FILLED)
    assert fit(box, relaunched, grab, clock, front=False) is relaunched  # not the other's bars
    assert grab.calls == 0
    grab = Grabs(FILLED)
    assert fit(box, relaunched, grab, clock) is relaunched and grab.calls == 2
    clock.t += 1.0
    grab = Grabs(BARRED)  # the first geometry again, its reading replaced: measured again
    assert fit(box, frameless(), grab, clock).bars == BARS and grab.calls == 2


# -- the bot ----------------------------------------------------------------------------------
BARRED_WIN = replace(frameless(), client=Rect(0, 35, 1920, 1010), bars=BARS)


def test_the_bars_are_said_once_and_their_end_too(monkeypatch):
    g = Game(Settings(), time_scale=0.0001)
    lines: list[str] = []
    g.status_cb = lines.append
    minimised = replace(frameless(), client=Rect(0, 0, 0, 0))
    wins = iter([BARRED_WIN, BARRED_WIN, minimised, BARRED_WIN, frameless(), framed()])
    monkeypatch.setattr(game_mod, "find_game_window", lambda: next(wins))
    for _ in range(6):
        g.refresh_window()
        if g.window.client.w:
            assert g.vp.client == g.window.client
    said = (
        "Window: black bars around the game's picture (35 px at the top and 35 px at the "
        "bottom): the bot works inside the picture, 1920x1010"
    )
    assert lines == [said, "Window: no black bars around the game's picture any more"]


def test_a_relaunched_game_says_its_bars_once_they_are_measured(monkeypatch):
    """A relaunch is a new window: read before it is in front, or on its dark first screens,
    it shows no bars yet, which is not said to be none ("no black bars any more" and then the
    bars again at every relaunch: review of the letterbox fix, 2026-12-16). That none are read
    on it yet is said, so that the old window's bars are not the last line when the new one
    has none (second review: they stayed it for good). A new window with a frame has none:
    said."""
    g = Game(Settings(), time_scale=0.0001)
    lines: list[str] = []
    g.status_cb = lines.append
    new = frameless(handle=0x52)
    barred_new = replace(new, client=Rect(0, 35, 1920, 1010), bars=BARS)
    wins = iter([BARRED_WIN, new, new, barred_new, replace(framed(), handle=0x53)])
    monkeypatch.setattr(game_mod, "find_game_window", lambda: next(wins))
    for _ in range(5):
        g.refresh_window()
    said = (
        "Window: black bars around the game's picture (35 px at the top and 35 px at the "
        "bottom): the bot works inside the picture, 1920x1010"
    )
    new_window = "Window: a new game window; no black bars read around its picture yet"
    end = "Window: no black bars around the game's picture any more"
    assert lines == [said, new_window, said, end]
    lines.clear()
    wins = iter([frameless(handle=0x54), frameless(handle=0x54)])
    g.refresh_window()
    g.refresh_window()
    assert lines == []  # no bars said before it: nothing to say


def test_a_game_gone_during_focus_does_not_stop_the_run(monkeypatch, caplog):
    """The window read again by focus() (frameless, or restored from minimised) gone since
    the first read: logged, as the first read's, not raised into the cycle (review of the
    letterbox fix, 2026-12-16: 'Crashed, see log' instead of a relaunch at the next cycle)."""
    g = Game(Settings(), time_scale=0.0001)
    minimised = replace(frameless(), client=Rect(0, 0, 0, 0))
    monkeypatch.setattr(game_mod, "activate", lambda win: True)
    caplog.set_level(logging.WARNING, logger="firestone_bot")
    for first in (frameless(), minimised):
        reads: list[int] = []

        def find(first=first, reads=reads):
            reads.append(1)
            if len(reads) > 1:
                raise game_mod.GameWindowNotFound("gone")
            return first

        monkeypatch.setattr(game_mod, "find_game_window", find)
        caplog.clear()
        g.focus()
        assert len(reads) == 2
        warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
        assert warnings == ["focus: game window not found"]


def test_focus_reads_a_frameless_window_again_once_the_game_is_in_front(monkeypatch):
    g = Game(Settings(), time_scale=0.0001)
    found: list[WindowInfo] = []
    shown = {"win": frameless()}

    def find():
        found.append(shown["win"])
        return shown["win"]

    front = {"ok": True}
    monkeypatch.setattr(game_mod, "find_game_window", find)
    monkeypatch.setattr(game_mod, "activate", lambda win: front["ok"])
    for win, ok, reads in [
        (frameless(), True, 2),  # its bars are measured with the game in front only
        (BARRED_WIN, True, 1),  # taken out already
        (framed(), True, 1),
        (frameless(), False, 1),  # not brought to the front
        (frameless(), None, 1),  # the macOS backend answers None
    ]:
        found.clear()
        shown["win"], front["ok"] = win, ok
        g.focus()
        assert len(found) == reads, (win, ok)


def test_the_environment_says_the_bars():
    fields = report.window_fields(BARRED_WIN)
    assert fields["client"] == "1920x1010 at (0,35)"
    assert (
        fields["letterbox"]
        == "black bars 35 px at the top and 35 px at the bottom, out of the client"
    )
    assert "letterbox" not in report.window_fields(frameless())
    assert lb.describe((0, 0, 240, 240)) == "240 px on the left and 240 px on the right"


@pytest.mark.skipif(sys.platform != "win32", reason="the Win32 backend")
def test_the_windows_backend_takes_the_bars_out_of_the_client(monkeypatch):
    from firestone_bot.platform import capture
    from firestone_bot.platform.win import window as winwin

    class User32:
        foreground = 0x51

        def EnumWindows(self, cb, lparam):  # the Win32 names
            cb(0x51, 0)
            return True

        def IsWindowVisible(self, h):
            return True

        def GetWindowThreadProcessId(self, h, ref):
            ref._obj.value = 77
            return 1

        def GetWindow(self, h, cmd):
            return 0

        def IsIconic(self, h):
            return False

        def GetForegroundWindow(self):
            return self.foreground

    user32 = User32()
    monkeypatch.setattr(winwin, "user32", user32)
    monkeypatch.setattr(winwin, "game_pids", lambda: {77})
    monkeypatch.setattr(winwin, "_info", lambda h: frameless(handle=h))
    monkeypatch.setattr(winwin, "_LETTERBOX", Letterbox())
    monkeypatch.setattr(capture, "grab", Grabs(BARRED))
    monkeypatch.setattr(lb, "SETTLE", 0.0)
    user32.foreground = 0x99  # another window in front: nothing measured yet
    assert winwin.find_game_window() == frameless()
    user32.foreground = 0x51
    win = winwin.find_game_window()
    assert win.client == Rect(0, 35, 1920, 1010) and win.bars == BARS
