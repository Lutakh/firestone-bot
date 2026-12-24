"""The logical canvas: every coordinate, rectangle and colour from the AHK code, verbatim.

Coordinates are in the ORIGINAL screen coordinate system (1920x1080 monitor, 100 % DPI, game
maximized, Windows 10 taskbar at the bottom). `REF` is the game client area in that system; the
viewport maps it to the live client rect at runtime (see vision/viewport.py for the anchor
model measured in plan step 4.2).

Feature modules add their own tables to this module as they are ported (plan 4.4).
"""

from __future__ import annotations

from dataclasses import dataclass

from firestone_bot.platform.window import Rect

# Reference frame: client area of the game on the original setup.
# Measured 2026-09-03 on Windows 11 as (0, 23, 1920, 1009); the AHK numbers assume a Windows 10
# machine with a 40 px taskbar, i.e. client top at y=31 (see docs/MEASUREMENTS.md, 4.1).
REF = Rect(0, 31, 1920, 1009)

# Anchor = (ax, ay), each 0.0 (left/top), 0.5 (centre) or 1.0 (right/bottom).
Anchor = tuple[float, float]


LEFT, CENTER, RIGHT = 0.0, 0.5, 1.0
TOP, BOTTOM = 0.0, 1.0
ANCHOR_CENTER: Anchor = (CENTER, CENTER)  # centred content (dialogs, the world map)
ANCHOR_BOTTOM_CENTER: Anchor = (CENTER, BOTTOM)  # the main screen's bottom bar
ANCHOR_BOTTOM_RIGHT: Anchor = (
    RIGHT,
    BOTTOM,
)  # the spend multiplier / mode pair of the token screens
ANCHOR_TOP_RIGHT: Anchor = (RIGHT, TOP)  # token counters left of a dialog's big X


def default_anchor(fx: float, fy: float) -> Anchor:
    """Guess a widget's anchor from its position as a fraction of the client (thirds rule).

    Only matters when the live client aspect differs from REF; refine per entry when a probe
    misses at 16:9 (plan 4.6).
    """

    def one(f: float) -> float:
        if f < 1 / 3:
            return 0.0
        if f > 2 / 3:
            return 1.0
        return 0.5

    return one(fx), one(fy)


@dataclass(frozen=True)
class Point:
    x: int
    y: int
    anchor: Anchor | None = None


@dataclass(frozen=True)
class Probe:
    """A PixelSearch: rect corners (inclusive, as AHK), colour 0xRRGGBB, per-channel variation."""

    x1: int
    y1: int
    x2: int
    y2: int
    color: int
    variation: int = 3
    name: str = ""
    anchor: Anchor | None = None

    def normalized(self) -> Probe:
        return Probe(
            min(self.x1, self.x2),
            min(self.y1, self.y2),
            max(self.x1, self.x2),
            max(self.y1, self.y2),
            self.color,
            self.variation,
            self.name,
            self.anchor,
        )


# Common colours (AHK 0xRRGGBB literals).
GREEN_BUTTON = 0x0AA008  # affordable / claim button
GREEN_BUTTON_2 = 0x16BC15
# Notification dot. Measured (244,0,0) on the owner's Retina display but (244,33,0) on their
# 4K display (2026-09-07: every bell probe missed there with the old 3-unit variation, so
# the battle pass, the events and the shop were never opened): the centre is set between the
# two and the dots use RED_DOT_VAR.
RED_DOT = 0xF41000
RED_DOT_VAR = 32
DIALOG_RING = 0xFF6109
IDLE_TROOP = 0x542710  # brown idle-troop marker on the map
ORANGE_1 = 0xF9AA47
ORANGE_2 = 0xFCAC47

# --- Helpers (BigClose, MainMenu, MapClose) ------------------------------------------------
BIG_CLOSE = Point(1851, 84)  # BigClose.ahk:5 (dialog X; the settings gear on the main screen)
MM_SETTINGS_OPEN = Probe(1542, 655, 1654, 687, 0x285483, 3, "mm_settings_open")  # MainMenu.ahk:13
# The settings window (opened by the gear, i.e. BIG_CLOSE on the classic main screen) is a
# centred dialog, the same in both interface styles. Its row of five blue buttons at the
# bottom (Discord, Patch notes, Support, Chat rules, Save and Exit) is found with a
# blue-dominant mask (the buttons are a gradient, 0x0987FF..0x3687FF): the one-pixel
# MM_SETTINGS_OPEN probe is edge-anchored and was missed, main_menu then clicked on and the
# town step behind it hit "Patch notes" (2026-09-10). Measured live through the Viewport at
# 3024x1675: buttons 260 x 66 at y 926, x 345..1574 (307 apart, centred on 960); the X at
# (1725, 116), the NS_OPTIONS_CLOSE point once centre-anchored. BIG_CLOSE only hits the gear.
SETTINGS_BUTTON_ROW = (150, 870, 1780, 985)  # centre-anchored
SETTINGS_BUTTON_MIN_W, SETTINGS_BUTTON_MIN_H = 120, 30
SETTINGS_BUTTONS_MIN = 4  # of 5: one may be hovered
SETTINGS_CLOSE = Point(1725, 116, ANCHOR_CENTER)
# "Rate the game" pop-up (MainMenu.ahk:18-20): the AHK saw its brown title bar and clicked
# (1397, 307), the X at the bar's right end. That brown is every chooser's title bar (the
# tavern one fired it on the scarab screens, 2026-09-10) and the pop-up could not be captured,
# so the bar only arms a search for an actual dialog X (orange ring around a cream cross,
# 67 x 66 around 36 x 36 on the tavern chooser at 3024x1675) next to it; nothing is clicked
# without one. Both centre-anchored: it is a centred dialog.
MM_RATE_POPUP = Probe(1057, 288, 1321, 335, 0x8E4423, 2, "mm_rate_popup", ANCHOR_CENTER)
MM_RATE_POPUP_X_AREA = (1300, 220, 1500, 400)  # around the AHK's (1397, 307)
DIALOG_X_RING_MIN = 40  # logical px, the orange ring of a dialog X
DIALOG_X_CROSS_MIN = 12  # logical px, its cream cross
DIALOG_X_CROSS = 0xFFF9CE
# MapClose.ahk:7 tapped (1870, 706) beside a map popup: its own X now (features/map_close.py)

# --- ClaimEvents.ahk (main-screen part re-measured 2026-09-04) -------------------------------
# AHK looked for the red dot in (1719,170)-(1741,204) and clicked the icon at (1691,229): the
# Events button is now at the bottom left of the main screen (client (583,930), bell (609,907)).
# Battle pass and Events belong to the bottom bar, which is centred (like the hero bar):
# on a 16:9 client they sit 64 px left of where a left anchor puts them (the reference
# client is 1920x1009, a wider canvas), so the bell probe missed and neither was claimed
# on the owner's Mac (2026-09-08).
# The gift's own red reaches logical x 595-608 (it moves a little) and y 933 upwards, and a
# single matching pixel passed for the bell (2026-09-08/09): the rect sits above the gift's
# body, where the bell hangs (BP bell: 39 right and 31 above its icon's centre), and the
# classic layout counts red pixels in it (`bells.has_bell`) instead of probing one.
EVENTS_BELL = Probe(600, 888, 640, 926, RED_DOT, RED_DOT_VAR, "events_bell", ANCHOR_BOTTOM_CENTER)
EVENTS_ICON = Point(583, 961, ANCHOR_BOTTOM_CENTER)
# Events list: active cards first, 175 px pitch; bell at the top-right corner of a card.
# The list is a centred dialog: at 16:9 its right-hand edge (bells, X) must be anchored to the
# centre, not to the screen edge (measured on macOS 2026-09-06: bell 125 px right of the
# edge-anchored rect).
EVENTS_CARDS = tuple(Point(960, 359 + i * 175, (CENTER, CENTER)) for i in range(4))
# A band across each slot's banner art (x 520..1400, 15 px above and below the slot centre),
# centre-anchored like the cards and read as a share of colourful pixels. Measured
# 2026-09-28 on the owner's 1920x1009 client (new style): an "Active events" header, the
# active cards in full colour (Decorated Heroes card at client y 262..415: 44 % of the band
# with a chroma above 80), then an "Upcoming events" header (client y 458..492) and the
# upcoming cards drawn in grey with a padlock (7 %, their yellow title); the header bars and
# the empty list background are lavender (0 %).
EVENTS_CARD_STRIPS = tuple((520, 344 + i * 175, 1400, 374 + i * 175) for i in range(4))
EVENTS_CARD_BELLS = tuple(
    Probe(
        1417,
        299 + i * 175,
        1447,
        329 + i * 175,
        RED_DOT,
        3,
        f"events_card_bell_{i + 1}",
        (CENTER, CENTER),
    )
    for i in range(4)
)
EVENTS_LIST_CLOSE = Point(1490, 81, (CENTER, CENTER))  # X of the list (client (1490,50))
EVENTS_TOP_EVENT = EVENTS_CARDS[0]  # :15 (AHK clicked (942,359))
# The event page is centred too (macOS 2026-09-06: tab bell 106 px right of the edge-anchored
# rect).
EVENTS_CHALLENGES_TAB = Point(1125, 70, (CENTER, CENTER))  # :20
EVENTS_CHALLENGES_TAB_BELL = Probe(
    1290, 44, 1320, 74, RED_DOT, RED_DOT_VAR, "events_tab_bell", (CENTER, CENTER)
)
EVENTS_PAGE_CLOSE = Point(1715, 124, (CENTER, CENTER))  # X of the event page (client (1715,93))
# The orange ring left of that X: 0xFF600A at client x 1684-1700, y 93 on three captures of
# the owner's basic event pages (1920x1009, 2026-09-26/27), where the list's own ring
# (EVENTS_CLOSE_X) is covered. The Decorated Heroes check counts a page as another event's
# only when this ring shows (a page it does not recognise gives no verdict, review
# 2026-09-28). It shows on World domination's page, and on the Winter festival's at 13 window
# shapes (2026-12-24); should it miss one, its card gives no verdict and the switch stays on,
# the safe side.
EVENTS_PAGE_CLOSE_X = Probe(
    1688, 121, 1696, 127, DIALOG_RING, 20, "events_page_close_x", (CENTER, CENTER)
)
# The Decorated heroes page is another kind of event page: tabs Challenges (yellow when
# selected) / Medals / Stars exchange / Skins / Market under the title, eight daily
# challenge cards in two rows, each with a Claim button (grey until a tier is reached), a
# check mark and no button once its three tiers are claimed, and its own X (the X of the
# other event pages is elsewhere and did not close it).
DH_CHALLENGES_TAB = Probe(340, 195, 510, 220, 0xE8D090, 16, "dh_challenges_tab", (CENTER, CENTER))
DH_MEDALS_TAB = Probe(610, 195, 780, 220, 0x8890F0, 16, "dh_medals_tab", (CENTER, CENTER))
DH_PAGE_CLOSE = Point(1785, 106, (CENTER, CENTER))
DH_PAGE_CLOSE_X = Probe(1772, 94, 1798, 118, 0xF8F8C8, 16, "dh_page_close_x", (CENTER, CENTER))
DH_CHALLENGES_TAB_BUTTON = Point(425, 207, (CENTER, CENTER))
# the same two tab slots in the other state (a page reopened on another tab)
DH_CHALLENGES_TAB_IDLE = Probe(
    340, 195, 510, 220, 0x8890F0, 16, "dh_challenges_tab_idle", (CENTER, CENTER)
)
DH_MEDALS_TAB_SELECTED = Probe(
    610, 195, 780, 220, 0xE8D090, 16, "dh_medals_tab_selected", (CENTER, CENTER)
)
DH_CLAIMS = tuple(
    (
        Probe(x - 70, y - 14, x + 70, y + 14, GREEN_BUTTON, 12, f"dh_claim_{i}", (CENTER, CENTER)),
        Point(x, y, (CENTER, CENTER)),
    )
    for i, (x, y) in enumerate(
        ((cx, cy) for cy in (607, 917) for cx in (326, 745, 1162, 1580)), start=1
    )
)
EVENTS_CHALLENGE_CLAIMS = (  # :25-43 (probe, claim button) - still valid in the 2026 layout
    (
        Probe(1540, 365, 1568, 405, GREEN_BUTTON, 3, "events_claim_1", (CENTER, CENTER)),
        Point(1483, 382, (CENTER, CENTER)),
    ),
    (
        Probe(1538, 592, 1566, 633, GREEN_BUTTON, 3, "events_claim_2", (CENTER, CENTER)),
        Point(1496, 604, (CENTER, CENTER)),
    ),
    (
        Probe(1530, 823, 1568, 870, GREEN_BUTTON, 3, "events_claim_3", (CENTER, CENTER)),
        Point(1500, 837, (CENTER, CENTER)),
    ),
)

