"""Win32 window backend: find the game window, client rect, activate, resize (ctypes)."""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

from ..letterbox import Letterbox
from ..types import GameWindowNotFound, Rect, WindowInfo, exe_of_pid, game_pids, same_window

log = logging.getLogger("firestone_bot.platform.window")
_LETTERBOX = Letterbox()  # the game window's black bars, kept for its geometry
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_GW_OWNER = 4
_SW_RESTORE = 9
_SW_MAXIMIZE = 3


class _POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


def _title(hwnd: int) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _info(hwnd: int) -> WindowInfo:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    wr = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(wr))
    cr = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(cr))
    origin = _POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    outer = Rect(wr.left, wr.top, wr.right - wr.left, wr.bottom - wr.top)
    client = Rect(origin.x, origin.y, cr.right - cr.left, cr.bottom - cr.top)
    maximized = bool(user32.IsZoomed(hwnd))
    sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    fullscreen = outer == client and client.w == sw and client.h == sh
    return WindowInfo(
        hwnd,
        _title(hwnd),
        pid.value,
        exe_of_pid(pid.value),
        outer,
        client,
        maximized,
        fullscreen,
    )


def find_game_window() -> WindowInfo:
    """Return the visible top-level window owned by the Firestone process."""
    pids = game_pids()
    if not pids:
        raise GameWindowNotFound("Firestone process not running")
    found: list[int] = []

    @_WNDENUMPROC
    def cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.GetWindow(hwnd, _GW_OWNER) == 0:
            found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    # Prefer the largest client area (Unity may own small helper windows). A minimised
    # window reports an empty client rect; keep it as a fallback so activate() can restore
    # it (callers re-read the rect afterwards).
    best: WindowInfo | None = None
    iconic: WindowInfo | None = None
    for h in found:
        i = _info(h)
        area = i.client.w * i.client.h
        if area > 0 and (best is None or area > best.client.w * best.client.h):
            best = i
        elif user32.IsIconic(h) and iconic is None:
            iconic = i
    if best is None:
        best = iconic
    if best is None:
        raise GameWindowNotFound("Firestone process found but no visible window")
    # a fullscreen game drawn at another resolution than the screen's: its black bars out of
    # the client rect (report 89H9TQ, 2026-12-15)
    from .. import capture

    win = best
    return _LETTERBOX.fit(win, capture.grab, lambda: is_foreground(win))


def is_foreground(win: WindowInfo) -> bool:
    """Whether the game window is the foreground window (the one that gets the keyboard) and
    is not minimised: a minimised window keeps the foreground when no other window takes it,
    and its client rect is empty (activate restores it)."""
    return same_window(user32.GetForegroundWindow(), win.handle) and not user32.IsIconic(win.handle)


def activate(win: WindowInfo) -> bool:
    """Bring the game window to the foreground (replaces WinActivate / ControlFocus).

    SetForegroundWindow alone is refused when the calling thread does not own the
    foreground (the bot's Tk thread does, its worker thread does not): the first cycle of
    a run then went on with the bot window over the game (2026-09-07). The call is verified
    and, on refusal, retried with the input queues attached to the foreground thread.

    Returns whether the game window is the foreground window afterwards. A refusal is only
    logged at debug level: the foreground guard (foreground.py) reports it once per episode;
    a warning per call wrote 5,605 lines on 2026-10-25 while the bot clicked on."""
    if user32.IsIconic(win.handle):
        user32.ShowWindow(win.handle, _SW_RESTORE)
    user32.SetForegroundWindow(win.handle)
    if is_foreground(win):
        return True
    fg = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    me = kernel32.GetCurrentThreadId()
    attached = bool(fg_thread) and fg_thread != me and user32.AttachThreadInput(me, fg_thread, True)
    try:
        user32.BringWindowToTop(win.handle)
        user32.SetForegroundWindow(win.handle)
    finally:
        if attached:
            user32.AttachThreadInput(me, fg_thread, False)
    if is_foreground(win):
        return True
    log.debug("activate: the game window could not be brought to the foreground")
    return False


def _class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    n = user32.GetClassNameW(hwnd, buf, 256)
    return buf.value if n else ""


def _process_name(pid: int) -> str:
    """Exe name of a process ("chrome.exe"), never its path (it can hold the user name)."""
    import psutil

    try:
        return psutil.Process(pid).name()
    except (psutil.Error, OSError, ValueError):
        return ""


def foreground_owner() -> tuple[str, str, int]:
    """(process exe name, window class, pid) of the foreground window; ("", "", 0) when no
    window has the foreground (a locked session, a UAC prompt on the secure desktop).

    Never the window title: other applications' titles are private (a page, a document, a
    chat), and the log goes out with Send report."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return "", "", 0
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return _process_name(pid.value), _class_name(hwnd), pid.value


def is_hung(win: WindowInfo) -> bool:
    """Whether the window's thread no longer answers (Windows then shows a "Not Responding"
    ghost window in its place, which takes the foreground). Sends no message to it."""
    return bool(user32.IsHungAppWindow(win.handle))


def screen_size() -> tuple[int, int]:
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def pixels_per_point() -> float:
    """Physical pixels per input-coordinate unit (1: pynput uses pixels on Windows)."""
    return 1.0


def cursor_position() -> tuple[int, int]:
    pt = _POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def window_dpi(win: WindowInfo) -> int | None:
    if hasattr(user32, "GetDpiForWindow"):
        return user32.GetDpiForWindow(win.handle)
    return None


def maximize(win: WindowInfo) -> None:
    import time

    user32.ShowWindow(win.handle, _SW_RESTORE)
    time.sleep(0.3)
    user32.ShowWindow(win.handle, _SW_MAXIMIZE)


def set_client_size(win: WindowInfo, w: int, h: int, x: int = 0, y: int = 0) -> None:
    """Restore the window and resize it so the client area is w x h, outer top-left at x,y."""
    import time

    user32.ShowWindow(win.handle, _SW_RESTORE)
    time.sleep(0.5)
    win = _info(win.handle)  # its whole client: black bars, if any, are part of it
    fw = win.outer.w - win.client.w
    fh = win.outer.h - win.client.h
    user32.SetWindowPos(win.handle, 0, x, y, w + fw, h + fh, 0x0004 | 0x0040)  # NOZORDER|SHOW
