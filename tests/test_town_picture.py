"""The town is one picture centred on the client (measured 2026-12-17).

The game's window was resized on the owner's PC (platform/window's set_client_size; captures in
captures/alch-panel-20261217, not committed). Each building was cut from the 1920x1009 capture
(BUILDINGS), scaled by the canvas scale and found by normalised cross-correlation in the capture
at each of 12 client shapes from 1000x1000 to 1920x540 (MEASURED: its centre, client px). Every
building lies within 0.5 px of the centre anchor; the Map button keeps to the left edge, at the
centre row. The thirds rule had anchored the alchemist's point left and bottom: the bot's own
entry missed the building at 1920x810, 1280x960 and 1920x540 (the alchemist never opened there)
and took it at 1280x720 and 1600x1000. The other buildings keep the thirds rule until their own
screens are measured (BACKLOG).
"""

from pathlib import Path

import numpy as np
import pytest

from firestone_bot.platform.types import Rect
from firestone_bot.vision import atlas
from firestone_bot.vision.viewport import Viewport
from tests.screens import still_game

PICTURE_AT = (0.5, 0.5)  # the measured anchor of the buildings, independent of the atlas
MAP_AT = (0.0, 0.5)  # the Map button's
# The crops matched: 1920x1009 client px (x1, y1, x2, y2); logical y = client y + 31.
BUILDINGS = {
    "alchemist": (425, 660, 565, 845),
    "library": (250, 525, 410, 670),
    "battles": (215, 85, 480, 265),
    "magic_quarter": (555, 105, 730, 305),
    "tavern": (640, 780, 790, 940),
    "oracle": (905, 765, 1145, 955),
    "engineer": (1145, 665, 1395, 860),
    "exotic_merchant": (1390, 520, 1580, 670),
    "hall_of_heroes": (850, 320, 1030, 500),
    "map_button": (18, 375, 185, 460),
}
_B = tuple(BUILDINGS)
# fmt: off
MEASURED = {
    shape: dict(zip(_B, points, strict=True))
    for shape, points in {
        (1000, 1000): [(240.8, 638.4), (148.9, 551.7), (158.4, 316.4), (322.8, 333.4),
                       (363.1, 698.4), (536.1, 698.1), (672.9, 643.6), (792.6, 550.3),
                       (489.1, 447.5), (56.5, 451.7)],
        (1250, 1000): [(300.8, 672.7), (186.3, 564.8), (198.0, 270.6), (403.7, 291.6),
                       (454.0, 747.9), (670.5, 748.0), (841.1, 679.7), (991.1, 562.9),
                       (611.3, 434.4), (71.1, 439.5)],
        (1280, 720): [(308.1, 537.0), (190.5, 426.6), (202.9, 125.1), (413.4, 146.1),
                      (465.1, 613.8), (686.6, 613.5), (861.4, 544.2), (1014.5, 424.6),
                      (626.0, 292.8), (72.5, 297.7)],
        (1280, 960): [(308.1, 657.0), (190.5, 546.6), (202.9, 245.1), (413.4, 266.1),
                      (465.1, 733.8), (686.6, 733.5), (861.4, 664.2), (1014.5, 544.6),
                      (626.0, 412.8), (72.5, 417.7)],
        (1500, 1000): [(361.2, 707.2), (223.1, 577.9), (237.6, 224.2), (484.6, 249.7),
                       (545.4, 797.1), (804.2, 797.3), (1009.3, 715.7), (1189.0, 575.9),
                       (733.1, 420.7), (84.8, 427.3)],
        (1600, 900): [(385.2, 671.2), (237.9, 533.1), (253.9, 155.9), (516.9, 183.1),
                      (581.3, 767.0), (858.0, 767.4), (1076.5, 680.1), (1268.6, 530.7),
                      (782.0, 365.4), (90.4, 372.3)],
        (1600, 1000): [(385.2, 721.2), (237.9, 583.1), (253.9, 205.9), (516.9, 233.1),
                       (581.2, 817.0), (858.0, 817.4), (1076.5, 730.1), (1268.5, 580.7),
                       (782.0, 415.4), (90.4, 422.3)],
        (1920, 540): [(711.1, 402.6), (622.7, 319.6), (632.1, 93.8), (789.9, 109.7),
                      (829.1, 460.0), (995.0, 460.0), (1125.8, 408.2), (1240.8, 318.6),
                      (949.5, 219.6), (54.6, 223.7)],
        (1920, 720): [(628.1, 537.0), (510.5, 426.6), (522.9, 125.1), (733.4, 146.1),
                      (785.1, 613.8), (1006.6, 613.5), (1181.4, 544.2), (1334.5, 424.6),
                      (946.0, 292.8), (72.5, 297.7)],
        (1920, 810): [(587.0, 603.6), (454.4, 479.9), (468.2, 140.7), (705.3, 164.3),
                      (763.5, 690.6), (1012.1, 690.1), (1208.7, 611.8), (1381.3, 477.9),
                      (944.2, 329.4), (81.4, 335.3)],
        (1920, 914): [(538.6, 681.3), (389.3, 541.4), (405.2, 158.5), (672.2, 185.8),
                      (737.9, 779.0), (1019.1, 779.1), (1241.0, 690.5), (1435.6, 539.0),
                      (941.9, 371.4), (92.1, 378.3)],
        (1920, 960): [(517.7, 716.0), (360.7, 568.5), (377.3, 166.6), (657.7, 195.2),
                      (726.8, 818.3), (1022.1, 818.2), (1254.8, 725.2), (1459.4, 566.0),
                      (941.1, 390.3), (96.5, 397.2)],
    }.items()
}
# fmt: on