# --- Christmas event, "Frostfire Festival" in the game (Python-only, measured 2026-12-24) -----
# Its card opens a full-screen view of its own kind: a cabin with 15 gifts on the floor, one of
# them free each day (features/christmas_event.py). Measured on the owner's client (Epic,
# 1920x1009) and checked on captures at 12 other window shapes, 1000x1000 to 1920x540: the
# whole scene keeps the window's centre within 1 px, the "Milestone" medallion its left edge,
# the X its top-right corner (that one is read by its look, features/event_pages.py).
# Fixed patches of that picture, no flame, snow, lamp nor moving character on them: a logical
# rect, its anchor and its mean colour (R, G, B).
XMAS_SCENE = (
    ((480, 45, 700, 91), ANCHOR_CENTER, (63, 30, 19)),  # the wall, along the top
    ((880, 91, 1100, 131), ANCHOR_CENTER, (78, 37, 22)),  # the wall, above the fireplace
    ((240, 207, 262, 591), ANCHOR_CENTER, (68, 27, 19)),  # the left window's frame
    ((1420, 751, 1500, 811), ANCHOR_CENTER, (120, 68, 36)),  # the big cookie
    ((1100, 1006, 1500, 1036), ANCHOR_CENTER, (83, 50, 39)),  # the floor below the dog
    ((72, 541, 104, 571), (LEFT, CENTER), (220, 168, 97)),  # the Milestone medallion's bell
)
# The centres of the 15 gifts, all of one shape; a gift opened leaves its place empty.
XMAS_GIFTS = tuple(
    Point(x, y, ANCHOR_CENTER)
    for x, y in (
        *((153, 834), (280, 812), (396, 834), (538, 849), (662, 853), (774, 842), (886, 845)),
        *((1002, 868), (142, 950), (273, 931), (392, 957), (542, 965), (680, 972), (800, 950)),
        (920, 958),
    )
)
# The gold outline drawn around each gift while one can be opened: its line from the top left
# of the box, down and along the bottom, up to the top right, from the gift's centre.
XMAS_GIFT_OUTLINE = ((-55, -24), (-51, 0), (-47, 38), (0, 54), (49, 39), (52, 0), (55, -24))
# The chosen gift's green "Open" (client x 804..1116, y 656..732): the button and the parts of it
# left and right of its word. The reward's OK is read by its look (vision/mailbox.py).
XMAS_OPEN = Point(960, 725, ANCHOR_CENTER)
XMAS_OPEN_SIDES = ((815, 697, 905, 753), (1015, 697, 1105, 753))

# --- Battle pass (Python-only, measured 2026-09-04) -----------------------------------------
BP_ICON = Point(445, 961, ANCHOR_BOTTOM_CENTER)  # bottom-bar button (client (445,930))
BP_BELL = Probe(470, 894, 500, 924, RED_DOT, RED_DOT_VAR, "bp_bell", ANCHOR_BOTTOM_CENTER)
BP_REWARDS_TAB = Point(1085, 79)  # tab (client (1085,48))
BP_REWARDS_BADGE = Probe(1198, 46, 1228, 76, RED_DOT, RED_DOT_VAR, "bp_rewards_badge")
BP_REWARD_COLUMNS = (360, 1830)  # logical x range of the milestone track
# logical y bands of the Golden / Free Claim rows: a button sits at 530..577, or 552..599
# under a tile with a label ("100%", Qualitas 2026-10-09); the milestone track starts at 655
BP_REWARD_ROWS = ((515, 640), (920, 1025))
BP_PARK = Point(960, 1015)
BP_SCROLL_HOVER = Point(1100, 700)
BP_CLOSE = Point(1815, 126)  # X of the battle pass (client (1815,95))

# --- Quests.ahk -----------------------------------------------------------------------------
CHARACTER_ICON = Point(90, 112)  # :9
# Red badge on the first icon under the avatar (classic and new layouts differ in y):
# measured 2026-09-06 on the Mac client, badge extent (90..120, 249..275) / (90..120, 188..213).
# That column of icons depends on the account (a beer mug with "26" on the level-678
# reference, a hammer with "5" on the owner's level-55 account, 2026-09-08), so in the
# classic layout the badge says nothing about the quests and is not used: the character
# page is opened and the Quests tab's bell decides.
QUESTS_BADGE = Probe(94, 253, 116, 271, RED_DOT, 30, "quests_badge")
NS_QUESTS_BADGE = Probe(94, 192, 116, 209, RED_DOT, 30, "ns_quests_badge")
QUESTS_TAB = Point(1480, 40, ANCHOR_CENTER)  # on the tab label (the AHK :14 point was under it)
# The red bell on the Quests tab of the character page: the dialog is centred, and the old
# rect (1345, 36, 1590, 100), edge-anchored by the thirds rule, cut the bell off: 0 red pixels
# at 3024x1675 with the bell in plain view (measured at logical 1559..1595 x 37..67 with a
# centre anchor, 2026-09-10), so quests were never claimed. Wide enough to take the whole bell
# at any aspect, still clear of the close X and the settings gear on the right.
QUESTS_TAB_BELL = (1345, 0, 1720, 110)
QUESTS_TAB_BELL_ANCHOR = ANCHOR_CENTER
NS_QUESTS_TAB_BELL = QUESTS_TAB_BELL
QUESTS_DAILY_TAB = Point(765, 155)  # :19
QUESTS_WEEKLY_TAB = Point(1165, 154)  # :35
# Claim buttons are found by colour in the Claim column (x 1321..1555 logical, centred), which
# leaves out the green progress bars on the left. A claim shows no pop-up: the reward flies to
# the bag and the list re-sorts, the claimable quests first (2026-09-10), so the AHK's reward
# "OK" click at a fixed point is gone.
QUESTS_CLAIM_COLUMN = (1250, 150, 1650, 1060)  # centre-anchored
QUESTS_CLAIM_MIN_W, QUESTS_CLAIM_MIN_H = 150, 30  # a Claim button is ~235 x 60 logical
QUESTS_CLAIM_VAR = 40
QUESTS_PARK = Point(960, 1060, ANCHOR_CENTER)  # the footer, off every button

# --- Shop.ahk -------------------------------------------------------------------------------
SHOP_RED_DOT = Probe(1876, 523, 1905, 564, RED_DOT, RED_DOT_VAR, "shop_red_dot")  # :10
SHOP_ICON = Point(1857, 583)  # :12
# Shop.ahk:17 clicked the mystery box at (591,857). In the 2026 shop the "Daily deals" row
# scrolls horizontally: the free mystery box is the FIRST card while claimable (green button
# at logical (466,812)-(711,852), measured 2026-09-04 right after the reset) and moves to the
# end of the row once claimed, where a paid deal takes its place.
SHOP_DEALS_HOVER = Point(1100, 600)
# Green "Free" button of the first daily-deal card, measured 2026-09-06 (extent 488..796 x
# 850..899); the previous rect sat above the button and the box was never claimed.
# Windows client 2026-09-07: the button spans logical (466..712, 806..861); the Mac measure
# (850..899) put the click BELOW the button, the box was never claimed and every cycle counted
# as a daily reset. The rect covers both and the click lands on the green pixel found.
SHOP_MYSTERY_CLAIM_READY = Probe(480, 800, 760, 895, GREEN_BUTTON, 30, "shop_mystery_claim")
SHOP_MYSTERY_CLAIM = Point(642, 875)  # fallback only
SHOP_FIRST_CARD = (500, 420, 780, 840)  # picture of the first daily-deal card (claim check)
# the Free button is a 250 x 55 logical px green rectangle (Windows 2026-09-08); the tick
# shown once claimed is far smaller
SHOP_MYSTERY_BUTTON_MIN_W = 120
SHOP_MYSTERY_BUTTON_MIN_H = 30
# The shop tabs are a CENTRED row whose length depends on the account (promotions come and
# go), so no fixed coordinate can name a tab: at 2560x1302 the AHK check-in point missed the
# calendar tab and the blind clicks that followed landed on a paid bundle, which opened the
# Steam checkout of a $4.99 pack (2026-09-09, nothing was bought). The tabs are found as
# colour blobs instead: the check-in one is the rightmost, the bundle one the leftmost. The
# selected tab is NOT tan, so a tab is only looked up while another one is selected.
SHOP_TAB_STRIP = (318, 71, 1603, 174)  # centre-anchored, the row above the dialog
SHOP_TAB_BG = 0xC4A088  # tan background of an unselected tab
SHOP_TAB_BG_VAR = 26
SHOP_TAB_MIN_W, SHOP_TAB_MIN_H = 60, 30
# Green Check In button of the check-in page (an olive green of its own, not GREEN_BUTTON).
# Nothing is ever clicked there without this button. The search covers the whole body of the
# dialog: a limited-time banner at the top of the page pushes the reward rows and the button
# about 70 px down (Qualitas and the owner, both on Epic, 2026-09-10: the bar-sized rect
# measured without the banner missed it and the check-in was skipped every day). The reward
# tiles carry green frames and green ticks, so a blob only counts as the button when it is
# much wider than high.
SHOP_CHECKIN_AREA = (741, 430, 1495, 990)
SHOP_CHECKIN_GREEN = 0x44941F
SHOP_CHECKIN_GREEN_VAR = 40
SHOP_CHECKIN_MIN_W, SHOP_CHECKIN_MIN_H = 60, 25
SHOP_CHECKIN_MAX_H = 80
SHOP_CHECKIN_MIN_RATIO = 2.5  # width / height of the button (174 x 42 at the reference)

# --- CheckMail.ahk --------------------------------------------------------------------------
MAIL_ICON = Point(56, 777)  # :8
# The mailbox itself is read by its look since the game update of December 2026 (its Claim
# all and bin points are gone): vision/mailbox.py.

# --- OpenChests.ahk / OpenChestType.ahk / OraclesGift.ahk / MysteryBox.ahk -----------------
BAG_ICON = Point(1581, 939)  # OpenChests.ahk:30
BAG_CHESTS_TAB = Point(1487, 460)  # :35
BAG_CLOSE = Point(1870, 256)  # :159 (AHK 246; the X ring is centred at y 256, 2026-09-08)
BAG_SCROLL_HOVER = Point(1720, 608)  # :185 (mouse position while wheeling)
CHEST_GRID = (1543, 307, 1887, 905)  # OpenChestType.ahk:12 search rect for chest signatures
CHEST_OPEN_BUTTONS = (  # OpenChestType.ahk:18-36 (probe, button): 11-50, 2-10, 1
    (Probe(1200, 773, 1300, 850, GREEN_BUTTON, 1, "chest_open_50"), Point(1209, 812)),
    (Probe(1090, 773, 1173, 850, GREEN_BUTTON, 1, "chest_open_10"), Point(1089, 812)),
    (Probe(860, 773, 1055, 850, GREEN_BUTTON, 1, "chest_open_1"), Point(914, 812)),
)
GIFT_OPEN_BUTTONS = (  # OraclesGift.ahk:25-43, one row lower than chests
    (Probe(1200, 862, 1300, 930, GREEN_BUTTON, 1, "gift_open_50"), Point(1209, 898)),
    (Probe(1090, 862, 1173, 930, GREEN_BUTTON, 1, "gift_open_10"), Point(1089, 898)),
    (Probe(860, 862, 1055, 930, GREEN_BUTTON, 1, "gift_open_1"), Point(914, 898)),
)
# The gift dialog's button row, wherever it sits: the latest game version (Steam,
# Qualitas's video, 2026-10-22) draws its x1 at 850..1068 x 912..982, about 50 px below
# the AHK row (862..930), and the fixed click (914, 898) landed above the button. Its
# green buttons are located in this band, which holds both rows.
GIFT_BUTTON_ROW = (600, 850, 1320, 995)
GIFT_BUTTON_MIN_W = 100  # logical px: the x1 button's green is about 158 wide (its icon is not)
CHEST_EQUIP_READY = Probe(860, 860, 1084, 892, GREEN_BUTTON, 1, "chest_equip_ready")  # :44
CHEST_EQUIP = Point(964, 880)  # :46
CHEST_OPEN_MORE_READY = Probe(1773, 932, 1831, 976, GREEN_BUTTON, 1, "chest_open_more")  # :53
CHEST_OPEN_MORE = Point(1797, 959)  # :56
CHEST_FAILSAFE = Point(59, 181)  # :82 "failsafe in case big close opens options"
ORACLE_GIFT_COLOR = 0xFFD800  # OraclesGift.ahk:12
MYSTERY_BOX_COLOR = 0xF78BF1  # MysteryBox.ahk:12

