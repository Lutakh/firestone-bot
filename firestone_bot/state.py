"""MapStartState.ini: map points already clicked this session (MapStart.ahk memory).

[Memory]
SessionStart=YYYYMMDDHHMMSS   (AHK A_Now)
ClickedPoints=|x|y||x|y|...
[Held]
Points=|kind|x|y|until||...   (Python only: points left alone until a wall-clock time)

The held points outlive the memory's reset (a full search that started nothing, the map's
reset button): a click or a Start that opened another screen than the mission's popup (the
shop: a player, 2026-12-15) was made again at every visit once the memory was cleared, until
the game took the mission away.
"""

from __future__ import annotations

import configparser
import os
import re
from dataclasses import dataclass, field
from datetime import datetime

HOLD_NEAR = 8  # px (the points' own units): a held point covers its neighbours this close
# The longest hold (wall-clock s): a hold ending later than this from now was made while the
# clock ran ahead (a date set back since) and is dropped, not stretched by the clock's jump
HOLD_MAX_S = 6 * 3600
_HELD = re.compile(r"\|([a-z]+)\|(-?\d+)\|(-?\d+)\|(\d+)\|")


def ahk_now() -> str:
    """AHK A_Now: LOCAL time, YYYYMMDDHHMMSS."""
    return datetime.now().strftime("%Y%m%d%H%M%S")


def hours_since(stamp: str) -> float:
    """AHK `EnvSub, TimeDiff, %SessionStart%, Hours` (truncated to whole hours there)."""
    try:
        t = datetime.strptime(stamp.strip(), "%Y%m%d%H%M%S")
    except ValueError:
        return 0.0
    return (datetime.now() - t).total_seconds() / 3600


@dataclass
class MapState:
    path: str = "MapStartState.ini"
    session_start: str = ""
    clicked_points: str = ""
    held: str = ""  # |kind|x|y|until| entries (until: wall-clock seconds, time.time())
    extra: dict[str, dict[str, str]] = field(default_factory=dict)
    encoding: str = "utf-16"  # AHK writes UTF-16 LE when the file was created that way

    @classmethod
    def load(cls, path: str = "MapStartState.ini") -> MapState:
        s = cls(path=path)
        if not os.path.exists(path):
            return s
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        cp.optionxform = str
        with open(path, "rb") as f:
            raw = f.read()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            text, s.encoding = raw.decode("utf-16"), "utf-16"
        else:
            text, s.encoding = raw.decode("utf-8-sig"), "utf-8-sig"
        cp.read_string(text)
        for section in cp.sections():
            for k, v in cp.items(section):
                if section == "Memory" and k == "SessionStart":
                    s.session_start = v.strip()
                elif section == "Memory" and k == "ClickedPoints":
                    s.clicked_points = v.strip()
                elif section == "Held" and k == "Points":
                    s.held = v.strip()
                else:
                    s.extra.setdefault(section, {})[k] = v
        return s

    def save(self) -> None:
        lines = [
            "[Memory]",
            f"SessionStart={self.session_start}",
            f"ClickedPoints={self.clicked_points}",
        ]
        if self.held:
            lines += ["[Held]", f"Points={self.held}"]
        for section, items in self.extra.items():
            lines.append(f"[{section}]")
            lines.extend(f"{k}={v}" for k, v in items.items())
        with open(self.path, "w", encoding=self.encoding, newline="\r\n") as f:
            f.write("\n".join(lines) + "\n")

    # -- MapStart.ahk helpers --------------------------------------------------------------
    @staticmethod
    def coord_id(x: int, y: int) -> str:
        return f"|{x}|{y}|"

    def was_clicked(self, x: int, y: int) -> bool:
        return self.coord_id(x, y) in self.clicked_points

    def mark_clicked(self, x: int, y: int) -> None:
        self.clicked_points += self.coord_id(x, y)
        self.save()

    def unmark(self, x: int, y: int) -> None:
        """Forget a click: the point comes again (a click that opened something else than
        its mission's popup did not try the mission)."""
        self.clicked_points = self.clicked_points.replace(self.coord_id(x, y), "")
        self.save()

    def reset(self) -> None:
        """Clear the memory of clicks; the held points stay (they hold until their time)."""
        self.clicked_points = ""
        self.session_start = ahk_now()
        self.save()

    # -- held points (Python only) -----------------------------------------------------------
    def _held(self, now: float) -> list[tuple[str, int, int, int]]:
        """The holds live at `now`: ending after it, and at most HOLD_MAX_S after it."""
        return [
            (k, int(x), int(y), int(t))
            for k, x, y, t in _HELD.findall(self.held)
            if now < int(t) <= now + HOLD_MAX_S
        ]

    def hold(self, kind: str, x: int, y: int, seconds: float, now: float) -> None:
        """Leave the point (`kind`: what it is, a screen spot or a mission's place) alone until
        `seconds` after `now` (wall-clock seconds, HOLD_MAX_S at most); the ones whose time is
        up are dropped."""
        kept = self._held(now)
        kept.append((kind, x, y, int(now + min(seconds, HOLD_MAX_S))))
        self.held = "".join(f"|{k}|{px}|{py}|{t}|" for k, px, py, t in kept)
        self.save()

    def is_held(self, kind: str, x: int, y: int, now: float) -> bool:
        """A point of `kind` held at `now`, within HOLD_NEAR of (x, y) (an alignment a few px
        off moves the same mission)."""
        return any(
            k == kind and abs(px - x) <= HOLD_NEAR and abs(py - y) <= HOLD_NEAR
            for k, px, py, _t in self._held(now)
        )

    def held_until(self, kind: str, x: int, y: int, now: float) -> float | None:
        """When the latest hold on that point ends (None: not held)."""
        ends = [
            t
            for k, px, py, t in self._held(now)
            if k == kind and abs(px - x) <= HOLD_NEAR and abs(py - y) <= HOLD_NEAR
        ]
        return max(ends) if ends else None