def _centre(name: str) -> tuple[float, float]:
    """The crop's centre on the 1920x1009 client, logical px."""
    x1, y1, x2, y2 = BUILDINGS[name]
    return (x1 + x2) / 2, (y1 + y2) / 2 + 31


def _where(vp: Viewport, name: str, x: float, y: float) -> tuple[float, float]:
    """Where the live game drew logical (x, y), a point of `name` on the 1920x1009 client."""
    cx, cy = _centre(name)
    mx, my = MEASURED[(vp.client.w, vp.client.h)][name]
    k = vp.rel_scale
    return mx + (x - cx) * k, my + (y - cy) * k


@pytest.mark.parametrize("w, h", list(MEASURED))
def test_the_town_is_drawn_centred_at_every_measured_shape(w, h):
    """Each building lies within a pixel of where the centre anchor puts it, the Map button
    where the left edge's centre row puts it."""
    vp = Viewport(Rect(0, 0, w, h))
    for name, (mx, my) in MEASURED[(w, h)].items():
        at = MAP_AT if name == "map_button" else PICTURE_AT
        sx, sy = vp.to_screen_f(*_centre(name), at)
        assert abs(sx - mx) <= 1 and abs(sy - my) <= 1, (name, round(sx, 1), round(sy, 1))


@pytest.mark.parametrize("w, h", list(MEASURED))
def test_the_alchemist_is_clicked_on_its_building_at_every_measured_shape(monkeypatch, w, h):
    """The mouse goes on the alchemist where it goes on the 1920x1009 client, on the building
    (every cycle of the owner's bot opens it from there), within 1.5 px at every measured shape;
    the thirds rule's anchors put it 45 px off at 1280x720, 120 at 1280x960, 189 at 1920x810
    and 446 at 1920x540."""
    g, moves = still_game(monkeypatch, np.zeros((h, w, 3), np.uint8))
    p = atlas.TOWN_ALCHEMIST
    ex, ey = _where(g.vp, "alchemist", p.x, p.y)
    g.move_to(p)
    sx, sy = moves[-1]
    assert abs(sx - ex) <= 1.5 and abs(sy - ey) <= 1.5, (sx, sy, ex, ey)
    x1, y1, x2, y2 = BUILDINGS["alchemist"]
    assert x1 < p.x < x2 and y1 + 31 < p.y < y2 + 31  # on the building's crop at 1920x1009


@pytest.mark.parametrize("w, h", list(MEASURED))
def test_the_town_is_told_by_its_map_button_at_every_measured_shape(w, h):
    """TOWN_OPEN (the Map button's yellow arrow, read to tell the town is open and gone) keeps
    to the left edge's centre row as the button does, within 1.5 px."""
    vp = Viewport(Rect(0, 0, w, h))
    p = atlas.TOWN_OPEN
    x, y = (p.x1 + p.x2 + 1) / 2, (p.y1 + p.y2 + 1) / 2
    ex, ey = _where(vp, "map_button", x, y)
    sx, sy = vp.to_screen_f(x, y, p.anchor)
    assert abs(sx - ex) <= 1.5 and abs(sy - ey) <= 1.5, (round(sx, 1), round(sy, 1), ex, ey)
    x1, y1, x2, y2 = BUILDINGS["map_button"]
    assert x1 <= p.x1 < p.x2 <= x2 and y1 + 31 <= p.y1 < p.y2 <= y2 + 31  # on the button


# Fixture town-map-button-dec17.npz: the Map button cut from the captures of MEASURED and the
# 1920x1009 one (key "<w>x<h>_map_button"); "<key>_at" = (x, y, client w, client h) of the
# crop's top-left corner.
MAP_BUTTON = np.load(Path(__file__).parent / "fixtures" / "town-map-button-dec17.npz")


@pytest.mark.parametrize(
    "w, h", [(1920, 1009), (1920, 540), (1920, 810), (1280, 960), (1000, 1000)]
)
def test_the_live_map_button_reads_as_the_open_town(monkeypatch, w, h):
    """The bot tells the town by TOWN_OPEN: read on the live Map button, not without it."""
    crop = MAP_BUTTON[f"{w}x{h}_map_button"]
    x, y, cw, ch = (int(v) for v in MAP_BUTTON[f"{w}x{h}_map_button_at"])
    assert (cw, ch) == (w, h)
    img = np.zeros((h, w, 3), np.uint8)
    g, _ = still_game(monkeypatch, img)
    assert not g.found(atlas.TOWN_OPEN)
    img[y : y + crop.shape[0], x : x + crop.shape[1]] = crop
    assert g.found(atlas.TOWN_OPEN)