# Rarity groups in AHK label order; the setting selects the start label (None = Exclude All).
GEAR_CHESTS = (
    ("Titan", 0x08BAC6),
    ("Mythic", 0xF09C15),
    ("Legendary", 0xC63A07),
    ("Epic", 0xB273F5),
    ("Rare", 0x5C98FB),
    ("Uncommon", 0xB54424),
    ("Common", 0xC9782B),
)
GEAR_CHEST_START: dict[str, int | None] = {
    "Exclude All": None,
    "Don't Exclude Any": 0,
    "Titan": 1,
    "Mythic and Higher": 2,
    "Legendary and Higher": 3,
    "Epic and Higher": 4,
}
JEWEL_CHESTS = (
    ("Platinum", 0xFFB2DC),
    ("Emerald", 0x7B6926),
    ("Opal", 0xA1F3E3),
    ("Diamond", 0xF60151),
    ("Golden", 0xCF7029),
    ("Iron", 0x071250),
    ("Wooden", 0x442522),
)
JEWEL_CHEST_START: dict[str, int | None] = {
    "Exclude All": None,
    "Don't Exclude Any": 0,
    "Diamond and Higher": 4,
    "Opal and Higher": 3,
    "Emerald and Higher": 2,
    "Platinum": 1,
}
CELESTIAL_CHESTS = (
    ("Galaxy", 0xFF82FF),
    ("Cosmic", 0xD326C0),
    ("Nebula", 0x5B1D84),
    ("Solar", 0xFEF343),
    ("Lunar", 0x00F694),
    ("Comet", 0x9F3C29),
)
CELESTIAL_CHEST_START: dict[str, int | None] = {
    "Exclude All": None,
    "Don't Exclude Any": 0,
    "Solar and Higher": 4,
    # The AHK ladder jumped to Galaxy for these two, so "keep Nebula and higher" opened every
    # celestial chest, Galaxy included (a user's report, 2026-09-29). Fixed: the chests below
    # the kept rarity only, like the gear and jewel groups.
    "Nebula and Higher": 3,
    "Cosmic and Higher": 2,
    "Galaxy": 1,
}

# --- Town buildings -------------------------------------------------------------------------
TOWN_MAGIC_QUARTER = Point(658, 284)  # Guardian.ahk:9
TOWN_TAVERN = Point(719, 957)  # ClaimBeer.ahk:14
# Yellow arrow of the town's Map button, only on the town screen (measured 2026-09-07): the
# dialog X alone cannot tell the town from another dialog left open.
TOWN_OPEN = Probe(35, 447, 65, 465, 0xF6C100, 12, "town_open")
GAME_NEUTRAL_SPOT = Point(960, 250)  # sky of the battlefield: a click there does nothing
TOWN_ORACLE = Point(1023, 994)  # ClaimRituals.ahk:10
TOWN_ENGINEER = Point(1230, 820)  # ClaimEngineer.ahk:9

# --- Guardian.ahk ---------------------------------------------------------------------------
GUARDIAN_EVOLVE_DOT = Probe(
    1307, 107, 1346, 136, RED_DOT, RED_DOT_VAR, "guardian_evolve_dot"
)  # :14
GUARDIAN_EVOLVE_TAB = Point(1200, 165)  # :17
GUARDIAN_EVOLVE_BUTTON = Point(1117, 750)  # :21
GUARDIAN_BACK_TAB = Point(1049, 171)  # :26
GUARDIAN_TRAIN_READY = Probe(1199, 766, 1257, 810, GREEN_BUTTON, 3, "guardian_train_ready")  # :32
GUARDIAN_TRAIN_BUTTON = Point(1138, 787)  # :64
# "Enlightenment N" button right of Train (strange dust, 20 per enlightenment at x1; green
# when affordable), and the screen's multiplier label top right of the panel. The label
# steps x20 -> x1 -> x5 -> x10 -> x20 (measured 2026-09-25) and also sets how many
# enlightenments one click buys. The strange dust counter sits where the pickaxe counter of
# the crystal is (GUILD_PICKAXE_DIGITS reads 8015 there; "10,518" read 10518 on 2026-09-28,
# the reader drops the thousands separator).
GUARDIAN_ENLIGHTEN_READY = Probe(1420, 736, 1680, 816, GREEN_BUTTON, 3, "guardian_enlighten")
GUARDIAN_ENLIGHTEN = Point(1550, 776)
# The cost under "Enlightenment N", white on the green button next to a dust icon: 20 x N
# ("1 / 20" ... "20 / 400"); read 20/100/200/400 at x1/x5/x10/x20 with the default anchor
# (measured 2026-09-28 on the owner's 1920x1009 client, digits at client y 753..775).
GUARDIAN_ENLIGHTEN_COST = (1540, 776, 1660, 814)
GUARDIAN_MULTIPLIER_LABEL = (1700, 213, 1810, 273)
GUARDIAN_MULTIPLIER = Point(1755, 243)
GUARDIAN_MULTIPLIER_PARK = Point(1300, 300)  # panel text, nothing clickable
GUARDIAN_DUST_DIGITS = (1605, 53, 1705, 83)  # same place as the crystal's pickaxe digits
# Chaos-rift tab of the guardian screen (Python-only, measured 2026-09-04): third tab, bell on
# it, bells at the top-right corner of the 4 roster portraits, green Upgrade button.
GUARDIAN_CHAOS_TAB = Point(1360, 171)
GUARDIAN_CHAOS_TAB_BELL = Probe(
    1385, 111, 1415, 141, RED_DOT, RED_DOT_VAR, "guardian_chaos_tab_bell"
)
GUARDIAN_ROSTER = tuple(  # (bell probe, portrait click) for roster positions 1..4
    (
        Probe(x - 12, 897, x + 12, 921, RED_DOT, RED_DOT_VAR, f"guardian_bell_{i}"),
        Point(x - 55, 966),
    )
    for i, x in enumerate((805, 945, 1085, 1225), start=1)
)
GUARDIAN_CHAOS_UPGRADE_READY = Probe(1580, 691, 1770, 781, GREEN_BUTTON, 3, "guardian_chaos_up")
GUARDIAN_CHAOS_UPGRADE = Point(1672, 731)
GUARDIAN_CHAOS_PARK = Point(1672, 600)  # off the button (hovered = lighter green)

# --- ClaimBeer.ahk / UseTavernToken.ahk / CraftArtifact.ahk -----------------------------------
TAVERN_BEER_TAB = Point(773, 500)  # ClaimBeer.ahk:18
TAVERN_TOKEN_SHOP = Point(1735, 69)  # :23
# Tavern token counter of the tavern game, top right between the token icon (ends ~1600) and
# the green "+" (TAVERN_TOKEN_SHOP, starts ~1723): the digits alone, read as a number
# top-right anchored (token_counter.read), so a play counts only when it took a token.
# "141" at logical x 1640..1672, y 67..84, read live 2026-09-28 on the owner's 1920x1009
# Epic client (new style), also with the rect moved 2 px either way; one play: 141 -> 140.
TAVERN_TOKEN_DIGITS = (1606, 60, 1718, 92)
# ClaimBeer.ahk:27 looked for a yellow 0xFFBB33 button in (616,610)-(697,656); the token shop
# button is now green (0x0AA008) and spans (407,611)-(652,654) (measured 2026-09-04).
TAVERN_BEER_CLAIM_READY = Probe(430, 615, 630, 650, GREEN_BUTTON, 3, "tavern_beer_claim")
TAVERN_BEER_CLAIM = Point(544, 630)  # :29
TAVERN_USE_TOKEN_READY = Probe(
    1019, 934, 1050, 991, GREEN_BUTTON, 3, "tavern_use_token"
)  # UseTavernToken.ahk:8
TAVERN_USE_TOKEN = Point(962, 958)  # :10
TAVERN_PLAY_BUTTON = (860, 925, 1065, 995)  # around Play (gem check, not measured: wide)
TAVERN_CARDS = (  # :20-21
    Point(680, 315),
    Point(956, 315),
    Point(1243, 315),
    Point(680, 715),
    Point(956, 715),
    Point(1243, 715),
)
TAVERN_DISMISS = Point(1257, 49)  # :36
# 2026-09-07 tavern layout: green "Craft ancient artifact" button bottom left, logical
# (75..385, 966..1026) with a bell when an artifact is ready (AHK probed (305,517)-(356,558)).
CRAFT_ARTIFACT_READY = Probe(110, 975, 350, 1015, GREEN_BUTTON, 3, "craft_artifact_ready")
CRAFT_ARTIFACT = Point(227, 996)

# --- ScarabToken.ahk / Scarab.ahk -------------------------------------------------------------
# Bell on the "Scarab's game" card of the tavern chooser (a centred dialog): the AHK rect had
# no anchor, the thirds rule placed it left of the bell and the token was never claimed
# (2026-09-10). Bell measured through the Viewport at 3024x1675: centre (1290, 345), ~40 px
# across; read with bells.bell_in (red pixel count).
SCARAB_GAME_DOT = Probe(
    1262, 318, 1320, 375, RED_DOT, RED_DOT_VAR, "scarab_game_dot", ANCHOR_CENTER
)  # ScarabToken.ahk:16
TAVERN_SCARAB_TAB = Point(1108, 500)  # :19
SCARAB_TOKEN_DOT = Probe(1860, 667, 1900, 705, RED_DOT, RED_DOT_VAR, "scarab_token_dot")  # :24
SCARAB_TOKEN_TAB = Point(1809, 722)  # :26
SCARAB_TOKEN_CLAIM = Point(685, 763)  # :31, no longer clicked: see SCARAB_FREE_CARD
# The scarab Market opens on its Monthly pass page: the free daily Pharaoh's token card (green
# "Free" button) sits right next to a paid pass ($4.99, orange). The claim clicks only a green
# button found inside the free card. Measured through the Viewport at 3024x1675: card
# (461..903, 245..823), Free button 249 x 59 at (683, 765), the paid button at x 1260..1511.
SCARAB_FREE_CARD = (461, 245, 903, 823)  # centre-anchored
SCARAB_FREE_MIN_W, SCARAB_FREE_MIN_H = 150, 30
SCARAB_FREE_VAR = 40
# Rework (2026-09-04): token icon inside the green Play button, client (905..955, 900..950).
# Paid coin has a purple ring (0x9C1C9C..0xB53CF7), the free coin is silver (0xBFC5C5).
# hovered Play button is the lighter green 0x16BC15
SCARAB_PLAY_READY_HOVER = Probe(1019, 934, 1050, 991, GREEN_BUTTON_2, 3, "scarab_play_hover")
SCARAB_PLAY_PARK = Point(1250, 890)  # mouse parking spot away from the button and reels
SCARAB_FREE_COUNTER = (1440, 56, 1520, 96)  # logical rect of the free-token counter digits
SCARAB_PLAY_ICON_PAID = Probe(905, 931, 955, 981, 0xA524A5, 30, "scarab_play_icon_paid")
SCARAB_PLAY_ICON_FREE = Probe(905, 931, 955, 981, 0xBFC5C5, 18, "scarab_play_icon_free")

# --- ClaimRituals.ahk -----------------------------------------------------------------------
RITUALS_DOT = Probe(871, 341, 903, 382, RED_DOT, RED_DOT_VAR, "rituals_dot")  # :15
RITUALS_TAB = Point(830, 420)  # :17
RITUAL_CLAIMS = (  # :22-45
    (Probe(1259, 463, 1331, 536, GREEN_BUTTON, 3, "ritual_1"), Point(1180, 500)),
    (Probe(1609, 458, 1677, 514, GREEN_BUTTON, 3, "ritual_2"), Point(1586, 514)),
    (Probe(1272, 811, 1326, 872, GREEN_BUTTON, 3, "ritual_3"), Point(1170, 837)),
    (Probe(1619, 805, 1690, 870, GREEN_BUTTON, 3, "ritual_4"), Point(1579, 840)),
)

# --- UpgradeBlessings.ahk / ClickBless.ahk ----------------------------------------------------
BLESSINGS_DOT = Probe(865, 506, 904, 547, RED_DOT, 1, "blessings_dot")  # :12
BLESSINGS_TAB = Point(828, 585)  # :14
BLESSING_SLOTS = (  # clock positions 12..11 then fate; (red-dot probe, click point)
    (Probe(1402, 185, 1457, 231, RED_DOT, 1, "bless_12"), Point(1375, 239)),
    (Probe(1565, 220, 1631, 291, RED_DOT, 1, "bless_1"), Point(1535, 286)),
    (Probe(1688, 340, 1734, 389, RED_DOT, 1, "bless_2"), Point(1662, 407)),
    (Probe(1741, 507, 1777, 546, RED_DOT, 1, "bless_3"), Point(1703, 578)),
    (Probe(1695, 673, 1731, 711, RED_DOT, 1, "bless_4"), Point(1653, 741)),
    (Probe(1577, 795, 1613, 825, RED_DOT, 1, "bless_5"), Point(1531, 860)),
    (Probe(1414, 837, 1447, 876, RED_DOT, 1, "bless_6"), Point(1372, 903)),
    (Probe(1258, 793, 1283, 828, RED_DOT, 1, "bless_7"), Point(1207, 852)),
    (Probe(1132, 672, 1165, 703, RED_DOT, 1, "bless_8"), Point(1089, 742)),
    (Probe(1091, 510, 1115, 554, RED_DOT, 1, "bless_9"), Point(1045, 575)),  # AHK y2=5541 typo
    (Probe(1131, 345, 1165, 377, RED_DOT, 1, "bless_10"), Point(1089, 415)),
    (Probe(1256, 224, 1277, 261, RED_DOT, 1, "bless_11"), Point(1209, 291)),
    (Probe(1431, 498, 1465, 531, RED_DOT, 1, "bless_fate"), Point(1370, 572)),
)
BLESS_UPGRADE_READY = Probe(
    1249, 763, 1498, 861, GREEN_BUTTON, 3, "bless_upgrade_ready"
)  # ClickBless.ahk:6
BLESS_UPGRADE = Point(1371, 812)  # :8
BLESS_PARK = Point(1371, 650)  # off the Upgrade button (hovered = lighter green)
BLESS_CLOSE = Point(1661, 229)  # :14

# --- OracleDaily.ahk ------------------------------------------------------------------------
ORACLE_GIFT_DOT = Probe(859, 684, 901, 740, RED_DOT, RED_DOT_VAR, "oracle_gift_dot")  # :7
ORACLE_GIFT_TAB = Point(823, 760)  # :9
ORACLE_GIFT_CLAIM = Point(711, 791)  # :14

# --- ClaimEngineer.ahk ----------------------------------------------------------------------
# Since the account reached level 50 (2026-09-08) the engineer building opens a centred
# chooser with three cards (Engineer / Garage / Training base), like the tavern's; the
# cards are centred on the client, the chooser's X ring sits at logical (1467..1471, 245..249)
# from the centre. The old points were the same cards seen on the 16:9 reference.
ENGINEER_WM_TAB = Point(960, 517, ANCHOR_CENTER)  # :16 Garage card
ENGINEER_TAB = Point(131, 435)  # :22
ENGINEER_SELECT = Point(601, 517, ANCHOR_CENTER)  # :29 Engineer card
ENGINEER_CLOSE_X = Probe(1467, 245, 1471, 249, DIALOG_RING, 20, "engineer_close_x", ANCHOR_CENTER)
ENGINEER_TOOLS_READY = Probe(1709, 686, 1747, 733, GREEN_BUTTON, 3, "engineer_tools_ready")  # :35
ENGINEER_TOOLS_CLAIM = Point(1642, 704)  # :37

# --- WMUpgrade.ahk / WMLevelOnly.ahk / WMBlueprintsOnly.ahk ---------------------------------
WM_ROSTER = (248, 894, 1878, 1020)  # WMUpgrade.ahk: bottom strip searched for the WM signature
WAR_MACHINES = (  # label order in WMUpgrade.ahk; signature colour in the roster strip
    ("Aegis", 0xA49789),
    ("Cloudfist", 0xF7661C),
    ("Curator", 0x740D0B),
    ("Earthshatterer", 0x3B4F98),
    ("Firecracker", 0xEA4019),  # Gui.ahk offers "Upgrade FireCracker": never matches, like AHK
    ("Fortress", 0x275094),
    ("Goliath", 0x702815),
    ("Harvester", 0x010BAF),
    ("Hunter", 0x6CB932),
    ("Judgement", 0x971DAB),
    ("Sentinel", 0xC2EFD9),
    ("Talos", 0x226B10),
    ("Thunderclap", 0x3EE0EE),
)
WM_LEVEL_DOT = Probe(
    1358, 103, 1400, 133, RED_DOT, RED_DOT_VAR, "wm_level_dot"
)  # WMLevelOnly.ahk:4
WM_ANVIL_TAB = Point(1337, 170)  # :7
WM_LEVEL_UPGRADE = Point(1428, 581)  # :12
WM_BLUEPRINT_TAB = Point(1486, 170)  # WMBlueprintsOnly.ahk:5
WM_BLUEPRINT_STATS = {  # :45-65 (probe, button)
    "damage": (Probe(1171, 594, 1225, 644, GREEN_BUTTON, 3, "wm_bp_damage"), Point(1108, 600)),
    "health": (Probe(1477, 597, 1536, 644, GREEN_BUTTON, 3, "wm_bp_health"), Point(1413, 600)),
    "armor": (Probe(1786, 596, 1844, 642, GREEN_BUTTON, 3, "wm_bp_armor"), Point(1726, 600)),
}
WM_BLUEPRINT_CHOICES = {  # Blueprints setting -> stats in click order
    "Upgrade All": ("damage", "health", "armor"),
    "Damage Only": ("damage",),
    "Health": ("health",),  # Gui.ahk offers "Health Only" / "Armor Only": never match, so
    "Armor": ("armor",),  # those choices upgrade all, exactly like the AHK fall-through
    "Damage and Health": ("damage", "health"),
    "Damage and Armor": ("damage", "armor"),
    "Health and Armor": ("health", "armor"),
}

# --- ExoticMerchant.ahk / ExoticUpgrades.ahk / BuyExotic.ahk --------------------------------
TOWN_EXOTIC_MERCHANT = Point(1459, 650)  # ExoticMerchant.ahk:9
# Sell page: the Sell buttons are found by colour, not at fixed points (2026-09-10). The AHK
# points sat in the edge thirds, so they were edge-anchored while the page is centred, and they
# assumed one exact scroll position: at 3024x1675 every probe missed. The list is scrolled to
# one end until it stops moving, and each button is named from that end with EXOTIC_GRID.
EXOTIC_PARK = Point(150, 540, (LEFT, CENTER))  # over the merchant's cart, off every button
EXOTIC_LIST_HOVER = Point(1280, 700, ANCHOR_CENTER)  # inside the list, where the wheel scrolls
EXOTIC_LIST = (700, 280, 1900, 1075)  # centre-anchored: the item list, clear of the cart
EXOTIC_BUTTON_MIN_W, EXOTIC_BUTTON_MIN_H = 200, 30  # a whole button is ~260 x 103 logical
EXOTIC_GREEN_VAR = 40
EXOTIC_ROW_TOLERANCE = 60  # rows are 318 logical px apart
EXOTIC_GRID = (  # the list, top to bottom (game 9.1.1)
    ("scroll_speed", "scroll_damage", "scroll_health"),
    ("midas", "pouch", "bucket"),
    ("crate", "barrel", "drums"),
    ("dragon_armor", "guardian_rune", "totem_agony"),
    ("totem_annihilation",),
)
EXOTIC_SCROLLS = frozenset(EXOTIC_GRID[0])
EXOTIC_GOLD = frozenset(("midas", "pouch", "bucket", "crate", "barrel"))
EXOTIC_ITEMS = frozenset(
    ("drums", "dragon_armor", "guardian_rune", "totem_agony", "totem_annihilation")
)
EXOTIC_UPGRADES_TAB = Point(1282, 173)  # ExoticUpgrades.ahk:4
EXOTIC_UPGRADES_HOVER = Point(1270, 567)  # :8
_EXU_ROW1 = (
    (Probe(1004, 833, 1060, 874, GREEN_BUTTON, 3, "exu_r1s1"), Point(900, 851)),
    (Probe(1350, 830, 1400, 865, GREEN_BUTTON, 3, "exu_r1s2"), Point(1284, 840)),
    (Probe(1694, 831, 1741, 872, GREEN_BUTTON, 3, "exu_r1s3"), Point(1626, 836)),
)
_EXU_ROWN = (  # rows 2-4 share the same screen positions after scrolling
    (Probe(999, 907, 1051, 946, GREEN_BUTTON, 3, "exu_rNs1"), Point(932, 919)),
    (Probe(1353, 905, 1400, 944, GREEN_BUTTON, 3, "exu_rNs2"), Point(1278, 911)),
    (Probe(1695, 904, 1745, 939, GREEN_BUTTON, 3, "exu_rNs3"), Point(1621, 906)),
)
EXOTIC_UPGRADE_ROWS = ((0, _EXU_ROW1), (13, _EXU_ROWN), (15, _EXU_ROWN), (15, _EXU_ROWN))
EMBLEM_MARKET_TAB = Point(1436, 187)  # BuyExotic.ahk:6
EMBLEM_CHEST_TABS = (Point(689, 470), Point(695, 622), Point(689, 780))  # gear, wm, oracle
EMBLEM_BUY_READY = Probe(1211, 579, 1253, 640, GREEN_BUTTON, 3, "emblem_buy_ready")  # :16
EMBLEM_BUY = Point(1153, 611)  # :18

# --- Arena.ahk / ArenaBattle.ahk ------------------------------------------------------------
TOWN_BATTLES = Point(362, 204)  # Arena.ahk:9
ARENA_OF_KINGS = Point(1139, 517, ANCHOR_CENTER)  # :14 second card of the Battles chooser
# Battles chooser (Campaign / Arena of Kings): two cards, same frame as the tavern's chooser,
# so its X ring is at the tavern probe's place (measured 2026-09-08).
BATTLES_CLOSE_X = Probe(1293, 248, 1297, 252, DIALOG_RING, 20, "battles_close_x", ANCHOR_CENTER)
# Centred message box ("Unlocks once you acquire at least 2 war machines.", 2026-09-08): its X
# ring centre is at (1368, 345) from the client centre; it blocks the town (and the T key)
# until closed.
MESSAGE_CLOSE_X = Probe(1346, 343, 1350, 347, DIALOG_RING, 20, "message_close_x", ANCHOR_CENTER)
MESSAGE_CLOSE = Point(1368, 345, ANCHOR_CENTER)
# the arena screen's X sits lower than the generic dialog X (client (1800,110), 2026-09-08):
# DIALOG_CLOSE_X missed and the step was skipped every cycle. The arena is a centred dialog:
# edge-anchored, the probe sat 68 px left of the X on a 1920x1080 client (report ANHNX9,
# 2026-10-25: cross at client 1841..1878 x 99..135, "did not show" at every try), so every
# entry of the arena and its battles is centre-anchored (no change at 1920x1009).
ARENA_CLOSE_X = Probe(1796, 137, 1804, 145, 0xFFF9CE, 30, "arena_close_x", ANCHOR_CENTER)
ARENA_OPPONENT_COLUMNS = (700, 954, 1220)  # :19
ARENA_OPPONENT_Y = 630  # :30
ARENA_REFRESH = Point(871, 195, ANCHOR_CENTER)  # :25
ARENA_BUY_MORE = Probe(
    1243, 669, 1291, 713, GREEN_BUTTON, 1, "arena_buy_more", ANCHOR_CENTER
)  # :35
ARENA_FIGHT = Point(961, 570, ANCHOR_CENTER)  # :41
ARENA_BATTLE_DONE = Probe(
    979, 753, 1056, 798, GREEN_BUTTON, 3, "arena_battle_done", ANCHOR_CENTER
)  # ArenaBattle.ahk:5
ARENA_BATTLE_CLAIM = Point(959, 775, ANCHOR_CENTER)  # :7

# --- Alchemist.ahk --------------------------------------------------------------------------
# The town is one picture centred on the client and scaled with the canvas (measured
# 2026-12-17 on the owner's PC at 12 client shapes from 1000x1000 to 1920x540: each building
# within 0.5 px of the centre anchor; its Map button keeps to the left edge, its X to the
# top-right corner). The thirds rule anchored the alchemist's point left and bottom: off the
# building at 1920x810, 1280x960 and 1920x540, where the alchemist never opened. The other
# buildings keep the thirds rule until their own screens are measured (BACKLOG).
TOWN_ALCHEMIST = Point(511, 837, ANCHOR_CENTER)  # :8


# The orange "Speed up" button of a running experiment is the same button whether it costs
# gems or is free (under 3 minutes left): only the purple gem icon tells them apart. The AHK
# probe (ORANGE_1 in the button rect) took the paid one for free and clicked it, which opened
# the "Spend gem confirmation" dialog and blocked the next clicks (Qualitas, 2026-09-11).
# Measured on the owner's client: paid button 7762 orange and 715 purple px of 12950 in the
# body rect; an idle slot (green start button) 48 orange and 0 purple.
ALCHEMY_BUTTON_ORANGE_MIN = 0.15  # share of the body that must be orange: a Speed up button
# Share of the body allowed to be gem purple: the icon covers 715 / 12950 (5.5 %), a free or
# idle button none. A share holds at every client size (60 px was the 1920x1009 value).
ALCHEMY_BUTTON_GEM_SHARE_MAX = 60 / 12950
# Where the pointer rests while the slots are read: where the click on the building leaves
# it (the alchemist's cauldron), off every slot button (302 good free reads from there), left
# of the panel at every client shape (both are centred).
ALCHEMY_PARK = TOWN_ALCHEMIST
# The alchemist's panel is centred on the client, across and down (measured 2026-12-17 on the
# owner's PC at 12 client shapes from 1000x1000 to 1920x540: its frame, title, buttons and
# boxes within 0.6 px of the centre anchor; its X and the counters above it keep to the
# top-right corner). Every slot entry, the button's body included, takes that anchor; the
# thirds rule had anchored Dragon Blood's to the centre and Strange Dust's and Exotic Coins' to
# the right, the markers to the centre row and the buttons to the bottom one, places that part
# off the 1920:1009 shape (on a 3440x1440 screen Strange Dust's start point fell on Exotic
# Coins' button).
ALCHEMY_ANCHOR = ANCHOR_CENTER


@dataclass(frozen=True)
class AlchemySlot:
    name: str
    not_running: Probe  # yellow marker when the slot is idle
    complete: Probe  # green "collect"
    free: Probe  # orange "free to complete"
    in_progress: Probe  # brown timer: more than 3 minutes remaining
    collect: Point
    start: Point
    button: tuple[int, int, int, int] = (0, 0, 0, 0)  # body of the slot's button (see below)


ALCHEMY_SLOTS = (
    AlchemySlot(
        "Dragon Blood",
        Probe(928, 519, 948, 535, 0xFFC700, 3, "alch_blood_idle", ALCHEMY_ANCHOR),
        Probe(985, 746, 1037, 792, GREEN_BUTTON, 3, "alch_blood_done", ALCHEMY_ANCHOR),
        Probe(969, 742, 1026, 756, ORANGE_1, 3, "alch_blood_free", ALCHEMY_ANCHOR),
        Probe(1007, 735, 1030, 766, 0x916A38, 3, "alch_blood_running", ALCHEMY_ANCHOR),
        Point(949, 777, ALCHEMY_ANCHOR),
        Point(951, 771, ALCHEMY_ANCHOR),
        (848, 755, 1033, 825),
    ),
    AlchemySlot(
        "Strange Dust",
        Probe(1274, 515, 1298, 537, 0xFFC700, 3, "alch_dust_idle", ALCHEMY_ANCHOR),
        Probe(1336, 748, 1386, 789, GREEN_BUTTON, 3, "alch_dust_done", ALCHEMY_ANCHOR),
        Probe(1336, 748, 1386, 789, ORANGE_1, 3, "alch_dust_free", ALCHEMY_ANCHOR),
        Probe(1346, 734, 1373, 766, 0x916A38, 3, "alch_dust_running", ALCHEMY_ANCHOR),
        Point(1286, 786, ALCHEMY_ANCHOR),
        Point(1286, 786, ALCHEMY_ANCHOR),
        (1196, 755, 1381, 825),
    ),
    AlchemySlot(
        "Exotic Coins",
        Probe(1622, 518, 1645, 538, 0xFFC700, 3, "alch_coin_idle", ALCHEMY_ANCHOR),
        Probe(1679, 748, 1735, 796, GREEN_BUTTON, 3, "alch_coin_done", ALCHEMY_ANCHOR),
        Probe(1679, 748, 1735, 796, ORANGE_1, 3, "alch_coin_free", ALCHEMY_ANCHOR),
        Probe(1699, 737, 1723, 767, 0x916A38, 3, "alch_coin_running", ALCHEMY_ANCHOR),
        Point(1632, 772, ALCHEMY_ANCHOR),
        Point(1641, 767, ALCHEMY_ANCHOR),
        (1544, 755, 1729, 825),
    ),
)

# --- Research: the library's research tree (game 9.1.1, measured 2026-09-08 on the Mac) ----
# The AHK-era library (two slots with orange "free" / green "done" buttons, blue 0x0D49DE
# nodes matched at variation 0) is gone. The Firestone tab shows a scrolling tree of node
# boxes: dark blue = available (0x2848D8 on the Mac's sRGB capture, 0x0D49DE on Windows),
# light blue = maxed, gold = running (2026-09-28; the tree's own blue background 0x184080 /
# 0x407DD3 is none of them); clicking a node opens a centred popup with a green "Research"
# button (left) and an orange "Complete instantly" gem button (right, never clicked). Two
# slot panels sit at the bottom left: a
# running research shows a progress bar and an orange "Speed up" gem button (never
# clicked), an empty slot reads "Select a firestone research", a finished one is expected
# to show a green button in the same place as "Speed up" (not seen yet).
TOWN_LIBRARY = Point(329, 657)  # Research.ahk:12
RS_FIRESTONE_TREE = Point(1816, 610)  # Firestone tab of the right-hand panel (Research.ahk:18)
RS_TREE_HOVER = Point(1429, 944)  # where the wheel scrolls the tree (ResearchStart.ahk:5)
# Where the pointer rests while the slot strip is read: the empty top bar right of the tree
# title ("Tree XIII" and its arrows end near x 1150), no widget under it. RS_TREE_HOVER lands
# on slot 2's button at 16:9 and a hovered button is drawn lighter.
RS_PARK = Point(1300, 60, (CENTER, TOP))
# One notch moves the tree 56 logical px (WheelDown = further right; measured 2026-09-26 and
# 2026-09-28, 1920x1009: 12 notches = 672 px on all thirteen trees, each 2478 px from its start
# to its end). The scan stops every RS_SCAN_NOTCHES from the start, so every box's icon is whole
# and clear of the right-hand panel at one stop at least (an icon is whole anywhere in a 1576 px
# wide stretch of the view; the first two columns only show at the tree's start).
RS_SCAN_NOTCHES = 12
RS_PX_PER_NOTCH = 56
RS_REWIND_NOTCHES = 48  # more than a whole tree (44 notches): back to its start in one go
# Rows the view shift is measured on (centre-anchored). It starts at x 70: a client
# narrower than the reference (16:9, 16:10) shows nothing left of logical x 63.
RS_TREE_BAND = (70, 300, 1650, 700)
# Where the node boxes are looked for (logical, centre-anchored): up to the right-hand tab
# panel, which starts at x 1728 (right-anchored, RS_TAB_PANEL_X): a box half behind it still
# shows its icon when it starts 110 px before the panel (2026-09-28; the old area ending at
# 1650 cut such icons). The boxes are 383 x 101 (running 105), found as colour blobs of the
# three box colours (vision/research_icons.py) on 6 px cells half filled.
RS_TREE_AREA = (40, 110, 1725, 860)
RS_TAB_PANEL_X = 1728
RS_NODE_MIN_W, RS_NODE_MIN_H = 140, 60
RS_NODE_CELL = 6
RS_NODE_FILL = 0.5
# Tree geometry (2026-09-28, trees I..XIII): the columns are 459.5 px apart (up to 8 px off in
# some trees), column 1 is the left-most box at the tree's start (x 225); a column holds 1, 2
# or 3 boxes whose tops sit on five levels: 224 / 467 / 709 (three boxes), 345 / 588 (two),
# 467 (one). A running box's top is 1 px lower.
RS_COLUMN_PITCH = 459.5
RS_COLUMN1_X = 225
RS_ROW_TOPS = (224, 345, 467, 588, 709)
RS_POPUP_RESEARCH = Probe(700, 690, 900, 716, 0x0EA10C, 20, "rs_popup_research", ANCHOR_CENTER)
RS_POPUP_RESEARCH_BUTTON = Point(800, 704, ANCHOR_CENTER)
RS_POPUP_CLOSE_X = Probe(1215, 200, 1263, 248, DIALOG_RING, 30, "rs_popup_close_x", ANCHOR_CENTER)
RS_POPUP_CLOSE = Point(1239, 224, ANCHOR_CENTER)
# Game 9.1.3a (Steam; report VNHYHL, 2026-10-22) draws the popup 132 px shorter, still
# centred: its Research button moved from logical 654..946 x 656..748 to 654..946 x
# 723..816 and its X ring's centre from (1239,217) to (1233,288); the fixed entries above
# read neither ("shows no Research button" for every box). Both are located in these
# bands, which hold both places; the fixed entries stay as the fallback.
RS_POPUP_BUTTON_BAND = (620, 630, 980, 860)
RS_POPUP_BUTTON_MIN_W = 200  # the button is 292 wide; the green effect arrow 74, above
RS_POPUP_X_BAND = (1170, 160, 1300, 340)
RS_POPUP_X_MIN = 40  # the ring is 66 x 66; ring-coloured bits of the tree's icons <= 45 x 9
# Research pressed with no free slot (a finished research not claimed counts as busy): the
# game puts a cream window "Your current research slots are occupied. Wait until a research
# completes." over a dimmed screen; the popup's and the library's close buttons no longer
# read, and the slot panels read empty (owner's game, 2026-10-21, client 1920x1009)
RS_SLOTS_FULL_X = Probe(1346, 331, 1394, 379, DIALOG_RING, 30, "rs_slots_full_x", ANCHOR_CENTER)
RS_SLOTS_FULL_CREAM = Probe(
    1090, 641, 1110, 661, 0xE8D1B7, 25, "rs_slots_full_cream", ANCHOR_CENTER
)
RS_SLOTS_FULL_CLOSE = Point(1370, 355, ANCHOR_CENTER)
# Sky left of the research popup and above the tree's top row: a tap there closes the
# popup (seen 2026-10-09) when its close button does not read
RS_POPUP_OUTSIDE = Point(100, 150, ANCHOR_CENTER)
# Slot panels (bottom-left anchored). The two fixed button zones of 2026-09-08 were measured
# on the Mac's own aspect and missed at 2560x1302: the bot read the running slot as finished
# and clicked its orange "Speed up" gem button (2026-09-09). The buttons are now looked up as
# colour blobs in one strip covering both panels, and the slot is the half the blob falls in;
# within a slot the rightmost blob wins (the button sits at the right end of its panel, right
# of the "Completed" progress bar).
RS_SLOT_STRIP = (60, 880, 1450, 1010)
RS_SLOT_SPLIT = 950  # logical x between the two panels (buttons at ~645 and ~1290)
RS_SLOT_RUNNING = 0xF7A242  # orange "Speed up" button
RS_SLOT_RUNNING_VAR = 30
RS_SLOT_DONE = (GREEN_BUTTON, GREEN_BUTTON_2)  # a green button: claim it
RS_SLOT_DONE_VAR = 25
RS_BUTTON_MIN_W = 40  # logical; the buttons are ~160 wide and 60-105 high
RS_BUTTON_MIN_H = 25
RS_SLOT_COUNT = 2

# --- Meteorite research: the library's Meteorite tab (measured 2026-09-28, Epic 1920x1009) ---
# The tab shows "Tree X" between two arrows, the meteorite counter top right ("1,242" beside
# a meteorite icon) and 13 round nodes joined by lines (vision/meteorite_nodes.py reads them
# from METEORITE_TREE_RECT, wherever they sit). A node opens a centred popup: its round icon
# top left (drawn 1.15 x the node's), name, "Level 6/25", description, effect, and a green
# "Research" button with the meteorite cost under its label ("750"); research is instant.
# Locked nodes were never seen; a popup without the green button is taken as locked.
METEORITE_TAB = Point(1818, 461)  # "Meteorite" tab of the right-hand panel, above Firestone
METEORITE_TREE_RECT = (480, 141, 1460, 986)  # centre-anchored: nodes and labels, no title
# The counter's digits (client x 1645..1704, y 27..48); the meteorite icon's bright pixels at
# x 1604..1606 stay outside. Dimmed under a popup (a "4" scored 0.67): read with none open.
METEORITE_COUNTER_DIGITS = (1616, 50, 1738, 86)  # top-right anchored (token_counter.read)
METEORITE_PARK = Point(1300, 60, (CENTER, TOP))  # empty sky left of the counter, as RS_PARK
# Popup (centre-anchored). Before game 9.1.3a the icon's centre is (708, 351); this rect (read
# until 0.3.34, the crop of the tank fixture) leaves room for the icon window slid +-4 px at
# 1.15 x. The cost's digits sit at client x 965..1025, y 719..741.
METEORITE_POPUP_ICON_RECT = (648, 291, 768, 411)
# Game 9.1.3a (the owner's Epic client from 2026-10-23 ~15:00, report ANHNX9 on Steam at
# 1920x1080) draws the icon alone, without its disc and ring, 1.43 x the node's and centred at
# (708, 336): read in the rect above, no reference came within 40 (Raining Gold's popup 40.5,
# All Attributes' 41.0; limit 10), every popup was "an unknown research", nothing bought. The
# frame, the X (ring 1206..1269 x 264..327), the Research button (830..1089 x 690..783) and its
# cost did not move. Both icons are read in this band: (x, y, size x the node's icon) of each.
METEORITE_POPUP_ICON_BAND = (636, 264, 780, 420)
METEORITE_POPUP_ICONS = ((708, 351, 1.15), (708, 336, 1.43))  # before 9.1.3a, 9.1.3a
METEORITE_POPUP_COST = (940, 743, 1075, 779)
# The button's lower band (the cost's background) is GREEN_BUTTON, logical y 740..779; the
# label's band above it is darker (42, 116, 39). The green effect arrow sits at y ~631.
METEORITE_POPUP_RESEARCH = Probe(
    845, 745, 1075, 775, GREEN_BUTTON, 20, "meteorite_popup_research", ANCHOR_CENTER
)
METEORITE_POPUP_RESEARCH_BUTTON = Point(960, 736, ANCHOR_CENTER)
# The popup's close button: an orange disc (255, 96, 10) at logical x 1206..1269 with a cream
# cross (255, 249, 205) at x 1221..1256, y 277..311. Both are required: neither probe fires on
# the captures of trees I..X without a popup (a node can sit under that spot).
METEORITE_POPUP_X = Probe(1234, 292, 1242, 300, 0xFFF9CE, 30, "meteorite_popup_x", ANCHOR_CENTER)
METEORITE_POPUP_X_RING = Probe(
    1208, 290, 1213, 302, DIALOG_RING, 30, "meteorite_popup_x_ring", ANCHOR_CENTER
)
METEORITE_POPUP_CLOSE = Point(1238, 296, ANCHOR_CENTER)

# --- Guild.ahk ------------------------------------------------------------------------------
MAIN_GUILD_ICON = Point(1857, 481)  # :12
# The guild map and its dialogs are centred (like the world map): at 16:9 every entry below
# must be anchored to the centre (measured on macOS 2026-09-06: the expeditions bell sat 47 px
# left of the left-anchored rect).
GUILD_EXPEDITION_DOT = Probe(
    450, 410, 380, 490, RED_DOT, RED_DOT_VAR, "guild_expedition_dot", (CENTER, CENTER)
)  # :17 (inverted)
GUILD_EXPEDITIONS = Point(308, 406, (CENTER, CENTER))  # :20
GUILD_EXPEDITION_START = Point(1321, 331, (CENTER, CENTER))  # :24
GUILD_PTREE_ENTRY = Point(1560, 366, (CENTER, CENTER))  # :58
GUILD_SHOP = Point(639, 263, (CENTER, CENTER))  # :72
GUILD_SHOP_SUPPLIES = Point(141, 790, (CENTER, CENTER))  # :77
# Guild.ahk:81-84 probed the teal card colour 0x1EA569 in (764,617)-(869,653) and clicked
# (716,637). Since the 2026 layout the "Free pickaxes" card has its green Claim button at the
# bottom, logical (590,723)-(835,766) (measured 2026-09-04).
GUILD_AXE_READY = Probe(620, 730, 800, 760, GREEN_BUTTON, 3, "guild_axe_ready", (CENTER, CENTER))
GUILD_AXE_CLAIM = Point(714, 747, (CENTER, CENTER))
GUILD_AXE_BUTTON = (590, 723, 835, 766)  # the Claim of the "Free pickaxes" card (gem check)
GUILD_CRYSTAL = Point(1646, 928, (CENTER, CENTER))  # :93
GUILD_CRYSTAL_HIT_READY = Probe(
    1101, 904, 1075, 946, GREEN_BUTTON, 3, "guild_crystal_hit", (CENTER, CENTER)
)  # :97 (inverted)
GUILD_CRYSTAL_HIT = Point(957, 896, (CENTER, CENTER))  # :100
GUILD_CRYSTAL_PARK = Point(
    300, 950, (CENTER, CENTER)
)  # mouse parking spot away from the hit button
GUILD_PICKAXE_COUNTER = (1590, 51, 1710, 91)  # logical rect of the pickaxe counter digits
# The digits alone (read as a number, top-right anchored): the rect above also holds the
# box's bright bottom edge (y 85), open sky (y 86-91) and the pickaxe handle, whose redraws
# counted a hit the game had ignored (owner, 2026-09-24: 15 counted, 14 made). Read live
# 2026-09-24: 246 at every anchor on the 1920x1009 client.
GUILD_PICKAXE_DIGITS = (1605, 53, 1705, 83)
GUILD_NOTIF_1 = Point(1056, 487)  # :109
GUILD_NOTIF_2 = Point(230, 667)  # :114

# --- Awaken.ahk -----------------------------------------------------------------------------
AWAKEN_GREEN = 0x0A9F05
AWAKEN_DOT = Probe(1107, 745, 1367, 944, RED_DOT, RED_DOT_VAR, "awaken_dot")  # :8
AWAKEN_OPEN = Point(1192, 847)  # :11
AWAKEN_X1 = Point(1577, 400)  # :39
AWAKEN_BUTTON_ORANGE = Probe(1600, 566, 1845, 612, 0xF4A044, 1, "awaken_button_orange")  # :43
AWAKEN_BUTTON_GREEN = Probe(1600, 566, 1845, 612, AWAKEN_GREEN, 1, "awaken_button_green")  # :150
AWAKEN_BUTTON = Point(1725, 582)  # :152
AWAKEN_AUTO_READY = Probe(1650, 955, 1900, 1015, AWAKEN_GREEN, 1, "awaken_auto_ready")  # :54
AWAKEN_AUTO = Point(1774, 993)  # :146
AWAKEN_MULTIPLIERS = (  # :49-141 x160, x80, x40, x20, x10, x5, x2, x1 (probe, button)
    (Probe(1825, 632, 1910, 692, AWAKEN_GREEN, 1, "awaken_x160"), Point(1872, 666)),
    (Probe(1727, 632, 1815, 692, AWAKEN_GREEN, 1, "awaken_x80"), Point(1772, 666)),
    (Probe(1630, 632, 1716, 692, AWAKEN_GREEN, 1, "awaken_x40"), Point(1679, 666)),
    (Probe(1535, 632, 1615, 692, AWAKEN_GREEN, 1, "awaken_x20"), Point(1577, 666)),
    (Probe(1825, 365, 1910, 423, AWAKEN_GREEN, 1, "awaken_x10"), Point(1872, 400)),
    (Probe(1727, 365, 1815, 423, AWAKEN_GREEN, 1, "awaken_x5"), Point(1772, 400)),
    (Probe(1630, 365, 1716, 423, AWAKEN_GREEN, 1, "awaken_x2"), Point(1679, 400)),
    (Probe(1535, 365, 1615, 423, AWAKEN_GREEN, 1, "awaken_x1"), Point(1577, 400)),
)

# --- Chaos.ahk ------------------------------------------------------------------------------
CHAOS_DOT = Probe(1525, 695, 1555, 725, RED_DOT, RED_DOT_VAR, "chaos_dot")  # :8
CHAOS_OPEN = Point(1410, 625)  # :10
CHAOS_AUTO = Point(1740, 980)  # :13 (Auto/Manual toggle; NOT used by the rework, see chaos.py)
# Rework (2026-09-04): manual hits with free tokens only. Hit button at client (960,855),
# token icon inside it at client (905..955, 880..920); colours measured on captures.
CHAOS_HIT = Point(960, 886)
CHAOS_HIT_READY = Probe(850, 865, 1070, 905, GREEN_BUTTON, 3, "chaos_hit_ready")
CHAOS_HIT_ICON_PAID = Probe(905, 911, 955, 951, 0xA54510, 12, "chaos_hit_icon_paid")
# The Hit button is grey for a few seconds after a hit (the battle animation) and green
# again once the rift is reopened. Staying grey with a free token loaded is a known game
# bug that only a restart clears (owner, 2026-09-10): the button is waited for twice,
# with a reopening in between, before that conclusion.
CHAOS_HIT_WAIT_MS = 20000
CHAOS_HIT_ICON_FREE = Probe(905, 911, 955, 951, 0x3182C6, 16, "chaos_hit_icon_free")
# Free moonstone counter, top bar left of the paid-medal counter (the moon icon at x
# 1379-1409 left out). Captures read 10 / 9 / 8 / 7 / 0 through a day, 9 already during the
# battle of a hit; live 2026-09-24: 0 (paid counter 93 beside it).
CHAOS_FREE_COUNTER = (1420, 49, 1530, 83)
# Rift shop (books), measured 2026-09-04: Shop button right column with its bell, Supplies
# entry in the shop's left menu with its bell, green price button of the "Tome of power" card.
RIFT_SHOP = Point(1815, 721)
RIFT_SHOP_BELL = Probe(1865, 641, 1895, 671, RED_DOT, RED_DOT_VAR, "rift_shop_bell")
RIFT_SUPPLIES = Point(115, 587)
RIFT_SUPPLIES_BELL = Probe(190, 538, 220, 568, RED_DOT, RED_DOT_VAR, "rift_supplies_bell")
RIFT_BOOKS_READY = Probe(580, 775, 770, 808, GREEN_BUTTON, 3, "rift_books_ready")
RIFT_BOOKS_BUY = Point(675, 792)
RIFT_BOOKS_PARK = Point(300, 950)
# "You need N more Dark rune" pop-up: the price button stays green when unaffordable, so the
# pop-up's green OK button (client (805,595)-(1100,672)) is the stop signal.
RIFT_NEED_MORE_OK_READY = Probe(860, 640, 1040, 690, GREEN_BUTTON, 3, "rift_need_more_ok")
RIFT_NEED_MORE_OK = Point(952, 664)

# --- PTree.ahk ------------------------------------------------------------------------------
PTREE_OPEN = Point(1823, 945)  # :8
PTREE_CONFIRM = Point(960, 680)  # :18
PTREE_UPGRADE = Point(1760, 561)  # :22 (clicked twice)
PTREE_NODES = (  # (setting name, node position) in AHK order
    ("AttDmg", Point(365, 313)),
    ("AttHp", Point(512, 276)),
    ("AttArm", Point(687, 367)),
    ("Energy", Point(353, 492)),
    ("Mana", Point(511, 442)),
    ("Rage", Point(687, 534)),
    ("Miner", Point(858, 199)),
    ("Battle", Point(1061, 205)),
    ("MainAtt", Point(957, 365)),
    ("Prest", Point(963, 536)),
    ("Fire", Point(860, 696)),
    ("Gold", Point(1059, 701)),
    ("Level", Point(849, 866)),
    ("Guard", Point(1063, 867)),
    ("Fist", Point(1235, 369)),
    ("Prec", Point(1399, 276)),
    ("Magic", Point(1567, 320)),
    ("Tank", Point(1233, 535)),
    ("Damage", Point(1404, 440)),
    ("Heal", Point(1572, 492)),
)

# --- LiberationMissions.ahk / LiberationInProgressCheck.ahk ---------------------------------
LIB_DOT = Probe(1873, 920, 1900, 954, RED_DOT, RED_DOT_VAR, "lib_dot")  # :9
LIB_OPEN = Point(1800, 982)  # :11
LIB_TAB = Point(697, 788)  # :19
LIB_ALREADY_DONE = Probe(1723, 51, 1797, 123, 0xFF4805, 10, "lib_already_done")  # :34
LIB_MISSIONS_PAGE2 = (  # after 70 wheel-downs: 319, 190, 155, 110, 80 stars
    Point(1583, 755),
    Point(1191, 755),
    Point(791, 755),
    Point(412, 755),
    Point(133, 748),
)
LIB_MISSIONS_PAGE1 = (  # after 63 wheel-ups: 60, 40, 20, 10, 5 stars
    Point(1688, 755),
    Point(1291, 755),
    Point(900, 755),
    Point(517, 755),
    Point(157, 758),
)
LIB_DUNGEON = Point(1223, 794)  # :188
# The two daily-mission screens are a horizontal row of cards; the wheel scrolls it (measured
# 2026-09-09: 10 notches move it by about one card). Only a card with something to do carries
# a green button, so the row is scanned instead of clicking fixed card positions.
LIB_CARD_AREA = (130, 211, 1780, 861)
LIB_ROW_HOVER = Point(960, 500)  # over the row, where the wheel scrolls it
LIB_SCROLL_STEP = 8
LIB_SCROLL_TO_START = 40  # enough notches to reach the first card
LIB_DUNGEON_120 = Point(1149, 763)  # :194
LIB_DUNGEON_70 = Point(768, 762)  # :209
LIB_DONE = Probe(990, 703, 1059, 737, GREEN_BUTTON, 10, "lib_done")  # InProgressCheck:5
LIB_DONE_CLAIM = Point(967, 744)  # :7
LIB_HOVER = Point(1650, 500)  # :14

# --- MapRedeem.ahk --------------------------------------------------------------------------
MR_FREE_RESET = Probe(221, 878, 277, 891, ORANGE_2, 3, "mr_free_reset")  # :13
MR_FREE_RESET_BUTTON = Point(173, 918)  # :15
# the whole "Refresh Now" button (owner's map, 2026-10-22: orange, a gem and "120")
MR_REFRESH_RECT = (95, 869, 297, 976)
MR_NO_MISSIONS = Probe(117, 249, 208, 334, 0x1452B4, 3, "mr_no_missions")  # :25
MR_MISSION_DONE = Probe(207, 305, 244, 348, GREEN_BUTTON, 3, "mr_mission_done")  # :33
MR_FIRST_MISSION = Point(162, 334)  # :35
# The popup that opens (in progress, Mission Rewards) is read by its look, not at the AHK's
# points (vision/mission_popup.py, 2026-10-31).
MR_SECOND_MISSION_NOT_DONE = Probe(205, 443, 242, 484, GREEN_BUTTON, 3, "mr_second_not_done")  # :71
MR_RESET_AVAILABLE = Probe(104, 878, 300, 977, 0xED00EF, 3, "mr_reset_available")  # :92
MR_RESET_BUTTON = Point(200, 930)  # :102
MR_RESET_CONFIRM = Point(961, 675)  # :108

# --- ClaimCampaign.ahk ----------------------------------------------------------------------
CAMPAIGN_ICON = Point(1857, 606)  # :10
CAMPAIGN_LOCKED = Probe(997, 310, 1305, 461, 0xF4E0C6, 2, "campaign_locked")  # :15
CAMPAIGN_CLAIM_READY = Probe(187, 926, 246, 990, GREEN_BUTTON, 3, "campaign_claim_ready")  # :21
CAMPAIGN_CLAIM = Point(165, 977)  # :23

# --- HeroUpgrade.ahk ------------------------------------------------------------------------
HU_MILESTONE_MARKER = Probe(1500, 975, 1504, 985, IDLE_TROOP, 3, "hu_milestone_marker")  # :55
HU_MILESTONE_TOGGLE = Point(
    1599, 951
)  # :60 (the "Upgrade x1 / x10 / x100 / Next milestone / max" button)
# Rework 2026-09-05: the button cycles x1 -> x10 -> x100 -> Next milestone -> max -> x1. Its
# state is read from the label text: dark pixels of the text area (logical rect below), column
# profile in 24 buckets of 10 px plus the horizontal extent, compared with these references
# (recorded live at 1920x1009).
HU_MODE_TEXT = (1480, 949, 1720, 999)
HU_MODE_ORDER = ("x1", "x10", "x100", "next", "max")
HU_MODE_PARK = Point(1200, 600)
# 2026-09-06: the classic references were recorded one click behind the cycle (the label
# of each state was the previous one, verified live on the Mac: "Upgrade max" matched the
# entry then called "next" with a distance of 0.03); keys re-labelled, values unchanged.
HU_MODE_SIGNATURES = {
    "x10": (
        (30, 211),
        (
            0.0,
            0.0,
            0.0,
            0.069,
            0.052,
            0.073,
            0.047,
            0.077,
            0.059,
            0.048,
            0.043,
            0.056,
            0.053,
            0.061,
            0.057,
            0.028,
            0.03,
            0.047,
            0.064,
            0.05,
            0.073,
            0.014,
            0.0,
            0.0,
        ),
    ),
    "x100": (
        (19, 222),
        (
            0.0,
            0.004,
            0.058,
            0.05,
            0.064,
            0.041,
            0.07,
            0.049,
            0.039,
            0.038,
            0.049,
            0.049,
            0.053,
            0.054,
            0.02,
            0.028,
            0.039,
            0.058,
            0.045,
            0.064,
            0.047,
            0.065,
            0.017,
            0.0,
        ),
    ),
    "next": (
        (11, 230),
        (
            0.0,
            0.066,
            0.062,
            0.044,
            0.034,
            0.05,
            0.033,
            0.043,
            0.023,
            0.047,
            0.047,
            0.048,
            0.054,
            0.039,
            0.038,
            0.054,
            0.045,
            0.036,
            0.055,
            0.04,
            0.042,
            0.042,
            0.055,
            0.001,
        ),
    ),
    "max": (
        (23, 218),
        (
            0.0,
            0.0,
            0.058,
            0.06,
            0.058,
            0.053,
            0.059,
            0.066,
            0.042,
            0.032,
            0.068,
            0.044,
            0.07,
            0.043,
            0.042,
            0.014,
            0.053,
            0.05,
            0.041,
            0.068,
            0.031,
            0.047,
            0.0,
            0.0,
        ),
    ),
    "x1": (
        (40, 200),
        (
            0.0,
            0.0,
            0.0,
            0.0,
            0.077,
            0.064,
            0.082,
            0.052,
            0.089,
            0.063,
            0.059,
            0.048,
            0.07,
            0.06,
            0.073,
            0.063,
            0.033,
            0.03,
            0.059,
            0.068,
            0.009,
            0.0,
            0.0,
            0.0,
        ),
    ),
}

HERO_UPGRADE_SLOTS = (  # (setting, probe rect, click point) in AHK order
    ("UpgradeSpecial", (1874, 207, 1889, 249), Point(1670, 205)),
    ("UpgradeH5", (1868, 880, 1885, 912), Point(1670, 873)),
    ("UpgradeH4", (1864, 770, 1889, 802), Point(1670, 772)),
    ("UpgradeH3", (1866, 654, 1889, 693), Point(1670, 650)),
    ("UpgradeH2", (1866, 545, 1885, 584), Point(1670, 539)),
    ("UpgradeH1", (1862, 434, 1888, 469), Point(1670, 427)),
    ("UpgradeGuardian", (1869, 319, 1890, 352), Point(1670, 317)),
)

# --- Main screen, "new adventure style" (measured 2026-09-05, client y + 31 = logical) --------
# Right column of icons (Town, Map, Guild, Shop, Events, Battle pass) at client x 1862, bells at
# the icon's top-right (+38, -30, seen on the Map icon); bottom row Sale / Bag / Fellowship /
# Party at client y 790; hero cards at client y 925, orange 0xFCAC47 card = upgradable, grey
# 0xB7B7B7 = not; blue 0x1089FF "Upgrade x1" mode button bottom right.
NS_STYLE_PROBE = Probe(1640, 946, 1800, 966, 0x1089FF, 6, "ns_style_probe")
# The same button while the pointer hovers it (lighter blue, measured 2026-09-06): with the
# mouse left on it the style probe missed and a whole run went on in the classic layout.
NS_STYLE_PROBE_HOVER = Probe(1640, 946, 1800, 966, 0x54D9F7, 12, "ns_style_probe_hover")
NS_OPTIONS_CLOSE = Point(1725, 116)  # X of the Options dialog (BigClose only hits the gear)
# The mail icon keeps 468 canvas px between its centre and the client's bottom edge: at
# 1600x1000 and 1400x1009 (taller than 16:9) the thirds rule's centre anchor put the click 47
# and 108 px above it and the bell rect above its badge (2026-12-09); same place at 16:9 and
# wider.
NS_MAIL_ANCHOR: Anchor = (LEFT, BOTTOM)
NS_MAIL_ICON = Point(55, 606, NS_MAIL_ANCHOR)
NS_MAIL_BELL = (20, 560, 115, 650)  # red bell on the mail icon (client x 20-90, y 545-605)
NS_EVENTS_ICON = Point(1862, 681)
NS_EVENTS_BELL = Probe(1885, 636, 1915, 666, RED_DOT, RED_DOT_VAR, "ns_events_bell")
NS_BP_ICON = Point(1862, 811)
NS_BP_BELL = Probe(1885, 766, 1915, 796, RED_DOT, RED_DOT_VAR, "ns_bp_bell")
NS_SHOP_ICON = Point(1862, 556)
NS_SHOP_BELL = Probe(1885, 511, 1915, 541, RED_DOT, RED_DOT_VAR, "ns_shop_bell")
NS_GUILD_ICON = Point(1862, 431)
NS_BAG_ICON = Point(1455, 821)
NS_MAP_ICON = Point(1862, 351)  # right column of the new-style main screen, under Town
# The bag opens as a panel anchored at the top right (X at client 1868,68; tabs backpack /
# scroll / chests / gems at client x 1487, y 100 / 190 / 285 / 370; chest grid rows at client
# y 180-700). The chest dialog is the same as in classic but its own X (client 1413,55) is
# used instead of BigClose, which would hit the panel's X in this layout.
NS_BAG_CLOSE = Point(1868, 99)
NS_BAG_CHESTS_TAB = Point(1487, 316)
NS_CHEST_GRID = (1543, 150, 1887, 760)
NS_CHEST_DIALOG_CLOSE = Point(1413, 86)
# Chest dialog of the new style (Windows 1920x1009, 2026-09-07): x1 / x10 / x50 in one row,
# a third of a button further left than the classic dialog (the classic probes read x10 as
# x1 and x50 as x10, and the bot opened ten chests instead of one).
NS_CHEST_OPEN_BUTTONS = (  # (probe, button): 50, 10, 1
    (Probe(1115, 790, 1295, 850, GREEN_BUTTON, 1, "ns_chest_open_50"), Point(1205, 821)),
    (Probe(870, 790, 1050, 850, GREEN_BUTTON, 1, "ns_chest_open_10"), Point(960, 821)),
    (Probe(625, 790, 805, 850, GREEN_BUTTON, 1, "ns_chest_open_1"), Point(715, 821)),
)
# Row of the dialog's open buttons: with fewer than three (a Lunar chest x3 shows x1 / x3
# only, centred) the fixed points miss, so the green rectangles are located in this row
# and the rightmost one (the largest count) is clicked.
NS_CHEST_BUTTON_ROW = (600, 781, 1320, 861)
NS_CHEST_BUTTON_MIN_W = 100  # logical px: a button is about 195 wide
# Result screen (loot cards): the "open more" x1 / x10 / x50 buttons are stacked in the
# bottom-right corner and an orange X sits top right; both only draw once the opening
# animation ended (5.5 s for one chest). Waiting for them is waiting for the animation.
NS_CHEST_RESULT_OPEN_MORE = Point(1795, 966)  # x50
NS_CHEST_RESULT_OPEN_MORE_READY = Probe(1775, 945, 1815, 985, GREEN_BUTTON, 1, "ns_chest_more")
NS_CHEST_RESULT_CLOSE = Point(1845, 86)
# tight variation: the bag panel's own X, 10 px away, is 0xFFF0C0
NS_CHEST_RESULT_CLOSE_X = Probe(1842, 83, 1848, 89, 0xFFF9CD, 6, "ns_chest_result_x")
CHEST_ANIMATION_TIMEOUT_MS = 90000  # fifty chests take a while
NS_MODE_BUTTON = Point(1720, 981)
NS_MODE_TEXT = (1630, 946, 1810, 1016)  # white text on the blue button (shape only: the
# rect is re-centred on the button found in NS_MODE_SEARCH, see hero_upgrade.find_mode_button)
NS_MODE_SEARCH = (1500, 880, 1919, 1039)  # bottom-right corner where the blue button sits
NS_MODE_PARK = Point(1200, 600)
NS_HERO_CARDS = tuple(  # (setting, orange-border probe, click point), left to right
    (setting, Probe(x - 60, 893, x + 60, 903, ORANGE_2, 8, f"ns_card_{setting}"), Point(x, 956))
    for setting, x in (
        ("UpgradeH1", 165),  # leader (leftmost card)
        ("UpgradeH2", 620),
        ("UpgradeH3", 800),
        ("UpgradeH4", 980),
        ("UpgradeH5", 1160),
        ("UpgradeGuardian", 1340),
        ("UpgradeSpecial", 1520),
    )
)
NS_MODE_SIGNATURES = {  # (extent, profile) of the label's last line, logical units, 2026-09-06
    "x1": (
        (76, 102),
        [
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.133,
            0.381,
            0.287,
            0.199,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        ],
    ),
    "x10": (
        (65, 113),
        [
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.077,
            0.204,
            0.155,
            0.186,
            0.265,
            0.112,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        ],
    ),
    "x100": (
        (55, 123),
        [
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.057,
            0.134,
            0.128,
            0.109,
            0.181,
            0.123,
            0.182,
            0.086,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        ],
    ),
    "next": (
        (18, 161),
        [
            0.0,
            0.016,
            0.073,
            0.071,
            0.071,
            0.089,
            0.062,
            0.065,
            0.061,
            0.06,
            0.068,
            0.076,
            0.059,
            0.064,
            0.067,
            0.088,
            0.009,
            0.0,
        ],
    ),
    "max": (
        (59, 120),
        [
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.006,
            0.172,
            0.168,
            0.132,
            0.215,
            0.125,
            0.18,
            0.002,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        ],
    ),
}

# --- RestartGameRoutine.ahk -----------------------------------------------------------------
RESTART_HOVER = Point(900, 900)  # :56
RESTART_START_BUTTON = Probe(845, 860, 1080, 937, GREEN_BUTTON_2, 3, "restart_start_button")  # :58

# --- Main loop (firestone-bot.ahk) ------------------------------------------------------------
END_OF_CYCLE_PARK = Point(947, 755)  # MouseMove before the end-of-cycle delay

# --- MapStart.ahk ---------------------------------------------------------------------------
MAP_TROOP_IDLE = Probe(1175, 996, 1187, 1012, IDLE_TROOP, 10, "map_troop_idle")  # :179
# The start popup and its Start (AHK :170-172) are read by their look
# (vision/mission_popup.py, 2026-10-31). The missions are found by their duration labels
# (features/map_detect.py, MAP_DETECT_* below). MapStart.ahk's fixed list of mission points
# (MAP_MISSION_GROUPS at the end of this section), a setting up to 0.3.36 ("coordinates
# mode"), is only the automatic fallback on a map drawn too small for its labels to be read
# (map_start.DETECT_MIN_SCALE; owner, 2026-10-31: "fix detection, coordinates as a fallback").
# Every drag of the map (the alignment, the search beyond the edges, the fallback's north-edge
# points) starts on open sea south-west of Ebony Jungle (centre anchor): a drag from there
# moves the map by exactly its length, and back (measured 2026-09-05).
MAP_DRAG_FROM = (350, 631)
# The fallback's missions on the north edge of the map (2026-09-05): in a 1920x1009 client the
# centred map loses ~35 px at the top and bottom compared with the 1920x1080 canvas, so an icon
# whose centre is above logical y 100 is hidden behind the HUD (only its pin / timer shows)
# and a click there hits the squad counter. Such points are reached by dragging the map down by
# MAP_NORTH_DRAG_DY (verified to move the map by exactly that amount and back), clicking, then
# dragging back.
MAP_NORTH_DRAG_LIMIT = 100  # logical y below which a point needs the drag
MAP_NORTH_DRAG_DY = 80
# Map alignment (features/map_align.py, measured 2026-09-06): zoom slider bottom right, its
# knob's dark rim scanned on a row above the track; home = default zoom (knob at the left
# end). The mouse wheel over the map zooms (about 1.6 px of knob per notch); 30 notches down
# reach the minimum from any zoom. Landmark = the "World of Alandria" title on open sea,
# compared at half resolution with vision/map_landmark.json within +-100 logical px.
MAP_ZOOM_KNOB_ROW = (1340, 981, 1620, 985)
MAP_ZOOM_KNOB_HOME = 1374
MAP_ZOOM_TOLERANCE = 6
MAP_ZOOM_OUT_NOTCHES = 30
MAP_WHEEL_CENTRE = Point(960, 520, ANCHOR_CENTER)
MAP_LANDMARK_RECT = (310, 765, 489, 847)  # centre anchor
MAP_LANDMARK_SCALE = 0.5
MAP_LANDMARK_SEARCH = 100
# The wide search covers a map left dragged up by MAP_DETECT_SCROLL (the south-edge search cut
# short). Dragged down by as much, the landmark lies under the bottom HUD, out of any search:
# map_align drags the map up once and looks again (review of 8558a26, 2026-10-31).
MAP_LANDMARK_SEARCH_WIDE = 260
# Mission detection (features/map_detect.py): the map area searched for duration labels
# (HUD panels, the zoom slider and the buttons excluded) and the label-to-icon distance.
# Its top reaches just under the HUD counters (squads, honor, gems: client y 15..55 at
# 1920x1009): a mission on an island at the north edge keeps its label there even with the map
# dragged down by MAP_DETECT_SCROLL (Doomfire Island, report G8N62Y 2026-10-30: "4:24:32" at
# client y 89, above the old top 160 = client 129; the bot searched the map in vain every
# cycle for hours). The avatar block at the top left (rank title, XP numbers) is left out
# (labels left of and above MAP_DETECT_AVATAR, top-left anchored), and so is a mission whose
# icon would be clicked above MAP_DETECT_HUD_BOTTOM: the click would land on a counter, or
# left of and above MAP_DETECT_INFO: on the green "i" beside the rank title (logical
# 565..630 x 43..108, top-left anchored; a map left 74..86 px too high put a label there).
# The counters' buttons take clicks below what they draw (client y 14..56 at 1920x1009, the
# honor "+" at x 1504..1547, the gems "+" at 1714..1756): a click at client y 63 under the
# squads counter opened the Squad popup (captures/map_pin_63.png), and a shadow mission's
# click opened the shop instead ("both are quite close to each other", a player,
# 2026-12-15; an icon label-detected at the "2 Squad" point (1533, 98) of the map in place
# sits at client y 67, 11 px under the honor "+"; the fixed list, used only under 706 px
# tall, drags it 80 px down first and clicks it at y 147). Since 2026-12-15 the icon is
# clicked 21 px under the counters at least (logical 108, client y 77; 92 before); one
# above is found in the pass with the map dragged down, 220 px lower: the north edge's
# Doomfire icon there is at client y 215 on the owner's map in place (docs/MEASUREMENTS.md).
# Report G8N62Y's map was fitted (0.934) and 180 px above its place, its alignment off for
# that run: its icon showed at client y 72 in that pass (guard 78 at 1920x1017) and is now
# left while the alignment stays off (aligned, about y 250; review of 2026-12-15, BACKLOG).
MAP_DETECT_AREA = (100, 96, 1700, 960)
MAP_DETECT_AVATAR = (560, 180)
MAP_DETECT_HUD_BOTTOM = 108
MAP_DETECT_INFO = (650, 112)
MAP_LABEL_TO_ICON = 18
# How far (logical px) the map is dragged to reveal the missions hidden beyond the top /
# bottom edge when idle troops remain (owner, 2026-09-06).
MAP_DETECT_SCROLL = 220
# World-map mission points (x, y) per category, AHK order: the fallback's fixed list
# (map_start, a map drawn too small for detection), clicked in the order of this dict (the AHK
# bot's default category order Priority1..5; no setting since 2026-10-31). Measured on a
# canvas-scaled map at its default zoom and position (map_align puts it there and measures its
# scale).
MAP_MISSION_GROUPS: dict[str, tuple[tuple[int, int], ...]] = {
    "2 Squad": (
        (384, 1009),  # Pirate Cove
        (484, 920),  # Dragon Island
        (543, 1032),  # Hydra
        (633, 576),  # Dragon's Cave
        (616, 204),  # Frostfire Gorge
        (1150, 340),  # Irongard's Harbor
        (883, 460),  # Lake's Terror
        (1130, 546),  # Collect The Bounty
        (836, 1039),  # Open Sea
        (970, 810),  # Orc Lieutenant
        (1486, 770),  # Ships On Fire
        (1255, 853),  # Trade Route
        (1533, 98),
        (1608, 119),
        (1534, 123),
        (1440, 140),
        (1207, 32),
        (1290, 99),
        (1177, 35),
        (1104, 43),
        (1300, 26),  # Eastrock volcano island, north edge (timed mission, hidden; 2026-09-05)
        (
            484,
            166,
        ),  # Frostfire north-west, "Visit the Northern Tribes" (2 squads, timed; 2026-09-04)
    ),
    "War": (
        (672, 423),  # Tipsy Wisp Tavern
        (720, 675),  # Ambush in the Trees
        (780, 845),  # Stop The Pirate Raids
        (812, 637),  # Xandor Dock
        (849, 794),  # Protect The Fishermen
        (910, 759),  # Confront The Orcs
        (929, 609),  # Moonglen's Festival
        (980, 228),  # North Sea
        (1017, 426),  # Recruit Soldiers
        (1055, 780),  # The Pit
        (1145, 626),  # Protect The Shore
        (1152, 969),  # Sea Monsters
        (1224, 312),  # Free The Prisoners
        (1228, 550),  # Forest Rangers
        (1252, 392),  # Mission To Bayshire
        (1326, 798),  # Train Elf Archers
        (1424, 777),  # Chase the Monster
        (1452, 498),  # Defend Mythshore
    ),
    "Medium": (
        (463, 433),
        (460, 670),
        (502, 330),  # Snow Wolves (AHK position)
        (
            445,
            321,
        ),  # Snow Wolves as placed by the game on 2026-09-05 (icon 57 px west of the AHK point)
        (581, 295),  # Expose the Spy
        (671, 755),  # Cursed Bay
        (705, 592),  # The Lost Chapter
        (797, 504),  # Visit the Abbey
        (867, 543),  # Calamindor Ruins
        (1041, 518),  # Silverwood's Militia
        (1044, 676),  # The Resistance of Goldeff
        (1314, 306),  # Firestone Power
        (1340, 545),  # Explore Hinterlands
        (1435, 683),  # Library of Talamer
        (1438, 871),
        (1442, 418),  # Close The Portal
        (1481, 261),  # Dreadland Shore
    ),
    "Short": (
        (556, 500),  # Jungle Terror
        (655, 357),  # The Hombor King
        (712, 517),
        (733, 229),  # Dark Cavern
        (828, 375),  # Riverside
        (874, 664),  # Escort the Merchants
        (884, 233),  # Stormspire Accident
        (1099, 894),  # The Port of Thal Badur
        (1162, 454),  # Find the Librarian
        (1224, 463),  # Dark River
        (1276, 694),  # Border Patrol
        (1297, 193),  # Search For Survivors
        (1357, 429),
        (1364, 646),  # Watchtower
        (1394, 355),  # Retrieve Water Sample
        (1460, 580),  # Search The Shipwreck
    ),
    "Leftover": (
        (923, 369),
        (538, 190),
        (1221, 467),
        (742, 389),
        (967, 547),
    ),
}


# -- account / guild level (progress.py, measured on the Mac 2026-09-06 at 16:9) ---------------
# Logical rects (x1, y1, x2, y2), top-left anchored, read by vision/digits.py.
ACCOUNT_LEVEL_REGION = (80, 130, 145, 178)  # white level number on the avatar, main screen
GUILD_LEVEL_REGION = (193, 122, 480, 152)  # "Guild level 24" bar under the guild name, guild map


# -- generic dialog close button (fast timing waits, 2026-09-06) -------------------------------
# The orange circle with a cream X at the top right of every full-screen dialog (town, guild
# map, shop...). Its centre is cream-white; on the main screen the settings gear sits there
# with a hole in the middle (pink background), so the probe tells "a dialog is open" from
# "main screen". Measured on the Mac (town X centre 255,249,206; gear 225,151,66).
DIALOG_CLOSE_X = Probe(1849, 81, 1858, 90, 0xFFF9CE, 30, "dialog_close_x")
# The character page's X sits lower and left than the other dialogs' (ring at logical
# (1780..1810, 90..118), measured 2026-09-06 in the new style and 2026-09-07 in the classic
# style on a 4K client: same place in both); DIALOG_CLOSE_X never matched there and every
# quests visit was retried.
# ...and on the 16:9 built-in display its orange ring is centred at (1853, 97) (2026-09-08):
# the probe spans the ring at both places (nothing orange there on the main screen).
CHARACTER_CLOSE_X = Probe(1786, 92, 1880, 118, DIALOG_RING, 20, "character_close_x")
# Dialogs whose X sits elsewhere (entry probes for `expect=` / open_screen, measured on the
# Mac 2026-09-06). They look at the orange ring 20 logical px left of the cross centre: the
# cream centre alone matched cream text and icons of the main screen, the orange never does.
# Centred dialogs use the centre anchor.
BAG_CLOSE_X = Probe(
    1888, 93, 1892, 97, DIALOG_RING, 20, "bag_close_x"
)  # right of the cross: the town X is close by
# Classic style: the bag panel sits lower (its X at logical (1870, 259); measured 2026-09-06)
# The ring is centred at (1869, 256) with a hole ~24 px wide on the Mac client, where the
# 4-px rect at x 1888 fell inside the hole and never matched (2026-09-08): the rect now
# spans the ring band (inner to outer edge) right of the cross.
BAG_CLOSE_X_CLASSIC = Probe(1884, 252, 1904, 262, DIALOG_RING, 20, "bag_close_x_classic")
EVENTS_CLOSE_X = Probe(1467, 75, 1471, 79, DIALOG_RING, 20, "events_close_x", ANCHOR_CENTER)
# The battle pass is a centred dialog whose scale does not follow the HUD model: its X ring
# sat at logical x 1857 on the 16:9 Mac client but at 1791..1795 on a 3840x2022 client
# (2026-09-07), so the probe spans both places (nothing orange there on the main screen).
# Kept below y 116: the town's X ring (centre y ~85) reached into a taller rect and passed
# for the battle pass when the town was still open (2026-09-08).
BP_CLOSE_X = Probe(1786, 116, 1866, 136, DIALOG_RING, 20, "bp_close_x")
TAVERN_CLOSE_X = Probe(1293, 248, 1297, 252, DIALOG_RING, 20, "tavern_close_x", ANCHOR_CENTER)


# --- Spend multiplier of the token screens (tavern game, scarab game, arcane crystal, chaos
# rift): a blue "x1" button and a blue "Manual" / "Auto" button in the bottom-right corner,
# the same pair on all four screens (measured 2026-09-16 on the crystal, scarab and tavern
# pages). A click on the multiplier steps it (x1 -> x5 -> ...) and the game remembers it, so
# a player who left x5 made every bot click spend five tokens (Tripl, 2026-09-16). The bot
# puts both back to x1 / Manual before spending anything, and spends nothing when it cannot.
SPEND_MULTIPLIER_LABEL = (1650, 871, 1905, 941)  # "x1", white on blue
SPEND_MULTIPLIER = Point(1777, 906, ANCHOR_BOTTOM_RIGHT)
SPEND_MODE_LABEL = (1650, 951, 1905, 1026)  # "Manual" / "Auto"
SPEND_MODE = Point(1777, 988, ANCHOR_BOTTOM_RIGHT)
SPEND_MANUAL_MIN_WIDTH = 105  # logical px of bright label: "Manual" is 135 wide, "Auto" about 75
SPEND_PARK = Point(1500, 700, ANCHOR_BOTTOM_RIGHT)  # off both buttons (hover lightens them)
