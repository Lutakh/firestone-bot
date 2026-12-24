# Measurements

Facts measured on the owner's gaming machine. Updated as the plan (docs/PYTHON_REWORK_PLAN.md)
progresses. Captures live under `docs/captures/` (PNG, lossless, cropped to the game client area).

## Machine (2026-09-03)

| Item | Value |
|---|---|
| OS | Windows 11 Pro 10.0.26200 |
| Monitor | 1 x 1920x1080, primary, DPI 96 (100 %) |
| Taskbar | bottom, visible, 48 px (working area 1920x1032) |
| Python | 3.12.10 (winget `Python.Python.3.12`, user scope) in `.venv`; 3.13.7 also present |
| Game installs | Steam (`C:\Program Files (x86)\Steam\steamapps\common\Firestone`) and Epic (`C:\Program Files\Epic Games\FirestoneOnlineIdleRPG`) |
| Process name | `Firestone.exe` (same for both stores) |
| Window title | `Firestone` |

## 4.0 capture self-test

Game maximized (Epic build running). `capture_tool` reported, DPI mode `per-monitor-v2`:

| Rect | x | y | w | h |
|---|---|---|---|---|
| Window (outer, incl. invisible 8 px frame) | -8 | -8 | 1936 | 1048 |
| Client | 0 | 23 | 1920 | 1009 |

- Client size 1920x1009 matches the plan's expectation (`REF.w`, `REF.h`).
- Client top is y=23 here, not the y=31 the AHK numbers imply (Windows 10 with a 40 px taskbar:
  1080 - 40 - 1009 = 31). On this Windows 11 machine the taskbar is 48 px, so the maximized
  window is 8 px shorter in outer height and the client starts 8 px higher. The AHK coordinates
  (y 32..1039) therefore point 8 px too low on this machine; the viewport model (client rect
  measured live, logical frame `REF = (0, 31, 1920, 1009)`) absorbs this. To be confirmed by
  `tools/probe_check.py` in 4.1.
- Capture of the client rect renders correctly (BGRA from mss, converted to RGB for PNG).

## 4.1 Reference frame

Tools: `python -m firestone_bot.tools.measure_reference`, `python -m firestone_bot.tools.probe_check`.
Capture: `docs/captures/main_1920x1080_max.png` (+ `.json` sidecar), Epic build, maximized,
main screen, 2026-09-03.

Result: **`REF = (0, 31, 1920, 1009)`** recorded in `vision/atlas.py`.

- Live client rect on this machine: (0, 23, 1920, 1009); `measure_reference` reports
  `client_top_delta_vs_ref = -8`, scale 1.0, offset (0, 0).
- Why y0 = 31 and not 23: the AHK code clicks as low as y = 1039, so on the author's machine the
  client bottom was at 1040 and the top at 1080 - 40 - 1009 = 31 (Windows 10, 40 px taskbar).
  On this Windows 11 machine (48 px taskbar) every AHK y is 8 px too low; the viewport maps
  logical y through `client.y - REF.y`, so it is corrected automatically.
- Cross-check on the capture. Both candidate y0 values land inside the sprites, 8 px apart, so
  this check alone cannot discriminate; the structural argument above decides.

| Atlas item | Logical (AHK) | Screen with y0=31 | Colour there | Comment |
|---|---|---|---|---|
| `BIG_CLOSE` (1851,84) | settings gear on the main screen | (1851,76) | 0xF5CA89 | on the gear |
| `MAIL_ICON` (56,777) | mail envelope | (56,769) | 0xFDCD6B | on the envelope |
| `MAIL_CLAIM_ALL` probe | needs the mail dialog open | | miss (expected) | re-check in 4.4 `check_mail` |
| `MAP_TROOP_IDLE` probe | needs the map screen | | miss (expected) | re-check in the 4.3 smoke test |

- Aspect: the client is 1920x1009, not 16:9. Both machines had the same client size, so the
  content layout is identical; only the screen offset differs.

## 4.2 Scaling behaviour

Captures (`docs/captures/main_*.png`, main screen, Epic build): 1920x1009 maximized (reference),
1600x1000, 1280x720, 960x540, 1280x673 (same aspect as the reference), 1920x1080 fullscreen
(Alt+Enter). Windows were resized with `tools/window_tool.py`.

Measurement: centre of the gold-coin icon (top right), largest connected component of colour
0xF6C21D±40 in the top-right region, client pixels:

| Client | Coin centre | Coin width | Canvas scale `min(w/1920, h/1080)` | Right offset / scale | Top offset / scale |
|---|---|---|---|---|---|
| 1920x1009 | (1594.5, 47.5) | 40 | 0.934 | 348.5 | 50.9 |
| 1600x1000 | (1310.0, 42.5) | 35 | 0.833 | 348.0 | 51.0 |
| 1280x720 | (1047.5, 34.0) | 28 | 0.667 | 348.8 | 51.0 |
| 960x540 | (786.0, 25.0) | 23 | 0.500 | 348.0 | 50.0 |
| 1280x673 | (1064.0, 31.5) | 29 | 0.623 | 346.7 | 50.6 |
| 1920x1080 fullscreen | (1572.0, 51.0) | 43 | 1.000 | 348.0 | 51.0 |

Conclusions:

- **No letterbox.** The UI is a Unity canvas with a 1920x1080 reference and
  `scale = min(client_w / 1920, client_h / 1080)`; widgets are anchored to the screen edges (the
  coin keeps a constant 348 canvas px from the right edge and 51 from the top at every size,
  including the non-16:9 ones). At non-16:9 sizes the extra space goes between the anchored
  groups, not around the content. Exceptions seen since: the macOS Fullscreen Space (a 16:9
  canvas between 94 px black bars, see macOS below; the bot needs Fullscreen OFF there) and a
  player's fullscreen 1920x1080 client showing a 1920x1010 picture between two black bars 35 px
  tall (report 89H9TQ, 2026-12-15: see 2026-12-16 below).
- The plan's uniform "scale + centre" model is exact only when the live client has the SAME
  aspect as the reference (1920:1009). Check at 1280x673: coin error 1.0 px. At 16:9 it is wrong:
  1280x720 gives a 15x21 px error on the coin, fullscreen 1920x1080 a 22x32 px error.
- Implemented model (`vision/viewport.py`): per-entry anchor `(ax, ay)` in {0, 0.5, 1}; atlas
  numbers stay AHK screen coordinates on the reference client; mapping is
  `screen = client.origin + a * client.size + (logical - REF.origin - a * REF.size) / s0 * s`.
  Default anchor comes from the thirds rule on the point's position (`atlas.default_anchor`);
  it only matters at non-reference aspects and can be refined per entry when a probe misses
  (plan 4.6). Unit tests in `tests/test_viewport.py` check the coin positions above.
- Wheel-notch scrolling at two sizes: NOT measured yet (needs a scrollable list, i.e. clicking
  into a menu). To be done when the first wheel-using module (`open_chests`) is ported in 4.4.
- 125 % DPI: deferred to 4.6.

Consequence for users: "maximized on a 1920x1080 monitor" is still the reference setup. Any
window with aspect 1920:1009 is exact; 16:9 windows/fullscreen depend on the anchor guesses.

## 4.3 Live smoke test (2026-09-03)

`python -m firestone_bot.tools.smoke_test --move X,Y`: window found (Epic, client (0,23,1920,1009),
canvas scale 0.9343, rel_scale 1.0), capture of the client in ~110 ms, pixel_search on a probe
rect in < 0.2 ms. Mouse moved to `MAIL_ICON` (56,777) -> screen (56,769) and to `BIG_CLOSE`
(1851,84) -> (1851,76): the cursor cross sits on the envelope and on the gear (checked on
annotated captures).

Map screen (key `M`, capture `docs/captures/map_1920x1080_max.png`): `MAP_TROOP_IDLE`
(1175,996)-(1187,1012) 0x542710±10 HITS at screen (1178,988), i.e. inside the 12x16 rect after
the -8 px shift. This confirms `REF.y = 31`. `BigClose` click at (1851,76) closed the map.

## 4.5 Unattended run (2026-09-03)

`python -m firestone_bot.tools.dry_run --live --cycles 3` with the owner's settings.ini, Epic
build, 1920x1009 maximized:

| Cycle | Duration | Notes |
|---|---|---|
| 1 | 15 min | includes the arena (5 battles) |
| 2 | 8 min | arena skipped (6 h timer) |
| 3 | 7 min | |

Total 2194 traced actions, 600 clicks, no exception, no safety cap hit, game on the main screen
at the end. Log: `captures/live3.log` (not committed).

## 4.6 Resolution run at 1280x720 (2026-09-03)

Window resized with `window_tool --client 1280x720` (canvas scale 0.667, rel_scale 0.714,
aspect 16:9 so the per-entry anchors are in play). All live on the Epic build:

| Check | Result |
|---|---|
| `smoke_test --move 56,777` (mail icon) / `1851,84` (gear) | cursor on the envelope / on the gear (thirds rule gives left-bottom / right-top) |
| `check_mail` | claim-all and delete probes hit, mail claimed (4 -> 3), dialog closed, back on the main screen |
| `open_town`, `claim_beer` | town opened, tavern flow ran, back on the town screen |
| `alchemist` | probes hit (coin experiment collected, blood "running" detected) |
| `go_map` + `MAP_TROOP_IDLE` | miss, but legitimately: the map showed 0/26 idle troops |

World map anchoring: the purple rift-paw mission icon sits at client (871.5, 426.0) on the
1920x1009 capture and (576.6, 304.5) on the 1280x720 capture. Centre anchor predicts
(576.8, 304.0); a top-left anchor would predict (621.9, 304.0). The map is therefore centred
and scaled with the canvas, and `map_start` now clicks every mission point with an explicit
centre anchor (`atlas.ANCHOR_CENTER`); the thirds rule would have been 45 px off for points
near the edges.

Bottom bar anchoring (2026-09-08, Mac 3024x1695 client against the 1920x1009 reference):
under a centre-bottom anchor the Battle pass bell sits at logical (482, 913) and the Events
gift at (581, 938), the atlas values exactly (`BP_BELL` 470-500 x 894-924, `EVENTS_ICON`
(583, 961)); with the left anchor of the thirds rule they were 64 px off and the bell probes
missed. The reference canvas is 2056 units wide (1920 / 0.934) where a 16:9 client's is
1920: centred groups move by half the difference. The gift's own red reaches x 595 on both
clients (608 on 2026-09-09, the icon moves), so the events bell rect sits above the gift
(y 888-926) and is read as a red-pixel count.
The mailbox is centred too: its delete button (1569, 939) with the thirds rule's right anchor
was at px 2434 on the Mac client where the button is at 2535 (centre anchor).

Not done: 125 % DPI (needs a change of the Windows display scaling, left to the owner), a
third window size, the wheel-notch comparison at two sizes, and a full cycle at 1280x720.

## 4.7 Steam build (2026-09-03)

`process.kill_game()` closed the Epic build; `process.launch_game("steam")` opened
`steam://rungameid/1013320`; the process was up after 49 s and the window came up maximized at
the same client rect (0, 23, 1920, 1009). `detect_platform` returned `steam` from the exe path.
The RestartGameRoutine wait loop found `RESTART_START_BUTTON` (0x16BC15 in (845,860)-(1080,937))
on the first check: on this account it was the green "Claim" of the offline-progress dialog,
which is what the AHK routine clicks too. Captures: `captures/steam_boot.png`,
`steam_after_start.png` (not committed; they show a different account).

## Game UI changes since the AHK bot (2026-09-04, Epic build, 1920x1009)

- Tavern > Beer tab > token shop: the "1500 beer" buy button is green 0x0AA008, bbox client
  (407,580)-(652,623), i.e. logical (407,611)-(652,654). The AHK click (544,630) is still on it.
- Shop > Daily deals: horizontal card row. While the free "Mystery box" is claimable it is the
  FIRST card (green button, client (466,781)-(711,821) -> logical (466,812)-(711,852), observed
  right after the 10:00 reset on 2026-09-04); once claimed the card moves to the END of the row
  ("Claimed" text) and a paid deal takes the first slot. Claiming shows no pop-up; the box goes
  to the bag. The main-screen shop red dot was present after the reset (check-in pending).
- Guild > Chaos rift: two token counters top right, free (blue moon + cyan orb, 0x3182C6 /
  0x3969AD, client (1370..1430, 10..60)) and paid (orange medallion 0xA54510 / 0xB53400,
  client (1555..1615, 10..60)). The same icon is drawn inside the green Hit button, client
  (905..955, 880..920): probing that area tells which token the next hit would spend. A hit
  greys the button for a 3-4 min animation, but closing the rift (BigClose) and clicking it
  again on the guild screen resolves the battle immediately (tokens and damage updated).
- Guardian screen (Magic Quarter): tabs at client y ~140, third tab "Chaos rift" at x 1360 with
  its bell at (1400,95); roster portraits at client x 750/890/1030/1170, y 935, bells at the
  top-right corner (x 805/945/1085/1225, y 878); green "Upgrade" button at client
  (1560,655)-(1785,755), grey when unaffordable. Logical = client y + 31.
- Tavern > Scarab game: counters top right, free (silver coin with a scarab, client
  (1365..1420, 15..70)) and paid (gold coin with a purple ring, client (1555..1615, 15..70)).
  Purple 0x9C1C9C..0xB53CF7 only exists on the paid coin; the free coin is silver 0xBFC5C5.
  The icon inside the green Play button is at client (905..955, 900..950). The Play button
  turns 0x16BC15 while hovered (the AHK probe 0x0AA008 misses then).
- Guild shop > Supplies: the "Free pickaxes" card now has a green 0x0AA008 Claim button at
  client (590,692)-(835,735) -> logical (590,723)-(835,766); the AHK teal probe (0x1EA569 in
  (764,617)-(869,653)) and click (716,637) point at the "Next free" timer text instead.
- Chaos rift shop (2026-09-04): Shop button right column, client (1815,690), bell at (1880,610);
  shop left menu "Monthly pass" / "Supplies" (client (115,556), bell (205,522)); Supplies page:
  "Tome of power" green price button client (553,739)-(798,783), price rises per purchase
  (3,822 -> 3,994 -> ... 5,435 after 8 books), no confirmation; when unaffordable the button is
  still green and the click opens "You need N more Dark rune" with a green OK at client
  (805,595)-(1100,672). The price button turns 0x16BC15 while hovered.
- Events (2026-09-04): main-screen Events button client (583,930), bell (609,907); list cards
  175 px apart starting at client y 263 (bell at (1432,283)), list X at client (1490,50); event
  page tabs "Events"/"Challenges" (Challenges bell at client (1305,28)), page X at (1715,93);
  Claim buttons client (1343,329)-(1626,388) and the two rows below, matching the AHK probes.
- New adventure style (2026-09-05, main screen only; dialogs, town, guild, map unchanged):
  right column icons Town / Map / Guild / Shop / Events / Battle pass at client x 1862, y 165 /
  275 / 400 / 525 / 650 / 780 (125 px apart), bell at (+38, -34) from the icon centre (seen on
  Map: client (1886..1915, 221..259)); settings gear at (1860,55); mail at client (55,575);
  bottom row Sale (optional) / Bag / Fellowship / Party at client y 790, Bag at x 1455; hero
  cards at client y 925 with centres x 165 (leader), 620, 800, 980, 1160, 1340 (guardian),
  1520 (Special), border orange 0xFCAC47 when upgradable, grey 0xB7B7B7 otherwise; blue
  0x1089FF mode button at client (1630..1810, 915..985) with white text. Bag panel anchored top
  right: X at client (1868,68), tabs at x 1487 y 100/190/285/370, chest grid client
  (1543..1887, 120..730). Chest dialog X at client (1413,55); its three open buttons are wider
  (client x 615-810 / 860-1060 / 1105-1305, y 750-830): the AHK probes fall inside the WRONG
  ones (x10 read as x1, x50 as x10), hence `NS_CHEST_OPEN_BUTTONS` (2026-09-07). Opening
  plays an animation (5.5 s for one chest, about 10 s for fifty) with nothing clickable; the
  result screen then shows an orange X at client (1845,55) (cross 0xFFF9CD, the bag X 10 px
  away is 0xFFF0C0) and, when chests are left, x1 / x10 / xN buttons stacked bottom right
  (client x 1705-1885, y 690-750 / 800-860 / 905-965, N = min(50, stock)); with an empty
  stock no button at all. The buttons slide in after the X. Main screen right column
  (new style, client): Town 195, Map 320, Guild 440, Market 565, Events 690, Battle pass 810
  at x 1862; the Map icon opens the world map without the M hotkey (2026-09-09). Daily
  missions (campaign screen, "Daily missions" button bottom right): a dialog with two green
  Open buttons (Liberation client (698,768), Dungeon (1221,768)); each screen is a
  horizontal row of cards, the wheel scrolls it (10 notches = about one card), and a card
  with nothing to do shows "Area has been liberated" / "Dungeon has been cleared" with NO
  green button (measured: zero green pixels in the card area 130,211-1780,861 logical). Chest grid slots: columns at
  client x 1595 / 1720 / 1845, rows at y 185 / 310 / 430 / 545 / 670, icons about 100 px;
  the AHK signature colours are unreliable on these icons (Uncommon's colour is 2 levels
  from the Golden jewel chest and 5 from its own icon, Common's 2 from Emerald, Opal's 24
  from its icon; the others need variation 2-3 with a false positive 3-5 away), so the new
  style classifies each slot by an 8x8 thumbnail against `vision/chest_refs.py` (12 chests
  plus Common recorded live, self distance < 3, nearest other chest > 19 levels). A hovered
  icon grows and breaks the read: the pointer is parked first. Character page X at client (1795,72), Options X at (1725,85). Logical = client y + 31.
- World map north edge (2026-09-05): the Doomfire Island (volcano, "Guardian of Doomfire",
  Titan mission, 4 squads, timed) icon centre is at client (1300,-5), hidden behind the HUD
  with only its pin and timer visible next to the 21/27 squad counter. Dragging the map from
  client (350,600) to (350,680) moves it by exactly 80 px and the reverse drag restores it
  (strip correlation 0 px); the icon is then at client (1300,75). Its pop-up has the usual
  green "Start mission" button and X.

## macOS (2026-09-05)

Owner's MacBook Pro (Apple silicon, macOS 26.6), built-in Liquid Retina XDR 3024x1964 px =
1512x982 pt (backing scale 2.0), menu bar 34 pt, Dock 65 pt (visible frame 1512x883 pt at
y=65 from the bottom). Steam build, process name `Firestone`, bundle
`com.HolydayStudios.Firestone`, window title `Firestone`. Python 3.12.14 (Homebrew,
`python-tk@3.12` needed for tkinter).

| Item | Value |
|---|---|
| Quartz window bounds, zoomed window (fullscreen OFF in the game) | (0, 34, 1512, 883) pt = (0, 68, 3024, 1766) px |
| Title bar | 28 pt + 1 px separator = 57 px measured on the window image (AppKit's `contentRectForFrameRect` says 32 pt on macOS 26, which put every top-anchored point 8 px too low: the settings gear was missed) |
| Client | (0, 125, 3024, 1709) px, aspect 1.770 (16:9), canvas scale 1.575, rel 1.686 |
| Fullscreen Space (game Fullscreen ON) | window (0, 33, 1512, 949) pt below the menu bar, no title bar, the game letterboxes a 16:9 canvas with 94 px black bars top and bottom -> client (0, 160, 3024, 1710); measured on the per-window Quartz capture. Not the reference setup on the Mac: the Space switch animates for ~1 s and other windows are hidden |
| Capture colour space | raw `CGWindowListCreateImage` pixels are Display P3: blue mode button 0x1089FF read 0x3C84F7, gear 0xF5CA89 read 0xD49B50. Drawn into an sRGB `CGBitmapContext`: 0x0B86FF / 0xDE983F, inside the atlas tolerances |
| Capture timing | full client 41 ms, 60x40 px probe 17 ms (Quartz call overhead) |
| Settings gear bounding box, canvas units | Windows 16:9 reference x 1833-1889, y 28-61; Mac x 1833-1889, y 22-57 (after the title-bar fix the point (1846,57) is inside) |
| Activation | `NSRunningApplication.activateWithOptions_` returns True but does not activate from a background process on macOS 26; `AXUIElementSetAttributeValue(app, kAXFrontmost, True)` does (Accessibility granted); `open -b` kept as the last fallback |
| Permissions | Screen Recording denied = wallpaper capture, no error; both permissions are attributed to the app that launched the process (Claude / Terminal for a venv run, the bundle for FirestoneBot.app) |

Live checks on the Mac: `window_tool`, `capture_tool`, `smoke_test` (main-screen probes hit:
`ns_style_probe`, shop/events/battle-pass bells), `probe_check` on the capture, `run_feature
check_mail` (mail claimed and deleted, back on the main screen), `run_feature hero_upgrade`
(6 cards clicked), `tools/dry_run.py` (376 actions), `tools/dry_run.py --live --cycles 1`
(one real cycle through the runner).

### Centred screens at 16:9 (macOS, 2026-09-06)

The main screen HUD is edge-anchored and mapped correctly, but three screens are centred
dialogs / scenes whose entries had the default thirds-rule anchors: at the Mac's 16:9 client
their right-hand parts sat 47-125 px away from the probes. Anchored to the centre in the atlas
(`(CENTER, CENTER)`), no coordinate changed:

| Screen | Entries | Measured |
|---|---|---|
| Events list | cards, card bells, X | card bell at client x 2300 vs edge-anchored rect 2174-2229; centre-anchored 2307 |
| Event page | Challenges tab + bell, claim buttons, X | tab bell at 2082-2116 vs rect 1960-2015; centre-anchored 2066-2121 |
| Guild map + dialogs | expedition dot / buttons, shop, pickaxes, crystal | expeditions bell at x 591 vs left-anchored rect 638-761; centre-anchored 593 |

After the change: `run_feature guild` started the expedition (dot found at logical
(414,439), gone afterwards), `run_feature claim_events` claimed one challenge reward.

## 2026-09-09 — client 2560x1302 (macOS, 1440p screen, canvas scale 1.2056, rel 1.29)

Aspect 1.966 against the reference client's 1.903, so an anchor mistake costs ~64 logical px
horizontally (twice what a 16:9 client shows); vertically the canvas fills the client exactly
(scale = h/1080), so no vertical anchor error exists at this size.

- Bottom bar (classic): centred, as measured on 2026-09-06. The blue Fellowship shield reaches
  the edge-anchored `NS_STYLE_PROBE` rect (1640-1800, 946-966) here, hence the style misread.
- Quests dialog (centred): first row's Claim button at logical x 1321-1555, y 277-326
  (centre-anchored), i.e. 60 px left of the AHK rect, which now sits on the orange "go to"
  button added since.
- Research slots (bottom-left of the library): the orange "Speed up" button at x 564-725 and,
  after a claim, at 736-897; the green "Claim" of the finished slot at x 1209-1370, y 918-980
  (left/bottom anchored). The button's x moves with the research name, hence the blob search.
- Events card bell: red 0xE20000-0xF50000, i.e. outside `RED_DOT ± 3`; the card bell of the
  first card is centred on logical (1432, 314) with the centre anchor.
- Shop tabs: a centred row, 138 logical px pitch, tan 0xC0A088-0xC8A088 background, the
  selected tab purple; 7 tabs on the owner's account, the last one the check-in calendar.
  Check In button: olive green 0x50A030/0x308818 in the bar at logical (741,800)-(1495,875).

## 2026-09-10 — exotic merchant sell page, client 3024x1675 (macOS)

- Every AHK sell probe missed: the points sat in the edge thirds (edge-anchored) while the
  page is centred, and they assumed one scroll position. Replaced by a colour search.
- Sell buttons, centre-anchored logical: columns at x 955 / 1278 / 1600, rows 318 apart;
  a whole button is ~260 x 103. With the list at the top the first row is at y 602; at the
  bottom the rows are at 325 (cut), 623, 939, the last one holding Totem of Annihilation alone.
- Colours: bright green 0x08A00A (= GREEN_BUTTON), dark green top band, sold-out grey
  0x717171 (top) / 0x949394 (bottom). Hovered buttons are lighter: the pointer is parked over
  the cart first.
- The list scrolls with inertia: 40 wheel notches stopped short of the bottom. It is wheeled
  until two captures of the list are identical.

## 2026-09-10 — quests, settings window, scarab token (client 3024x1675, macOS)

All measured through the bot's Viewport (`to_logical`), centre-anchored. A hand-made centring
formula on a saved capture gave points up to ~60 px off: always go through the Viewport.

- Quests tab bell (character page): logical 1559..1595 x 37..67; the old edge-anchored rect
  counted 0 red pixels. Claim buttons 235 x 60 at x 1438, rows 177 apart; no pop-up after a
  claim, the list re-sorts with the claimable quests first.
- Settings window (same in both styles): five blue buttons 260 x 66 at y 926, x 345..1574,
  307 apart (a gradient 0x0987FF..0x3687FF, found with a blue-dominant mask); its X at
  (1725, 116). Cross-checked on a 2560x1298 capture: X (1726, 115), buttons y 927.
  "Patch notes" is at ~(704, 959) at 2560x1298, where TOWN_TAVERN (719, 957) lands.
- Tavern chooser: bell of the "Scarab's game" card centred at (1290, 345), ~40 px across.
- Scarab market (Monthly pass page): free Pharaoh's token card (461..903, 245..823), green
  Free button 249 x 59 at (683, 765); the paid pass button ($4.99, orange) at x 1260..1511.

## 2026-09-28 — tavern tokens, guardian enlightenment, events list (Windows, 1920x1009)

Owner's Epic client, new adventure style, logical y = client y + 31. Fixtures cut from these
captures live in `tests/fixtures` (`tavern-tokens-141`, `guardian-dust-10518`,
`guardian-enlighten-cost-*`, `events-strip-*`).

- Tavern game: the token counter sits top right between the token icon (ends at client x
  ~1600) and the green "+" (starts at ~1723); "141" at client x 1640..1672, y 36..53, read by
  the digit reader in `TAVERN_TOKEN_DIGITS` (1606, 60, 1718, 92), top-right anchored. One play
  (Play, a card, dismiss: ~5 s) took it from 141 to 140, already shown when the play ended.
  The Play button reads "Play 1" with the token cost under it.
- Guardian screen: the strange dust counter shows thousands separators ("10,518"); the
  reader drops the comma and `GUARDIAN_DUST_DIGITS` reads 10518. The multiplier label steps
  x1 -> x5 -> x10 -> x20 -> x1 and the green button follows it: "Enlightenment 1 / 20",
  "5 / 100", "10 / 200", "20 / 400" (20 strange dust per enlightenment at every multiplier,
  +120 guardian XP each). Cost digits at client x 1568..1629, y 753..775, read in
  `GUARDIAN_ENLIGHTEN_COST` (1540, 776, 1660, 814) with the default anchor. The button stayed
  green at x20 with 10,518 dust.
- Events list (opened without a bell): a title, an "Active events" header bar, the active
  cards in full colour with "Time left: 3d 15:47", then an "Upcoming events" header and the
  upcoming cards drawn in grey with a padlock and "Starts in: ...". With one active event the
  `EVENTS_CARDS` slots past the first land on the header and the grey cards. Share of pixels
  with a chroma (max - min channel) above 80 in a strip x 520..1400, +-15 px around a slot
  centre: active Decorated heroes card 0.44, grey upcoming card 0.07 (its yellow title), header
  bar and empty list 0.0.
- Decorated heroes page: "Challenges will be renewed in 15:46:45" at 18:13, and the card said
  "Time left: 3d 15:47": the event ends at about 10:00 on 2026-10-02, the moment of the daily
  reset.

## 2026-09-28 — library: firestone and meteorite research trees (Windows, 1920x1009)

Owner's Epic client, new style, logical y = client y + 31. Captures of every firestone tree
(I..XIII, seven views each) and meteorite tree (I..X) were taken through the trees' arrows;
the icon references and fixtures come from them.

- Both tabs show "Tree XIII" / "Tree X" (Roman numerals) between two arrows. Only the current
  tree can be researched: the right arrow on it says "You need to complete tree XIII first";
  the older trees are all maxed.
- Firestone tree: columns left to right (column 1 at logical x 225 at the tree start), about
  459.5 px apart; 1, 2 or 3 boxes per column, box ~383 x 101, box tops by column size 224 /
  467 / 709 (3), 345 / 588 (2), 467 (1). Box colours: available 0x0D49DE, maxed light blue
  ~0x35C0FF with "Max level", running gold 0xFFEB99 .. 0xDE9E31. The right-hand tab panel
  starts at x 1728. The wheel moves the tree 56 px per notch (12 notches = 672 px); tree XIII
  ends 2478 px from its start. A box's icon (left ~100 px) is the research's icon in every
  tree: 32 references from the maxed boxes identified all 554 whole boxes of the 102 views
  (tree by tree left out), dark blue and gold ones included; the HP / DMG enemy and boss
  icons differ only by their bottom text.
- The layouts match the wiki (firestone_bot/vision/research_trees.json) except tree V, whose
  column 1 (Attribute Armor, Attribute Health, Attribute Damage) is missing on the wiki. The
  game names the wiki's "Weak Boss" / "Weak Enemy" "Expose Weakness" / "Weaklings".
- Meteorite tab (right panel, logical (1818, 461)): 13 round nodes joined by cyan lines, the
  level under each node, maxed nodes glowing (disc green 183..199) and the others dark (55..56);
  counter "1,242" at (1616, 50, 1738, 86) top-right anchored, read with the popup closed (it
  dims). The start node is the only one with three lines. Popup: round icon, name, "Level
  6/25", green "Research" button with the cost ("750") at (940, 743, 1075, 779), X at
  (1238, 296). Wiki errors: tree V layer-4 names rotated between branches, Weak Enemy max 22.
- Live purchase (23:26): Tank Specialization 6 -> 7 for 750 meteorites, the counter 1,782 ->
  1,032, counted by the exact drop; the next level waited for the 400 kept in reserve.

## 2026-10-01 — celestial chests in the bag (Windows, 1920x1009, new style)

Owner's Chests tab after the wheel of `open_bless_chests` (rows at the default 216/341/461):
Uncommon x2, Opal x29, Emerald x48 / Comet x27, Lunar x30, Solar x30 / Nebula x4.

- Icon references (chest_grid): Uncommon 0.1, Opal 8.1, Emerald 5.7, Comet 9.1, Lunar 6.2
  levels (limit 10, runner-up 19 to 27). The Lunar reference fits exactly 10 px above the slot
  centre and Comet 12 px above and 3 px right: the classifier's 4 px slide reaches them at -8.
- Colour search, variation 1, in the chest grid: Solar 0xFEF343 hit (1856, 334), the sun chest
  in slot (2, 1); Nebula 0x5B1D84 hit (1571, 469), the purple chest in slot (0, 2), and
  (1570, 346) once it moved up to slot (0, 1). Galaxy 0xFF82FF and Cosmic 0xD326C0: no hit (none
  in the bag), no false positive on the gear and jewel chests.
- Thumbnails of Solar and Nebula centred on their slots: nearest known reference 31 (Solar,
  Mythic) and 26 (Nebula, Mythic) levels, so either could be told apart; a 2 px shift off the
  slide grid costs 11 levels (Solar) and 9 (Nebula).
- `open_bless_chests` with "Nebula and Higher": Solar, Lunar and Comet opened (x50 then "open
  more"), the four Nebula chests stayed.

## 2026-10-09 — locked research boxes, meteorite counter, battle pass Claim rows (Windows)

- Firestone tree XIV (owner, 1920x1009): column 1 Attribute armor 13/60 and Attribute health
  13/60 (gold, running), Attribute damage 0/60 (dark blue); column 2 Healer / Tank
  specialization and column 3 Damage specialization are grey-blue boxes whose second line
  reads "Locked" (no progress bar). The locked popup: title, "Level 0/50", description,
  "Research is locked", "Requires:" then the icon and "Level 6" of each column 1 research; no
  Research button. The wiki's `unlock` [[2, 6], ...] is that level for every research of the
  column before (not a sum).
- Meteorite tab, 2026-10-04 00:10: the counter read 810 when the tab opened; Attribute armor
  (popup cost 800) bought; the counter then read 29 and the node's label 8 (7 before). The
  hourly counter readings that day rose by 73 to 140.
- Battle pass, Qualitas's video (Windows 11, 1920x1080 screen, game windowed and maximized,
  client at screen y 23, logical y = screen y + 8): Golden-row Claim buttons screen y 522..569
  under a plain tile, 544..591 under a tile with a label ("100%", "5%"), 160 px wide; Free row
  926..976; the milestone track's green hexagons 647..686 (83 px wide) and line 661..672. The
  button is a flat green (10, 159, 5) with a white "Claim".
- Meteorite tree XI (owner, 14:28, right after tree X was maxed by the bot): Firestone Effect
  (the start node, level 16) and Attribute health / damage / armor (level 0) wear the cyan ring
  on a blue disc; the nine other nodes are grey icons on a dark disc with a dark ring, joined by
  dark lines, each labelled "0". The bot read "4 nodes, 4 to research" and "Raining Gold is not
  found in this tree".

## 2026-10-21 — research popup, the "slots occupied" window, the tree's position (Windows)

Owner's game, client 1920x1009 (logical y = client y + 31):
- The research popup: icon, name, "Level 22/60", description, "Research effect" (now ->
  next), "Original time" / "Real time", then a green "Research" (client 652..948 x 625..720,
  pressed at logical (800, 704)) beside an orange "Complete instantly" with its gem price
  (client 972..1268). No firestone cost. The popup dims the screen a little: the library's
  close glyph reads (191, 187, 154) under it against (255, 249, 206) without it.
- Research pressed with no free slot (two finished researches not claimed): a cream window
  (client 495..1425 x 272..735, an angel on its left) "Your current research slots are
  occupied. Wait until a research completes.", its X ring centred at client (1370, 324),
  cream about (232, 209, 183) at client (1100, 620). The screen under it is dimmed: the
  research popup's X ring and the library's close glyph do not read, and the slot panels read
  empty. Closing its X leaves the research popup open.
- Both slots free: one panel "Select a firestone research" at slot 1's place, nothing at
  slot 2's (as in Qualitas's video).
- The library reopens the firestone tree where it was left (scrolled to its end, closed,
  reopened: still at its end).

## 2026-10-22 — paid buttons and their gem (Windows, 1920x1009)

- The world map's "Refresh Now" (bottom left, client 95..297 x 838..945): orange, the purple
  gem and "120". Gem purple pixels (vision/gems.py) in the button: 1089 of 21614 (7.6 % of
  its logical rect); in the research popup's orange "Complete instantly": 711 of 28120
  (3.8 %); in the green Research button: 0; over 1.1 M px of the world map: 65.
- The map's magenta probe MR_RESET_AVAILABLE (0xED00EF) matches 14 pixels of that gem.

## 2026-10-22 — research popup and gift dialog on game 9.1.3a (Steam, players' captures)

Report VNHYHL (a player, Steam 9.1.3a, Windows 10, client 1920x1017, new style) and
Qualitas's video (Steam, classic style). Logical px, centre anchor.

- Research popup: 132 px shorter than the old one (logical y 230..840 against 165..907), still
  centred, so its content sits ~67 px lower. Research button 654..946 x 723..816 (old
  656..748), colour GREEN_BUTTON; X ring centre (1233,288) (old (1239,217)). The fixed
  RS_POPUP_RESEARCH read the "Original time" row (0 green px) and RS_POPUP_CLOSE_X missed the
  ring, so every box read "no Research button". Located now in RS_POPUP_BUTTON_BAND (left-most
  green box, gem-checked) and RS_POPUP_X_BAND (ring of 40 px or more with the cream cross).
  The screen still dims by 0.75 under the popup (the library X reads (191,184,151)), the slot
  panels, the tree (colours, columns, rows) and the title are unchanged.
- Gift dialog (mystery box, Oracle's gift): x1 button 850..1068 x 912..982 (old 862..930);
  green located in GIFT_BUTTON_ROW. The dialog is wider (333..1592), its X at (1585,84).
- Not seen on 9.1.3a yet: the screen after a successful Research press, the "slots
  occupied" window, the meteorite popup, the gift result screen.

## 2026-10-28 — meteorite popup on 9.1.3a, the world map at 16:9, the arena's X (reports ANHNX9, PPJMWR)

Report ANHNX9 (a player, Steam 9.1.3a, window 1920x1080 on a 2560x1440 screen), report
PPJMWR (Epic, fullscreen 1920x1080, three log lines), the owner's Epic client (1920x1009),
which took game 9.1.3a at the scheduled restart of 2026-10-23 15:18. Logical px.

- Meteorite popup: the icon is drawn alone (no disc, no cyan ring), 1.43 x the node's icon
  (1.15 x before) and centred at (708, 336) (before (708, 351)). In the old window the
  closest reference was 40.5 (limit 10): every popup was "an unknown research" (owner: 111
  visits, 20,581 meteorites unspent on 2026-10-28; ANHNX9 4 of 4). Read now at both places
  in METEORITE_POPUP_ICON_BAND: All Attributes 1.53 (next 30.6); Raining Gold 12.0..13.0
  (next 39 or more): its light rays, hidden by the node's disc, show on the panel (41, 82,
  132), so a popup icon within 16 at most 0.4 x the runner-up is named too. Unchanged: the
  X (ring 1206..1269 x 264..327), the Research button (830..1089 x 690..783, no gem), the
  cost (reads 900), the tree.
- World map at 16:9: a game started on a 16:9 client fits the map to the width. 25 map
  labels registered between the owner's 1920x1009 map and ANHNX9's 1920x1080 one:
  x' = 1.0027 x - 10.3, y' = 1.0028 y + 32.1 (client px, 0.05 px rms), i.e. the reference
  client's pixel scale, 1009/1080 of the canvas-scaled map. A window resized to 1280x720
  while the game ran stayed canvas-scaled (0.7136, the canvas's; 2026-09-03, 4.6 above),
  so the scale depends on the game's start. The landmark tells them apart: on a fitted map
  the Mac reference scores 0.67..0.79 and the Windows one 0.33; on canvas-scaled maps the
  Windows one scores 0.83..0.98 and the Mac one 0.21..0.23. In coordinates mode the points
  were clicked through the canvas scale: 33 of 78 over 30 px beside their icon at 1080,
  58 px at worst (1608,119). Scaled by 1009/1080 around the centre: 9.5 px at most.
- Map alignment at 16:9: ANHNX9's landmark sat (-4, -8) off the Mac reference; the 9.6 px
  drag was ignored by the game and the alignment was given up for the run. The owner's
  map at 1920x1009 matches at (0, 0), correlation 0.91..0.98.
- Detection mode at 16:9: MAP_DETECT_AREA's corners follow the HUD edges, the map is
  centred: labels went to logical through the area's corners and were clicked with the
  thirds rule, up to 45 px off at 1080 (170 at 21:9); now through the centre anchor. A
  "5" is often cut in two by anti-aliasing (6 + 5 px halves): "15:55" (one whole digit)
  was never found (owner, 2026-10-27 17:54..18:29).
- Arena of Kings at 1920x1080: the X's cream cross at client 1841..1878 x 99..135 (ring
  1825..1892 x 86..153), the centre-anchored image of the 2026-09-08 measure; the
  edge-anchored probe looked 68 px left of it. Refresh (865,176), the Fight buttons
  (584..775 / 864..1055 / 1144..1335 x 629..676): centre-anchored, as at 1920x1009. Only
  the horizontal anchor is measured there (at 16:9 the canvas fills the client's height);
  the battle result was never seen on a client taller than 16:9.
- The map's empty state (no mission, "New missions in"): MR_NO_MISSIONS never matches (sea
  0x124292, distance 34 at 1080 and at 1920x1009); the bot taps the sea twice and the first
  visit saves mission-dialog-unknown.png (ANHNX9's "unknown popup" is the empty map).
- Mission Rewards dialog (after a free speed-up), 1:1 at 1920x1009 and 1920x1080: frame
  419..1500 (top 221), Okay 805..1114 x 598..668, centred and canvas-scaled. A purple
  mission's rewards (paw medallion, crystal chest) put 0.0056 of gem purple in
  MR_GEM_DIALOG_RECT (limit 0.002): the owner's mission-gem-dialog.png captures; the gem
  counter did not move (14,774).

## 2026-10-28 — the chest step's cost, empty slots of the chest grid (logs, captures)

See also the bag section of 2026-10-01. Owner's logs 2026-10-01..28 (Epic, new style,
1920x1009; game 9.1.3a from 2026-10-23 15:18), a player's video (Steam, classic style,
9.1.3a), the owner's bag capture of 2026-09-05 (new style, the game before 9.1.3a).

- Chest step, 28,205 visits: 94.4% open nothing and take 21.3 s (median; p10 21.1, p90
  21.8), 31.8 s when something is opened (5.6%: Common 636 times, Uncommon 200, Rare 169,
  Oracle's gift 153, Solar 110, Comet 109, Lunar 108, Golden 95, Epic 87, Diamond 51,
  Legendary 43, Nebula 41, Mythic 40, Mystery box, Iron, Wooden 28 each). Opening the bag on
  its Chests tab 3.6 s; each chest type with an icon reference 0.95 s (status line 0.3 s,
  pointer parked 0.3 s, grid read), each one searched by colour 0.32 s, each gift kind 1.3 s
  (wheel), the celestial wheel 0.9 s, closing 1.2 s. Cycle: median 76 s (2026-10-24..28).
- One read of the grid (15 slots, 25 positions each): 0.21..0.24 s on the owner's PC, 85% of
  it in the 8x8 thumbnails.
- Empty slots (`_empty` reference): the owner's capture, 12 chests then 3 empty slots, every
  slot named, the empty ones at 0.0..1.2 (runner-up 24.5); the same capture scaled 2x, 1.5x,
  0.75x, 2/3, 1/2, 0.445 and 1/3 reads all 15 slots right (the chests up to 9.4 at 1/3; at 1/4
  Diamond is lost, the empty slots still read). The video (854x480 of a 1920x1080 screen,
  client 1920x1009): the panel's X at logical (1889, 249), rows from 373; the mystery box is
  32..35 from every reference (unknown), its 14 empty slots 1..4 (runner-up 24..26), also at
  3/4 and 1/2 of the video's size. While the gift dialog fades in, the dimmed slots read
  6..13 (unknown past 10), never a chest.
- The list is packed from the top left, empty slots after the last chest: 12 then 3
  (owner), 1 then 14 (video). Order in the owner's bag: gear chests Common..Mythic, jewel
  chests Wooden..Emerald, then celestial chests, gifts and boxes.
- Expected with one look per visit (not measured live): opening 3.6 s, the look 1.0 s (two
  reads 0.3 s apart), the seven colour searches 0.2 s, closing 1.2 s: about 6 s instead of
  21.3 s on the owner's account; the first visit of a run and one an hour go the old way.

## 2026-10-31 — the world map's mission popups by their look (Epic, 1920x1009, game 9.1.3a)

The owner's diagnostics captures of 2026-10-29/30 (start popup, in progress paid and free,
four Mission Rewards dialogs, three plain maps; G8N62Y's six maps at 1920x1017), read by
vision/mission_popup.py. Client px; W = the panel's width.

- The three popups share their top (dark line at y 187..188) and centre (x 959.5): start
  411..1509 x 187..897 (W 1098), in progress 411..1509 x 187..796, Mission Rewards
  416..1504 x 187..680 (W 1088). Around them a dark line (165,125,99), a light line
  (255,239,214) and a cream frame (225,206,173) about 12 px wide; the header is cream from
  the edges to the medallion. The map behind is not dimmed, and the desert is the panel's
  parchment (203,160,125 against 203,165,129): a parchment blob of the in-progress popup ran
  57 px under it; the cream blob alone (green >= 175) fits every popup within one cell.
- Buttons, W-relative: Start 958..1209 x 798..881 (0.23 x 0.077), Complete instantly / Speed
  up 1235..1492 (0.23), Cancel 955..1211 x 695..783, Okay 805..1115 x 567..638 (0.287 x
  0.066); their tops 0.089 / 0.092 / 0.104 W above the panel's bottom. Inside the paid orange
  box: gem 0.0255 / 0.0257 of it, label band (147,107,57) 0.36 / 0.41; on the free button
  ("Free", grey Cancel (156,156,156), 2026-10-30 23:06) gem 0, label 0.003. Gem purple in
  the whole panel: 521 / 526 px (0.00043 W^2) with a price, 3 px on the free popup, 2,653 to
  9,696 px on the Mission Rewards (gift, mystery box, paw), 0 in the Okay's row.
- The X: ring 1464..1529 x 173..238 (0.058 W), cross 1479..1515 x 186..221 (0.032 W), 12 px
  in from the panel's right edge. On the start capture the ring reads 48 px high: its mission
  lies under the X, and the pointer left there lights the ring's top (checked live on 2026-12-24
  with the pointer put on the X of an in-progress popup: (255,111,14) becomes (255,182,74), the
  ring reads 49 px high, 65 without it; this line said a map icon's stars hid the top).
- read() on the 15 captures: every popup told right (start, in progress paid / free,
  rewards), none on the maps, 5..23 ms each. The same captures redrawn at 16 client shapes
  (1280x720 to 3840x2160, 800x600, 4:3, 5:4, 16:10, 21:9, the MacBook's 3024x1964; taller
  clients with the popup held at the canvas centre and at its top), nearest and smooth, with
  colour casts of 8 per channel: all told right, 68 ms at most (4K). On that bench: the Okay
  0.283..0.292 x 0.063..0.069 W, the Start 0.225..0.232 W, the panel's width / height
  1.54..1.57 (start), 1.77..1.84 (in progress), 2.18..2.26 (rewards).
- Not seen yet: any popup on a client taller than 16:9 (the bench draws both placements), a
  real gem confirmation after a speed-up, the classic style's map. (The start popup with too
  few idle squads was seen on 2026-12-15: no Start and no Complete instantly, see below.)
- The centre's look (map_close.look_of: block means, 24 rows x 12 columns, of the client's
  centre column band 0.2 of the canvas width each side, its top 8 % left out; changed: 0.12
  of the blocks (LOOK_CHANGED) moved by more than 40 levels), on the bench at its 21 shapes
  and placements: every popup moves 0.28 of the band at least (the Mission Rewards with red
  and blue swapped at 800x600 and 1280x1024; 0.33 as drawn); a mission label's digits, a
  60 px icon and the map moved by 1 or 2 px 0.007 at most; the idle banner gone with the map
  under it 0.017, gone from over open sea 0.073..0.076 at the 16:9 to 21:9 shapes and the
  taller ones with the popups centred (0.038..0.049 elsewhere): over half of LOOK_CHANGED,
  under it. On the owner's 1:1 map (20261029-233300) the banner's rect replaced by another
  capture's map: 0.052..0.063.
- The World domination event's mystery mission (2026-10-31 04:54, Silverwood, "Silver
  mission" ribbon, 1:58 left): the free layout as on 2026-10-30, but its progress bar still
  mostly empty, and the bar's grey top line (120,121,140) runs across the grey Cancel's
  columns 74 px above it; a button's labels leave rows short of its colour for 0.013 W at
  most (the start popup's "Complete instantly").

## 2026-10-31 — the world map at small client sizes (Epic, game 9.1.3a, the owner's PC)

The game's window resized while the game ran (tools/window_tool, from the maximised 1920x1009
client), the map aligned first, about 15 duration labels on it (missions running and
available, 16:55 after the 16:47 refresh); the same sizes on the empty map (16:08). Captures
in captures/sizes-20261031 and captures/sizes-20261031-empty (1:1, not committed).

- Scale: on 16:9 and wider windows the map follows Viewport.rel_scale (= h/1009 there). On a
  window made taller than 16:9 it follows the window's height, not the canvas: map art
  matched against the 1920x1009 capture gives 0.895..0.903 at 1440x900 (rel_scale 0.803,
  h/1009 0.892), 0.987..0.995 at 1600x1000 (0.892, 0.991), 1.012 at 1280x1024 (0.714, 1.015),
  centred; the landmark is not found on those three (0.21..0.23).
- find_missions (labels after the panel, avatar, HUD and info exclusions), 0.3.36 -> the drawn
  scale with the small-map thresholds (white 220 under 0.9, outline reach 2 px at least):
  1920x1009 10 -> 10, 1600x900 10 -> 10, 1600x1000 10 -> 10, 1920x823 0 -> 10, 1440x900
  3 -> 10, 1366x768 1 -> 9, 1280x720 0 -> 9, 1280x1024 1 -> 8; the empty map 0 everywhere.
  find_labels alone (no exclusion), the reference 15: a white of 210 finds 25 there (the
  extra 10 are the rows of three white stars over the mission icons; 0 on the empty map),
  225 the same 15.

## 2026-12-09 — the game update of early December: mailbox, the arena's X, close X's by their look (Epic, the owner's PC)

Players' reports of 2026-12-09 (Steam and Epic) after a game update of about December 5-8: mail
neither claimed nor deleted, the bot stuck on the Arena of Kings "missclicks constantly in the
upper right corner above the actual closing X", hero upgrades stopped by the stage-25 change.
The owner's client (Epic, new style) at 1920x1009 and resized to 1280x720, 1400x1009,
1600x1000 and 1920x800; captures in captures/dec09 (1:1, not committed). Canvas px unless
said otherwise (1920 x 1080, scale s = min(w/1920, h/1080), centred).

- The Arena of Kings now closes by its X only (a click beside its panel did it before). Its X
  follows the canvas, (1859, 120): client (1800, 110) at 1920x1009, while BIG_CLOSE's
  corner point lands at client (1851, 53), 51 px right of it and 57 px above. When no battle
  is left, a centred popup "Would you like to get 5 tokens for the arena of kings?" shows a
  green "Confirm 1000" (gems: never clicked; ARENA_BUY_MORE reads it) and its own X at client
  (1353, 332), cross 38 x 36. Closed by that X, then the arena's X: the town, as before.
- Close X's (vision/close_x.py): an orange ring around a cream cross. The ring is 72 canvas px
  wide (0.95..1.04 of it measured), its top lost to a lighter shade on some screens (68 x 44 at
  s 0.934); the cross 0.53..0.56 of the ring's width, square, in its middle. The mailbox's X
  at (1873, 51), the arena's (1859, 120), a full-screen view's (the town, the guild) in the
  window's corner. Look-alikes turned down by the shape rules: the mail icon's envelope (a
  cross 0.65 as tall as wide), map art (a ship's wheel, a volcano), event cards, orange reward
  tiles. An X dimmed under a popup does not read. A cream panel around a popup's X (the buy
  popup) is a blob of its own whose centre can fall in the ring: the cross is the blob that
  fits the ring, not the largest. Over 612 local captures and diagnostics (960x505 to
  1920x1080): 344 X's, a top-right pick on 334, the read 246 ms at most.
- The mailbox (vision/mailbox.py): one panel 18..1902 x 16..1060, its X over a steel blue
  title bar (64,104,152); the mails listed on the left (items 61..548 wide, the first centred
  at y 203, then every 152), the selected one light orange, the others blue, each with a
  yellow "!" at x ~525 while its rewards wait (gone once claimed; an event's notice has none),
  those listed first. The selected mail keeps its "!" (0.54..0.62 of canvas x 400..460 beside
  it light orange, 0 on the blue ones; over the 72 local captures and the diagnostics it reads
  only where a green Claim shows). The selected mail: a green Claim
  1299..1600 x 907..982 (grey once claimed, none on a notice without rewards) and a red bin
  centred (1790, 942), about 64 across. Claim opens "Here are your rewards!" over the dimmed
  mailbox, its green OK 1046..1324 x 682..757. The bin deletes the selected mail at once,
  claimed or not, and selects the next. Read right at the five client sizes.
- The new style's mail icon keeps 468 canvas px between its centre and the client's bottom
  edge: at 1600x1000 and 1400x1009 (taller than 16:9) the thirds rule's centre anchor clicked
  47 and 108 px above it. Its badge at client (110, 548) at 1920x1009, (98, 590) at 1600x1000,
  (87, 650) at 1400x1009.
- Live, the new code on the owner's game (1920x1009): the mail step claimed 6 mails and
  deleted 8 in 48 s, back on the main screen with the badge gone; the arena step read the buy
  popup, closed it by its X and the arena by its X 1.4 s later: the town.
- A deletion re-lays out the list and the selected mail. On the client's 27 x 48 thumbnail
  only 35 cells moved by more than 25 levels (1.5 % moved by more than 40: wait_change, which
  needs 30 %, never sees it). On cells of 12 canvas px over the list and the selected mail
  (canvas 61..1900 x 120..1040, the bin's area left out: it sinks under its click), 477
  moved by more than 25 levels; a list of mails alike whose dates alone differ, shifted by one
  item (six "Arcane crystal" items, 854x480 to 3840x2160), 11..17 only (a first count of 51
  was wrong); on cells of 4 canvas px over the list column (61..560 x 120..1040), 183..309
  for it; a still mailbox a second apart, none on either. A deletion is seen when either count
  passes its mark (12 coarse cells, 40 fine ones).
- The stage-25 dimming was not measured: the owner's team fights a boss at stage 11288. A
  uniform darkening of the captures makes the new-style cards' orange border miss from 0.95 of
  the light, the blue mode button's probe from 0.97 (it goes first, comes back last).
- Review of the changes (three reviewers, three verifiers, the same day), fixed before the
  build:
  - the bin: the old flow (a read, 300 ms, a read, then a tap that hovers 150 ms, 1 s in safe
    timing) could click the next mail's bin with a deletion slow to show, its rewards lost. Now
    the pointer goes onto the bin first, the mailbox is read from there (no green Claim, no
    "!" on the selected mail, the bin where it was), the click follows at once, and the next
    step waits (5 s at most) until the thumbnail shows the deletion; a bin that changes nothing
    ends the visit with a diagnostic;
  - the hero guard: a reference level read at the start of the step missed a step started in
    the dark, and the probes miss long before the mean level falls under 0.75 (the shoulders).
    New style: the mode button tells a dimming from a real miss (no level, no capture of the
    client); a step that starts with the button gone waits for it (4 s at most). Classic: the
    level guard, with a read after the pass: a miss read under 0.95 of the light then runs the
    pass once more. Waits are bounded by a deadline (g.now()), a timeout ends them for the
    step;
  - the arena's buy popup: its X looked for in the popup's band (canvas 0.5..0.95 x
    0.1..0.6), not over the whole client (0.9 s and 350 MB at 4K);
  - the new style's main screen taken as reached with the bag panel still open (its mode
    button stays in view): the bag is closed there (over 136 captures with the mode button,
    the bag's X probe reads only on the 4 with the bag open);
  - main screens in the close X tests (a red moon, a "Sale" chest, the gear, a chest on snow, a
    dragon at 1920x800): no X read, big_close clicks the corner's gear;
  - a "!" of a mail just claimed can be slow to go: read three times, 500 ms apart, before the
    visit ends on "rewards but no Claim";
  - a completeness pass found the mailbox's title read on both sides of "Mailbox": where the
    activity overlay shows in the captures (older Windows 10, a macOS fallback) it sits on the
    client's top-left strip, over the left side, and the mailbox never read as open. The
    right side alone decides now (the same verdict over the 628 local captures and
    diagnostics, 31 open; the overlay painted over the mail captures, all still open). The
    MailDelete texts of the app now say that notices without rewards are binned too (the new
    mailbox has no "delete read" button), and the README's big_close and mailbox lines were
    brought up to date.
- A second review (four reviewers and a completeness pass, the same evening), fixed before the
  build:
  - the bin and the user: the mouse guard's pause (the user's hand on the mouse, or the game
    brought back to the front) could fall inside the bin's click, after the read that cleared
    it: a mail with rewards picked by the user during the pause was then deleted. The bin is
    clicked only when no user input is pending and the game did not have to be brought back
    since that read (`Game.click_screen_if_calm`), and the deletion is measured from the same
    capture as that read;
  - the selected mail out of view: its "!" sits on its list item, which a scrolled list or the
    activity overlay hides (not capture-safe, 520 x 100 px at client (12, 2): over the first
    item at 1024x576 and smaller, up to 1366x768 with display scaling, on a Retina Mac). The
    bin now needs the selected item in view whole or its Claim grey. The item's light orange
    runs from (255, 219, 129) at its top to (247, 185, 88): the mask now takes the whole
    gradient, a band 117 canvas px tall at every size (105 needed, gaps up to 30 joined: a
    notice's title cuts it by 16). Otherwise the mails marked "!" are claimed first, then the
    visit ends with mail-selected-hidden.png;
  - the mailbox's title: the right part of its bar reads 1.0 on every mailbox capture, 0.606 at
    most elsewhere (the sky at 1400x1009), 0.571 on the character window's tabs (0.643 without
    their labels): TITLE_SHARE 0.6 to 0.85;
  - the visit's end: big_close until the mailbox is gone (3 tries), then the step stops and
    the runner's recovery takes over, rather than the next step running over the mailbox.
    `read().ok` (the rewards popup's green OK) is no mailbox sign: it reads on 11 other screens;
  - hero upgrades: the mode button is read with the centred bottom bar's anchor. The style
    probe's own anchor follows the window's right edge: from about 2.25:1 it misses the button
    (1920x800: the hero step waited 4 s each cycle, then ran on the level guard). Read now on
    the captures at 1280x720, 1400x1009, 1600x1000, 1920x800 and 1920x1009. A classic pass
    that ends in the dark (its last misses read on the way down) waits for the light and runs
    again. A card or hero read lit, the screen dark when its click comes (after a hover of
    600 ms on the new-style row, 150 ms, or 1 s in safe timing, in the classic one-click
    mode), is held and read again in the light, at most 3 times a step: live, the pointer on
    each of the seven cards for 0.7 s (none upgradable then), the mode button still read. Two
    tests that passed with the guard off now fail without it;
  - the close X tests: the corner X pasted alone over the arena, both X's in view.

## 2026-12-15 — a map click that opens the shop (a player's report; the owner's 1920x1009 captures)

A player (version not given): "It sees the one open shadow mission and tries to start it. But
instead, it ends up in the shop (clicks the shop instead of the mission), both are quite close
to each other (screen). Then it stays in the shop for a few seconds, closes it, and restarts
its cycle. And this repeats several times", until the map's refresh took the mission away.
Shadow missions came with game 8.2.2 (2024-11-12): 2 squads, about 7 h. Client px at
1920x1009 (Epic, the owner's PC; logical y = client y + 31) unless said otherwise.

- The map's HUD counters (top-right anchored, canvas scale) are drawn at y 14..56: the squads
  counter x 1150..1315, the honor laurel and box 1350..1510 and its green "+" 1504..1547, the
  gem and its box 1560..1720 and the gems "+" 1714..1756; the map's X 1810..1880 x 22..92.
  Their buttons take clicks below what they draw: a click at y 63 under the squads counter
  opened the Squad popup (captures/map_pin_63.png), while the Doomfire icon at (1300, 75)
  opened its own popup (2026-09-05). An icon label-detected at the "2 Squad" point
  (1533, 98) of the map in place sits at client (1533, 67), 11 px under the honor "+" (at
  1920x1080 the centred map puts it at y 102); the detection clicked icons from client y 61
  (MAP_DETECT_HUD_BOTTOM 92). Now 108: client y 77, 21 px under the drawing at every size (the
  guard and the HUD both scale from the top with the canvas, so in screen px 15 at 1280x720,
  35 at 3024x1709); an icon above is clicked in the pass with the map dragged down (220 px
  lower: 205..494 px for every fixed point at the 15 sizes computed). On aligned maps the
  guard newly leaves only the north points (1533, 98) and (1290, 99) of canvas-scaled maps
  (and (1104, 43), (1300, 26) at some sizes), all reached in that pass. Report G8N62Y's map
  (1920x1017, Steam) was fitted (0.934) and 180 px above its place in all its captures, round
  two's after the realignment too (its alignment off for that run): its Doomfire label at
  client y 89, icon 72 in that pass (guard 78), is now left on every visit while the alignment
  stays off; aligned, it shows at about y 250 (review of 2026-12-15; whether 0.3.37's click at
  y 72, between the Squad popup's 63 and the icon's own 75, opened the mission was never
  seen). The fixed list (used only under 706 px tall) drags its north points (y < 100) 80 px
  down before the click: (1533, 98) is clicked at y 147 at 1920x1009, about 102 at 1366x697.
- The shop (captures/shop_now.png, shop_scrolled.png, shop_page.png and 8 more): a view over
  the whole client, its X at (1846, 52), where the map's own X is. The tap beside the
  popups (map_close.beside, (1562, 504)) lands on a deal card's picture (Champion's tribute);
  the price buttons sit at y 775..833 ($1.99 at x 1390..1640), a green "Free" on the Mystery
  box card. mission_popup reads no panel on the 11 pages. Before this fix such a screen was
  read as unknown (UNREAD), tapped twice beside, left open, and the map section stopped: the
  runner's recovery closed it 12..22 s later, and the next visit, its memory cleared, clicked
  the same spot again.
- The strip (map_close.look_of's three columns at 0.325..0.385 of the canvas width right of
  the middle, around the tap beside, over the band's 24 rows) against 10 maps (other days,
  one dragged, the zoomed-out map): 114 other screens of the captures (the shop pages, the
  token and Rift shops, the battle pass, the merchants, quests, the main screens of both
  styles, the character page, the guild, Steam's start...) moved 0.21..1.00 of its blocks by
  more than 40 levels, with a correlation of their brightness to the map's of 0.41 at most
  (over the 24 rows; over the upper 18 that the review below kept, 0.76);
  the Squad popup, which dims the screen, 0.43 with 1.00 against the map it opened on; the
  mission popups 0.00 against theirs (and on the bench at every shape and placement); no map
  against another. The maps' strips vary by 12 levels, the dimmed one by 6. covered():
  0.15 moved and a correlation under 0.8, or, on a strip of about one colour (under 3 levels),
  0.5 moved. The looks of 28 of these captures are the fixture map-looks-dec15.npz; the shop's
  Daily deals (a quarter of the size, its X cut whole) is shop-dec15.npz, drawn at every bench
  shape with its X read by close_x where it is drawn.
- The start popup with too few idle squads, seen on the owner's bot at 12:19
  (diagnostics 20261215-121920-mission-dialog-unknown.png): a silver War mission, "Required
  squads: x2" and a red "You do not have enough squads.", no Start and no Complete instantly,
  its X at about (1497, 207). Read as an unknown popup, closed by its X, the next mission
  started. A Start that opens the shop is thus unlikely; it is handled anyway (the shop closed
  by its X, the mission left alone for 30 min).
- The owner's logs: 664 missions started, no shop and no unknown screen after a mission click.
- Review of the change (4 reviewers, each finding verified by another agent; scratch tests and
  mutations): a desktop notification over a maximised client's bottom-right corner (a Windows
  11 toast, 364 px wide, 12 px from the edges, above the taskbar; KDE's too) covered the
  strip's last rows: from 130 px tall (light) / 150 (dark) at 1920x1009, 90..110 at 1280x720
  and 1366x768, 120..140 at 1440x900, 1600x900 and 1280x1024 (never at 1920x823), moving 0.17
  of the strip with a correlation of 0.19..0.58, the band still. It read as a view: the map's
  own X, which close_x reads on every map, was tapped (the map left, the section stopped, the
  spot held 6 h). Fixed twice: the strip's upper 18 rows only count (COVER_ROWS; then a toast
  needs 320..350 px at 1920x1009, 230..260 at 1280x720; rows 0..15 give the same answers,
  the upper half alone does not), and a view must change the centre too when the map's look
  before is known (over_map; every view measured moved the band by 0.33 at least against
  every map, ns_mail; 6 of the 144 under 0.40). The bench's toast (160 and 420 px, after a
  click that opened nothing or a start) taps nothing. With the rows cut, report G8N62Y's strip
  of sea is flat (2.3 levels between its blocks, 4.9 on all 24 rows): the moved share alone
  (0.5) missed 6 of the 15 views against flat strips of 40..140 levels (the scrolled shop 0.39
  at 77, the battle pass 0.17); now a pattern where the strip was flat (6 levels or more:
  every view but the tavern's two, 0 and 5.9, which move most of the strip) covers it too. The
  175 real 1920x1009 captures against the 10 maps: the 144 other
  screens covered against all 10, the maps and popups against none (two against the dragged
  map only, a comparison the bot never makes); G8N62Y's six maps against the 144 screens:
  all covered, none against another. The Squad popup's dim (out = 0.50 in) over flat sea of
  80 levels or more reads as a view (benign: its own X is read at (1259, 76) and closed, and
  the spot it opened from, within the squads counter's reach, is held); no real map has such
  a strip, and a dim rule (a strip whose pattern keeps its order) was left out: a view with a
  gradient over sea with one would read as a dim, and be tapped beside. Also fixed: the fixed
  list's wait before a north point held nothing and named no point (the last point clicked
  again after the reset); a screen the last fixed-list point opened late (it is read once,
  1 s after its click) was held against the next point (each visit held another innocent
  point and the shop opened again: now both are held when the next click came less than
  3 s after a click that showed nothing); a hold made while the clock ran ahead lasted the
  clock's jump (now dropped beyond 6 h from now). Left as they were (before this change too):
  a late view after a drag (no look to compare: the real troop probe fails on every shop page,
  so the search ends there), and the drag back of a pass that stopped on a view that stays
  (a press at (350, 600) moved 220 px up, on a deal card's edge, no price button on its path).
- Second review (3 reviewers, each finding verified by another agent; scratch benches, real
  captures, mutations of every new guard):
  - A start popup that opened late, seen with no look of the map before its click (Watch.ref
    None): only the strip tells a view its Start opens, and a notification over the strip
    after the Start (a stack 0.31..0.40 of the client's height at the bottom right, light to
    dark, or one of 100..270 px at its top right: Windows 10 with the taskbar on top, a KDE top
    panel) read as one: the started mission held 30 min and not counted, the map's own X
    tapped (or, the X under a top notification, the map section stopped). It is now waited
    out: NOTE_POLLS more reads, about 7..8 s (a Windows toast shows 5 s; 6.55 s of waits and
    their reads, fourth review), before a view is taken.
  - Display scaling (150..175 %) on a small window in the screen's corner: the toast (546 px
    wide at 150 %) reached the band's right third, 220..300 px tall (light; dark 230..340) at
    1280x720 and 1366x768, 280..380 at 1440x900, never at 1920 widths up to 175 %; a click
    that opened nothing then held its spot 6 h and tapped the map's X. Now the strip's top 9
    rows must change too (3 of their 27 blocks, or a pattern where they were flat): each of
    the 144 views moves 7 at least against the 16 maps, none of the 2307 covered pairs of the
    181 captures is lost, nor any against flat strips of 20..200 levels; a notification at the
    bottom right needs 0.56..0.6 of the client's height (dark/light at 100 %: 605/585 px at
    1920x1009, 646/625 at 1920x1080, 416..458/402..442 at 1366x697, 1280x720 and 1366x768,
    538/519 at 1440x900 and 1600x900; 0.56..0.59 of the height at 150..175 %). Under that a
    notification over the band is read as before this change (unknown: one tap beside, at
    mid-height: on the map, or on the notification itself once it is taller than about 0.47 of
    the client's height, from 342 px at 1280x720 at 150 %; before this change too). Not
    taken: the band's left half only, for over_map (a view drawn over the right half only
    would read unknown and be tapped beside, maybe on itself).
  - The fixed list's hold of the points before chained: each point's combined hold was the
    next one's, so a screen held the whole run of points that showed nothing (12 in the first
    run of the default order, 57 later) for 6 h. Now only the points clicked less than
    LATE_MS before the screen's click (2 at the bench's 1.0 s spacing; about 1.1 s in the game:
    a read costs 15..35 ms). Not "the last point's own hold only": a shop the point two clicks
    back opened 2.4..2.9 s late is read after the next click, and that point is the one to hold.
  - A view a click opened after its wait (LATE_MS) but before the troops' probe ended the
    search with nothing held: the real probe misses on the 9 shop pages, the token shop and the
    5 Rift shop captures (it reads on 12 of 15 maps); map_redeem's clear then closed the view
    and the spot was clicked again after the memory's reset. A probe that fails right after a
    click that showed nothing now looks first at what that click left open (labels mode; in
    the fixed list the probe follows the read within milliseconds). The bench's probe misses
    while the shop is open.
  - The fixed list's hold line no longer says that the mission may be reached elsewhere.
  - Kept: the correlation over the strip's upper 18 rows. It reaches 0.76 at the captured
    places (now_full against the dragged map); over maps moved by up to 300 px, 0.81 for the
    Quests page (no view read against 3 maps moved 20..28 px; the map has no quests button)
    and 0.65 for the views a map click opens (the shop's pages, the token and Rift shops, the
    town and the main screens). Over the 24 rows it would stay at 0.62, but the Squad popup's
    dim (or an unread popup's) under a dark 230 px stack would read as a view (0.59; over the
    18 rows from 400 px dark, 235 light: see the third review).
  - New tests pin the run's bound, a north point's screen as its own, a Start's screen after
    an empty point, a late popup seen at the check, the north drag's check, the flat branch's
    thresholds, a screen of one colour, the Squad dim under a notification, a notification
    after the Start (640 px), the late Start under notifications (640 px at the bottom, 300 at
    the top), a popup slow to go under one, and a second close try under one.
  - Left (BACKLOG): a notification over a late Start with no look before that outlasts the
    wait for one once the popup went (from about 7..8 s for one that slides in as a slow
    popup goes, about 12..14 s for one shown from the Start; fifth review); one 0.6 of the
    client's height or more on a small window at 125 % and up (1280 widths from 0.65 at
    125 %); a start popup that goes 3.6 s or more after its Start gets its
    X tapped once it has gone (before this change too: the tap lands on the map at
    (1498, 203)).
- Third review (3 reviewers, each finding verified by another agent; scratch benches whose
  reads cost the game's 15..35 ms, real captures, mutations of every guard):
  - The reads around a late screen (before this change too, unless said): a shop that showed
    between the check before a click and the look taken just before that click had its look
    taken for the map's: the click landed on it and nothing was held (in the whole visit the
    shop was then left open under claim_campaign's first tap; the campaign's icon point falls
    on a deal card of shop_now.png, its "Conq..." at 550 gems). The look before a click is now
    compared with the one before the last click: a change of the centre (every view changes
    it; a notification over the strip alone does not) is read first as what that click left
    open, then the point clicked on a look taken again (the fixed list's waited for the second
    round until the fourth review).
    The wait for a late popup read last up to LATE_POLL_MS before LATE_MS: a shop that showed
    in that gap (2.78..2.995 s after its click at read costs of 15 and 35 ms) was missed by the
    wait before a north point's drag, or that point's own before the drag back (each drag
    drops the look before the click), and the drag and the next click went onto it; it now
    reads last at LATE_MS. The fixed list ended without waiting out its last click (read
    once, 1 s after it): a shop that click opened later was left open (claim_campaign's tap on
    it) and the point clicked again the next visit; the last click is now waited out until
    LATE_MS, also before the list ends on a troops' probe that fails. The wait for a popup to
    go did not confirm its last read: a start popup that went at it (3.3..3.5 s after its
    Start) was taken for one that stayed (not counted, "stayed open after Start; closed").
  - The fixed list's points held with a late screen (new in this change): the bound was taken
    at the click that read the screen, so a point clicked 3.4 s before the last read that
    showed nothing was held too; the bound is now that read (a point clicked LATE_MS or more
    before it would have shown its screen there).
  - A notification at the top right of a small window at 150..175 % (Windows 10 with the
    taskbar on top, a KDE top panel; from 0.23..0.59 of the client's height, light to dark)
    covers the strip's top rows and the band's right side: after a click that opened nothing
    it read as a view (no X read under it: the spot held 6 h and the map section stopped; at
    1280x720 175 %, 200 px light, 220 dark), and so did a stack at the bottom right 0.56..0.6
    of the height on a small window at 150 % and up (from 0.65 at 125 % on 1280 widths; the
    map's own X tapped). A screen a click or a Start opens over the map is now waited on for
    NOTE_POLLS reads (about 7..8 s) before it is taken for a view, as a late Start's already
    was: a notification that slides in after the look before the click (or the Start) goes by
    itself (nothing after a click, the mission counted after a Start), nothing held or
    tapped; a view is closed about 7.4..8.4 s later than before at reads of 15..35 ms (its X
    9.6..10.8 s after it shows, 8.7 s on the bench; the shop a Start opens 13.0 s after the
    Start on the bench, 14.4..16.3 s at those reads).
  - Kept: the Squad popup's dim under a notification over the strip (from about 235 px at the
    bottom right, 76..200 at the top right, at 1920x1009; light ones need less) reads as a
    view, its spot held 6 h, now after the NOTE_POLLS wait: closed by its own X at (1259, 76)
    when the notification outlasts that wait (one at the top right at 175 % hides that X: the
    map section stops), tapped beside at (1562, 504), outside its frame, once it has gone (a 5
    or 7 s one); it opens from a click within the squads counter's reach, which the HUD guard
    keeps off. The tap beside, when a notification over the band reads as something unknown,
    lands on the notification once it is taller than about 0.47 of the client's height (its
    app may come to the front; the foreground guard brings the game back); a wait for it
    before the tap beside (close_unread) was not taken.
  - New tests pin the race at each of the bot's reads from a click to the next (both modes),
    the wait's last read at LATE_MS (before and after a north drag), the last click's late
    shop (also when the troops' probe misses after it), the held points' bound (also at the
    check before the next click), a popup that goes at the wait's last read, the top-right
    notification at 1280x720 175 % (also one shown 6.5 s, wherever it starts between the
    reads: NOTE_POLLS 16 outlasts it by about 0.2 s, 15 reads let one shown from just before
    the click's read stay), a 7 s notification and one
    sliding in as the popup goes after a late Start, the lengths of the waits after a Start
    that opens the shop (13.0 s from the Start to the X), the stop on a late view with no X
    seen at the probe, the run at reads of 50 and 100 ms and its resets, and the strip's top
    rows (a notification from just under them on the real maps, 590 px on the bench, over a
    strip of open sea).
  - Left (BACKLOG): a notification already over the strip when the look on a late start popup
    is taken, gone by the first check that the popup went (a strict xfail test); a screen that
    opens more than LATE_MS after its click (taken for the screen of the last click before the
    read that sees it, not always its own: BACKLOG) or late after a drag, and before a north
    point's drag (the drag and the click go onto it); map_redeem's views (after a tap on the
    mission list or a speed-up) and map_clear's are closed without the wait for a
    notification.
- Fourth review (3 reviewers, each finding verified by another agent on scratch benches; 17
  findings confirmed, minor or wording, 3 of them as before this change):
  - The fixed list's point whose check found a late screen was left for the second round,
    and in the second round for the next visit (its mission a visit late when it was in the
    memory in the first); it is now clicked on a look taken again, as with the labels (a north
    point, a popup shown during its drag, still waits for the second round, or the next
    visit).
  - A mission popup read at the end of the wait for a notification was dropped: a start popup
    that opened late, or was hidden by a stack of notifications over its place, under a
    notification read as a view with the click, was closed unstarted as part of that view
    (its spot held 6 h) or left open with the map section stopped (before this change: at
    once). It is now read again as the click's own popup, once: a start popup is started,
    another closed as a popup, except under a top-right notification still up when that
    wait ends (about 4 s of polls once a panel reads, 5.3..6.6 s after the click on the
    bench), which hides its X: the map section stops, nothing tapped, as for one shown on
    time under it (fifth review).
  - The hold came only after the wait: a Stop or the mouse guard's new cycle during those
    7..8 s left the spot free, its shop opened again by a later click. It is now held when
    the wait is cut short, whatever covers the strip then: a notification that would have
    gone holds its spot 6 h too, in the fixed list with the points clicked less than LATE_MS
    before (since the fifth review a Start's mission too, 30 min, when the Start's own waits
    are cut short).
  - The wait is about 7..8 s, not 6.4 s: 16 polls are 6.55 s of sleeps and 51 captures of
    15..35 ms. The Squad popup's dim under a notification that goes within the wait is tapped
    beside, outside its frame (its spot still held), no longer by its X; close_view's status
    line says "closing it", where the tap goes being decided after.
  - New tests pin the check before a click when its screen has no X (both modes: the map
    section stops, nothing tapped) or is a start popup (counted), the fixed list's point
    clicked after its check (also in the second round), the probe that misses on a shop
    (the list goes on once it is closed), the late shops with no X at a probe miss and at the
    list's end (the section stops), a notification from any read between two clicks, one
    that outlasts the Start's wait (the mission counted), the Squad dim under one that goes,
    a start popup read in the wait for a notification (late, or hidden under a stack), the
    hold when the wait is cut short, and the held points' bound from below (2.75 s held).
  - Left (BACKLOG, strict xfail tests for the first three): a notification already in the look
    before a pass's first click (the visit's, after a drag or a north point), so in every look
    after it, and gone after any click of that pass reads as a view after the wait (as before
    this change, at once; after a Start the section stops, the mission not counted unless the
    notification goes once the Start's wait has read the map as before), also within the wait
    that ends the fixed list, which holds its last points (the window after the last click was
    up to 1.0 s, now up to LATE_MS); one that slides in between a click and its Start and
    outlasts the Start's wait (about 5 s) leaves the started mission uncounted after a tap
    beside on the map (two when it outlasts that close's wait too, the section stopped when it
    outlasts both); one over the popup's place that outlasts the wait for a notification hides
    the popup the click opened (its X read as the view's: closed unstarted, the spot held 6 h;
    the section stopped when it outlasts that close too); a view a north point of the fixed list
    opens between its wait and the troops' probe (3.05..3.8 s after its click on the bench) is
    left open under claim_campaign's first tap, on a deal card of the shop (as before this
    change); a view the player closes during the mouse guard's pause is read as a notification
    that went, its spot not held.
- Fifth review (3 reviewers, each finding verified by another agent on scratch benches; 24
  findings confirmed, minor or wording, none that adds a tap on a view or a purchase risk; older
  taps on a late shop, reproduced by one of them, are in BACKLOG):
  - A Start's mission is now held (30 min) when the Start's own waits are cut short (its wait
    for the popup to go, and a late Start's wait for a notification), as a click's spot
    already was in the wait for a notification; harmless when the Start did start it.
  - The stuck line of a mission popup now says "two close taps, or nowhere safe to tap": none
    is made when its X is hidden and the strip reads covered.
  - New tests pin the fixed list's point clicked after a popup at its check (in progress, or a
    start that leaves troops; one that takes the last troops ends the list), a late popup in
    progress read in the wait for a notification (closed by its X, nothing held), the hand-off's
    bounds (after a click only, once, with the same hold), and a Start's mission held when its
    waits are cut short. The mutations run on the round's code are all killed.
  - Left (BACKLOG, strict xfail tests): a mission popup closed under a notification gets no wait
    for it (map_close): one at the top right of a small window at 175 % that hides its X leaves
    nothing safe to tap, so the map section stops at once, nothing tapped (0.3.37 tapped beside
    it and closed it), also for a late one read in the wait for a notification; a stack still
    over the strip and the band about 5.5 s after the popup's X tap (6.5 s at reads of 25 ms:
    the close's wait confirms each read once no panel shows) reads as a view (the map's own X
    tapped at 1366x697, or the section stopped); a notification in every look since a pass's
    first click, gone after a later one. A wait for a notification in map_close, before it gives
    up or takes an X for a view's while the strip reads covered, would settle the first two (a
    change in a step that map_redeem and map_clear share, left for later).
- Sixth review (2 reviewers, each finding verified by another agent on scratch benches; 16
  findings confirmed, 3 minor, the rest wording or tests, none that adds a tap on a view or a
  purchase risk; one refuted):
  - A Start's mission is held from its press on: a cut in the settle right after the press
    (START_TAP_MS) held nothing, and the next visit, after the memory's reset, pressed that
    Start again and opened its shop a second time. The press is now sent with no settle and the
    settle waited in the held part (fast timing: its reference now read after the press, so
    0.5 s, not 0.35 s, when the popup goes with the press; up to 0.75 s, as before, when it goes
    late in the settle). A cut in the hover before the press holds nothing.
  - The hold after a cut is best effort and said: one that cannot be written (MapStartState.ini
    locked by a sync tool or an antivirus) no longer replaces the Stop or the mouse guard's new
    cycle with its error, which the runner took for a failed step (the game brought to the
    front, the pointer onto the shop's X); "Map: cut short; ..." says the hold, and the next
    visit's count says "left alone (another screen opened there, or a wait cut short)".
  - The stuck line of something unread says "two close taps, or nowhere safe to tap" too.
  - New tests pin the hold from the press on and none in the hover before it (safe and fast
    timing), a hold that cannot be written, the line that says it, the hold made before
    close_view (a cut while the view's X is tapped), and the hand-off's hold on the bench; the
    long-stack xfail at 1366x697 clicks the points it means (the fixed list there).
  - Docs corrected: a view a Start opens more than about 0.65..0.75 s after it is not seen as
    the Start's (BACKLOG; the release notes said 3 s for it too), the close's wait after a
    popup's X tap is about 5.5 s, not 3 s, a notification between a click and its Start gets a
    second tap beside before the section stops, and one in the first look gone after a Start can
    leave the mission counted, the section stopped at the next check. Left: as after the fifth
    review, and that late Start's view (after a drag, under the drag back and claim_campaign's
    first tap: BACKLOG).
- Seventh review (2 reviewers, each finding verified by another agent on scratch benches; 8
  findings confirmed, 1 minor (a sentence of BACKLOG), the rest timing figures, wording and
  tests, none that adds a tap on a view or a purchase risk; none refuted):
  - The hold made before a view's close is said also when that close is cut short (a Stop or the
    mouse guard's new cycle while its X is tapped): the line came after close_view only.
  - New tests pin the hold after a cut in the wait for a notification on a click's view (said,
    "cut short"; best effort: one that cannot be written lets the cut through) and the line of a
    hold whose close is cut; the round's mutations are all killed by them.
  - Docs corrected: in fast timing the Start's settle, its reference read after the press, lasts
    the full 0.5 s when the popup goes with the press (0.35 s before; kept: a reference read
    before tap_screen would come before the hover, where the old one came after it), so a view a
    Start opens more than about 0.65..0.75 s after it is not seen as the Start's in both
    timings, and a 5 s toast's window on a late start popup is about 0.85 s in fast timing; a
    view a Start opens late, after a drag, is not closed by map_redeem's clear (the drag back
    and claim_campaign's first tap on it: BACKLOG). Left: as after the sixth review.

## 2026-12-16 — the end of a map visit with Campaign=0 (report 89H9TQ; the owner's captures)

- The report: three cycles from 17:05 to 17:09 said "No troops found - leaving maps", then six
  "mode button shows unknown, clicking 1 time(s)" and "Could not set the Next milestone mode":
  nothing closed the map with the campaign switch off, and the hero step clicked the map's Rank
  List (its mode button search found it at logical (1787, 988)). The capture of 17:05
  (1920x1009, a mission popup open on the map) reads the map's X at (1846, 52), ahead of the
  popup's (1497, 204).
- The end of the visit reads the map's X before it taps (map_redeem._map_x): close_x by its
  look, or DIALOG_CLOSE_X at its place. On the owner's captures both read on the nine of the map
  (eight sizes: 1280x720, 1280x1024, 1366x768, 1440x900, 1600x900, 1600x1000, 1920x823,
  1920x1009; the X at (1227, 37) at 1280 px wide, (1846, 52) at 1920x1009, (1859, 43) at
  1920x823), and neither on six main-screen captures (1920x1009 and 1920x1080, the classic
  gear's among them): no X read, nothing tapped.
- Review of the fix (2026-12-16, two reviewers, each finding verified): 7 findings, all
  confirmed. In fast timing the end's read came 2.2 s after the last list tap and its X's tap
  2.35 s after it: a popup 2.25 to 3 s late (inside LATE_MS) took the tap or came after it, and
  the map stayed (the bench now counts a close tap made while a popup is coming as taken by
  nothing); the tap is waited out until LATE_MS. With the map not open at the end, big_close's
  blind tap was the classic gear (its settings window, and the hero step's mode toggle on its
  Save and Exit at 1920x1009); nothing is tapped without an X now. The bench drew the map's X
  centred with the map capture; it draws it at the corner, canvas-scaled, for the end's test at
  every shape (corner_x). Docs: three. The [Actions] switches' audit found one more, outside
  this fix (AlchCollect: BACKLOG).
- Second review (2026-12-16, with the bars): for the map's end, 6 of 7 findings confirmed. A tap
  on the map's X the game takes 1.5 to 2.5 s late was tapped again once the map had closed, on
  the main screen's gear (the settings window: a false stop, or the window under the hero step):
  the X is now read until LATE_MS after the click before a second tap. In fast timing the first
  map click came 1.7 s after a list tap that showed nothing, under its popup more than 1.7 s
  late (up to LATE_MS): waited out too, from the click (Game.clicked_at; it was counted from
  after the tap's 1 s settle). A stop at the end said 'a mission popup stays open': 'the map's X
  stays'. Tests: the wait before the campaign at every delay, the wait's bound, the X readers on
  real main-screen crops (the gear is 52 levels from DIALOG_CLOSE_X's colour in the rect the bot
  searches, the probe's grown by 1 px, and 56 in the probe's own; its variation 30). Refuted: a
  hover tint of the classic gear (the owner's captures with the pointer on it show none).
- Third review (2026-12-16, of the second's fixes, with the bars; each finding verified): the
  map's X was read with the pointer on it after the tap, and a hovered button is drawn lighter
  (the bot parks its pointer before its colour reads elsewhere): an X unread under the pointer
  after a lost tap would end the visit with the map open, and a pointer left on its spot by an
  earlier tap would read as no map. The pointer is now parked on open sea (MAP_DRAG_FROM, where
  the map's drags start) 0.3 s before each read. Whether the hovered X is still read was not
  measured. Tests: the end's wait counted from the list click (it was checked against the time
  the code kept), the second tap LATE_MS and a hover after the first and the stop LATE_MS after
  the second, the X unread under the pointer. Left: a tap the game takes between LATE_MS and
  LATE_MS plus the second tap's hover late (3 to 4 s in safe timing, 3 to 3.15 s in fast) gets
  the second tap on the main screen's gear.
- Fourth review (2026-12-16, of the third's fixes, with the bars; each finding verified): tests
  only, and a BACKLOG condition. The park's wait (a hover's light fades: the bench's X unread
  0.2 s after the pointer left it), the park after each tap (both lost), the top and the bottom
  bar each judged alone in gone(), the calm click's time kept only when the click is sent (and
  in a dry run, as click()'s).

## 2026-12-16 — a fullscreen game picture between black bars (report 89H9TQ, a player's captures)

- The log: client 1920x1080 at (0, 0), "fullscreen", from 16:41 to 17:03 (the game restarted at
  16:53, fullscreen again): "Interface style: classic", twice "main screen not reached, assuming
  classic", nine "Expected screen (dialog_close_x) did not appear", two misses of the classic
  bag's X, twelve "brown title bar but no close X". From 17:03:47 a window, resized until
  17:04:24 and then maximised (1920x1009 at (0, 23)): "Interface style: new" at 17:04:29, and
  the bot ran as usual.
- The eight captures from 16:48 to 17:03: 1920x1080, rows 0..34 and 1045..1079 pure black (every
  pixel 0, 0, 0), the picture 1920x1010 between them; its first and last rows and columns are
  99.9 % not black at least (a pixel with every channel under 12 counted black). The capture of
  17:05 (the maximised window, 1920x1009): no black row or column. Why the game drew 1920x1010
  there is not known (its resolution setting, probably: a maximised window's client is 1920x1009
  on that screen); on the owner's fullscreen the picture fills the screen (4.2).
- The rules of platform/letterbox.py, from that: a bar line is 99.5 % black at least (every
  channel under 12) in its middle 60 % (an overlay in a corner over a bar: an FPS counter, a
  voice chat's widget); bars on one axis only, at both ends, 2 px at least, within 2 px of each
  other (the odd px of a centred picture); the picture's first line inside each bar half not
  black at least (a loading screen's logo on black reads as no bars); the picture's shape
  1.2..2.6. Measured on a capture of the screen, the game in front, for a frameless window only
  (a window with a frame draws its picture over its whole client), again at a read of the window
  made with the game already in front 10 s or more after; a change is read again 0.25 s later
  and the second capture decides (the first after the game comes in front can still show the
  window that was there); bars read are kept for a reading without bars while one of their
  places stays black (a notification over one of them), dropped when each place is half not
  black at least; other bars replace them.
- Review of the fix (2026-12-16, with the map's end: four reviewers, each finding verified): for
  the bars, the 8 findings of their two reviewers confirmed, and 5 of the docs' one. A corner
  overlay over a bar (a Steam FPS counter, an OSD, a voice widget: Unity draws its bars on the
  window's back buffer, which such overlays draw on) broke the whole-line rule from the first
  sight on, after every relaunch too: the middle part only. The Environment kept 'letterbox'
  after the bars went (that report's own run: fullscreen, then maximised): dropped with a client
  that has none. Game.focus()'s new read of a frameless window was not guarded: a game gone in
  the 2 ms between activate() and it ended the run ('Crashed, see log'). A relaunch said 'no
  black bars any more', then the bars again: a new window says nothing until its bars are read.
  The mask took 55 ms at 1080p (np.maximum: 6 ms, the same mask). The rest: wording (the cause
  of the 1010 px, the errors up to 60 px rather than 35, the 10 s, two misses captured rather
  than three). On the 578 images of the repository and the report's 9, the middle-part rule
  reads as the whole-line one.
- Second review (2026-12-16, of the first's fixes, with the map's end; each finding verified): a
  relaunch whose new window had no bars left the old window's bars the last line for good (its
  first read was silent, every later one equal to it): a new window now says that none are read
  on it yet when bars were said before. Bringing the game back to the front measures again only
  a window without bars taken out (the docs said every one). Tests: the mask's three channels
  (any one of them dropped passed the suite: the test pictures are lit in all three), the side
  bars' middle rows in gone(), the focus warning.

## 2026-12-16 — the alchemist's slots with "Collect finished experiments" off (the owner's captures and logs)

- On the owner's two alchemist captures (Windows, Epic, 1920x1009, 2026-12-15 and 2026-12-16)
  the idle Strange Dust and Exotic Coins slots read both their idle marker (yellow 0xFFC700) and
  their complete probe (GREEN_BUTTON): an idle slot's Start button is green, as a complete
  slot's Collect button ((11, 161, 8) at the Exotic Coins start point). The free Dragon Blood
  slot reads neither. Only the marker tells an idle slot from a complete one: the collect pass
  reads it first, and so does the start's skip with the switch off (AlchCollect=0). Inside the
  marker's probe only the '?''s dot is yellow, 13 x 10 px (Strange Dust: x 1279 to 1291, y 515
  to 524, logical); the green button's body is 216 x 49 px (x 1181 to 1396, y 739 to 787); the
  slots are 347 px apart.
- The owner's logs from 2026-12-09 to 2026-12-16 17:23 (the switch on, Dragon Blood only,
  1920x1009): 7632 visits; 1064 reads of the idle slot by its marker, 91 free experiments
  completed, 2 complete ones collected, 6475 paid ones passed, and 1157 starts, the sum of the
  first three. Most starts did not take: 1048 of the 1064 after an idle read were followed by
  another idle read at the next visit (16 idle periods, the longest 4 h 31 min, read about every
  75 s), so a collect click on an idle slot whose marker missed would not have started it
  either, and the starts do not show whether a marker missed. Inside those periods none did (no
  complete read between two idle reads). Of the 2 complete reads, 2026-12-16 10:12:24 came after
  a running experiment and its start took (running at the next visit); 2026-12-09 20:19:39, the
  first visit after a restart and idle at the next one, cannot be told from a marker miss. The
  Strange Dust and Exotic Coins slots are not run there.
- Reviews of the fix (2026-12-16, each finding verified): the thirds rule anchors Dragon Blood's
  entries to the centre and Strange Dust's and Exotic Coins' to the right (Strange Dust's button
  crop, read corner by corner, to the centre at its left edge), the markers to the centre row
  and the buttons to the bottom one. Off the 1920:1009 shape the places part: across, Strange
  Dust's and Exotic Coins' by 63 logical px at 16:9 (1920x1080, 1280x720, 2560x1440), 29 at
  1366x697, 21 at 1920x1032 and 32 at 2560x1302; down, on clients taller than 16:9 only, each
  row from the next by (h - 0.5625 w) / 2 client px: 9 logical px at 1920x1100, 12 at 1440x829,
  23 at 1920x1129, 31 at 2560x1529, 56 at 1600x1000 and 213 at 1280x1024. The owner's capture
  drawn with one anchor for the whole panel and read by the bot's probes: with the panel
  centred, an idle Strange Dust or Exotic Coins slot read no marker (13 px wide, read 63 px off)
  while its green button (216 px wide) still read, so the switch off left it unstarted at 16:9;
  with the panel right-anchored, Dragon Blood (at 1366x697, 1920x1032 and 2560x1302; at 16:9 its
  green button read only on its edge). Read at four places (centre or right, centre or bottom),
  the marker still missed a panel anchored to the top at 1440x829, 1920x1111 and 2880x1658
  (aspects about 1.71 to 1.75; 1680x979 too, a 1680x1050 screen with the window maximised),
  where the green button still read. Read at its own anchor, the green button fell past a
  centred panel's Strange Dust and Exotic Coins buttons at aspects about 2.03 to 2.12
  (2880x1369, 1920x920, 2200x1080), off them once the read is shifted past about 61 and 65
  logical px, while their start points, nearer the buttons' middles, stayed on them up to about
  110 and 102 (their green bodies end at x 1396 and 1743 on the owner's capture), so the start
  click collected a complete slot with the switch off (0.3.38 did the same). Both are now read
  at six (centre or right across; top, centre or bottom down). On the bench that draws the panel
  with each anchor (tests/test_alchemist_free.py) each place is needed for the marker: the top
  ones for a panel anchored to the top at 1600x1000, 1920x1100, 1440x829, 1680x979 and
  2560x1529, the centre-row ones for one anchored to the centre row at 1600x1000 and 2560x1529,
  the bottom ones for one anchored to the bottom at 1600x1000 and 2560x1529. The green needs the
  centre column for a panel centred across at 2880x1369 and 2432x1080, and at 1920x920 in the
  test of a green read falling past the button (no read in the right column finds any slot's
  button at 2880x1369 and 1920x920, nor Exotic Coins' at 2432x1080), and a single place only for
  Strange Dust at 1600x1000 with the panel in the right column (the right column's read in the
  panel's row). No complete slot drawn there next to idle ones reads a marker, and each slot's
  green button is read in every case. The reviews' own tests, drawing the owner's capture, pass.

## 2026-12-17 — the alchemist's panel and the town at 12 client shapes (Epic, the owner's PC)

The game's window resized while the game ran (the owner's bot stopped from 07:57 to 08:04 and
relaunched after; the window's placement saved first and put back after, maximised 1920x1009):
the client set by platform/window's set_client_size (what tools/window_tool --client calls) at
the screen's top-left to 1280x720, 1600x900, 1600x1000, 1500x1000, 1280x960, 1250x1000,
1000x1000, 1920x960, 1920x914, 1920x810, 1920x720 and 1920x540, the pointer parked on the
window's caption bar, one capture of the alchemist (Dragon Blood running, its speed-up costing
gems; Strange Dust and Exotic Coins idle) and one of the town at each shape. Captures in
captures/alch-panel-20261217 (1:1, not committed; the town at 1280x960 and 1920x540 is in
after-entry-<shape>, town-<shape> shows the main screen there).

- Method: landmarks cut from the 1920x1009 capture, scaled by s / s0 (s = min(w / 1920,
  h / 1080), s0 = 1009 / 1080), found by normalised cross-correlation (sub-pixel peak) in each
  capture, their centres compared with where each anchor (left, centre or right across; top,
  centre or bottom down) puts them. Correlation 0.89 to 1.00 for the alchemist's landmarks,
  0.76 to 1.00 for the town's (0.89 at least for its buildings). The idle slots' two "?" hexagons
  are one drawing: searched over the whole capture either may match, a slot's pitch away; near
  its own place each lies within 0.4 px of the centre anchor.
- The alchemist's panel is centred across and down: its "i" button, title, tabs, Strange Dust's
  and Exotic Coins' Start buttons, "Experiment time" box, "Experiments total" button and
  bottom-right corner lie within 0.6 px of the centre anchor at all 12 shapes; its X and the
  counters above it keep to the top-right corner (within 0.2 px). The thirds rule had anchored
  Strange Dust's and Exotic Coins' entries to the right and the buttons and start points to the
  bottom row: their start points 45 px off at 1280x720, 189 at 1920x810 and 446 at 1920x540
  across, 120 down at 1280x960 (and 45 across). The alchemist's figure, left of the panel, moves
  as he stirs (matched 0.56 at worst) and is not measured; the park point rests on the brew of
  the cauldron in front of him, centred too (its two handles within 0.3 px at all 12 shapes,
  correlation 0.87 at least), left of the panel at every shape.
- The town is one picture centred on the client: the alchemist, library, battles, magic
  quarter, tavern, oracle, engineer, exotic merchant and hall of heroes within 0.5 px of the
  centre anchor at all 12 shapes; the Map button keeps to the left edge's centre row (as
  TOWN_OPEN reads it), the title to the top centre, the X to the top-right corner, the chat
  bubble to the bottom-left corner (tests/test_town_picture.py holds the buildings' and the Map
  button's measured centres).
- The bot's own entry from the town (require_screen on TOWN_ALCHEMIST, left and bottom by the
  thirds rule; a scratch script on the code of 39131cb): the alchemist opened at 1280x720 (the
  point 45 px off) and 1600x1000 (56 across, 50 down). At 1920x810 (189 px off) the click on the
  town missed the building, and so did the retry through the main screen and the town; at
  1280x960 (45 across, 120 down) and 1920x540 (446), started from the main screen, the retry's
  click on the town missed it. The step ended on ScreenNotReached: the alchemist never ran at
  those shapes.
- Fixed the same day: TOWN_ALCHEMIST takes the town's centre anchor, every slot entry and the
  button's body (read corner by corner with the thirds rule's anchors until then) the panel's
  (atlas.ALCHEMY_ANCHOR), and the six places the marker and the green button were read at are
  gone. On the live crops at 1920x1009, 1920x540, 1920x810, 1280x960 and 1000x1000
  (tests/fixtures/alchemy-panel-shapes-dec17.npz) the reads at that anchor give: Dragon Blood
  its brown timer and a paid speed-up (orange 0.55 to 0.59, gem 0.083 to 0.085), no marker and
  no green; Strange Dust and Exotic Coins their marker and their green button, no timer and no
  Speed up (orange 0.004 to 0.022); every start and collect point falls inside its button.
- Checked live with the fix on 2026-12-24 (the owner's bot stopped from 00:51:19 to 00:52:38, the
  window put back after; the town in its Christmas dress, the buildings at the same places): the
  bot's own entry opened the alchemist at its first click at 1920x1009, 1920x810, 1280x960 and
  1920x540, and the three slots read as they do at 1920x1009 (Dragon Blood's timer and paid
  speed-up, the two idle slots' marker and green button). No slot was clicked. At 1920x810 the
  exotic merchant's point (thirds rule) fell on the Pirate ship's mast, where the click opened
  nothing, twice: the step would be skipped. At the centre anchor it opened the merchant, whose
  page is centred: its Upgrades and Market tabs lie where the centre anchor puts
  EXOTIC_UPGRADES_TAB and EMBLEM_MARKET_TAB, which take the thirds rule (189 px off there).
  Captures in captures/alch-entry-20261224 (not committed).
- Not measured: the other buildings' own screens at these shapes (their town points keep the
  thirds rule, BACKLOG), the classic interface style's alchemist (the account runs the new
  one), clients taller than 1:1.

## 2026-12-24 — the start popup of a mission of 3 minutes at most: "Free" beside the Start

0.3.36 to 0.3.38 did not start the World domination event's mystery missions on an account whose
bonuses shorten them (the owner; report DLUVRH, "It seems to find the mission, but gets confused
by the free button"): "Mission Start: Complete instantly shows no price; not started", 353 times
on the owner's bot on 2026-12-23 from 18:46 and 204 times in the report from 12:11 the same day.
0.3.35, which looked at the green Start only, had started and finished them on 2026-10-29/30; the
popup reader of 0.3.36 refused a start popup with no price, never captured by then. Two captures
of it, by the bots themselves: the owner's 1920x1009 (Epic, new style; "Original time 4:09",
"Real time 2:41", 1 squad) and the report's 1920x1017 (Steam, classic style; 5:09 and 3:00, 2
squads, a silver mission), client px, panel width W 1104 as read:

- The popup is the start popup of every mission (same panel, X, tiles, green Start) but for its
  orange button, which says "Free" with no label band and no gem. 3:00 exactly is free too.
- Green Start 958..1208 x 798..880 (0.226 W wide) and 958..1210 x 804..888 (0.228 W); orange
  0.230 and 0.232 W wide. Share of the orange's box in its own colour 0.86 and 0.93, 0 of gem
  purple and 0.003..0.014 of the label's brown; with a price 0.40..0.44, 0.023..0.025 and 0.33.
- The band of the two times (113,59,29) over the buttons, read 0.25 W each side of the panel's
  middle and 0.03 to 0.085 W over the Start's top: 0.83, 0.81, 0.85 and 0.84 of it brown on the
  four start popups at 1:1 (two with a price, two free), 0.39 on the two popups of a mission in
  progress (their progress bar covers most of these rows), 0 on the Mission Rewards.
- Under the pointer (the popup is read with it where the mission was clicked; two points of the
  fixed list, (1255, 853) and (1438, 871), lie under the orange): put on the paid Speed up of an
  in-progress popup, nothing clicked (captures/hover-20261224, not committed), it turns the
  orange (242,155,66) into (255,167,54). That light laid on the two "Free" buttons leaves 0.88 to
  0.94 of them orange, and the popup reads the same.
- Not enough idle squads (the report, 12:26: 1 idle, a mission of 2): the same popup with "You do
  not have enough squads." in red where the two buttons stand; closed by its X.
- Live on the owner's game (2026-12-24, their bot stopped, a scratch script running map_redeem
  from the fixed tree): at 00:13:30 the mission's Start was pressed and the popup went (27 idle
  squads, the map then empty); at 00:13:47 the next visit found it first in the list in the free
  layout, pressed the free speed-up, and confirmed its Mission Rewards (1 mystery box, 1 honor, 5
  shields). The gem counter read 19,477 before and after.
- The installed build did the same in its own cycles: at 00:43:06 it took the free mission
  refresh and started 18 missions, one of them short (00:43:32: 4:33 cut to 2:57, 2 squads,
  silver; 19,477 gems), and its next visit finished that one with the free speed-up (00:45:20).
- Not tried: the start popup's own "Free" (it would finish the mission at once). The Start is the
  button pressed in both layouts, so a price the reader misses costs nothing; the in-progress
  popup's paid Speed up changed its look with a game update once (2026-10-22), and three users'
  missions were completed with gems.

## 2026-12-24 — the events list and the Christmas events' pages (Epic, the owner's PC, 13 client shapes)

Client px at 1920x1009 (logical y = client y + 31), the owner's bot stopped; the captures are in
captures/xmas-20261224 (not committed), reduced crops of them in tests/fixtures/christmas-dec24.npz.
Twelve other shapes by resizing the window with the page open: 1280x720, 1600x900, 1600x1000,
1500x1000, 1280x960, 1250x1000, 1000x1000, 1920x960, 1920x914, 1920x810, 1920x720, 1920x540.

- Events list: panel 415..1505 x 35..1000, X at (1489,47); active cards 473..1445 wide, at y
  262..415, 434..587 and 605..760, their bells at (1434, card top + 19); the "Upcoming events"
  header at y 819, then the grey cards. Three events were active: Frostfire Festival (until
  2026-12-25 10:00), World domination (2026-12-26 10:00), Winter festival (2027-01-01 10:00).
- The X of the pages: World domination (1715,93), Winter festival (1721,79), Decorated Heroes
  (1785,75, measured in September), Frostfire Festival (1846,52), 79 and 56 canvas px from the
  window's right and top edges at every shape. The bot tapped (1715,93) on all but Decorated
  Heroes: it misses the Frostfire X at every shape, the page stayed open, main_menu closed it
  later and the cards after it were not visited (World domination's finished challenge was still
  to claim on 2026-12-24; "card 1 opened a page that is not the event's and the list did not come
  back" in the owner's log). `close_x.top_right` reads the X of the Frostfire and Winter pages at
  the 13 shapes, and World domination's at 1920x1009; the dimmed X under a pop-up does not read.
- Between the list and a page, both ways, the game shows the main screen: from about 0.12 s after
  the tap to 0.2..0.5 s on this PC. Neither the list's X nor a page's reads on those frames.
- Frostfire Festival ("From December 10 to 25", 15 gifts, a free one each day): a cabin. The scene
  is centred within 0.7 px at the 13 shapes, the Milestone medallion is left-centre.
  - Six patches of it (atlas.XMAS_SCENE): at most 2.7 levels from their colour on the page at the
    13 shapes, with or without a gift chosen; 32..39 on the page dimmed under a pop-up, 34 on the
    Winter market, 53 or more on the list. On 585 older captures of other screens, 167 have a
    patch within 24 levels by chance, 5 have two (the chaos rift shop, the end of an arena
    battle), none more.
  - A gift that can be opened has a gold outline (its middle 0x94650F on the dark floor) that
    pulses: about 3 s from one full glow to the next, thin and dark for about 0.45 s in between
    (median colour along one on the light floor: 197,127,29 at its brightest, 177,102,41 at its
    faintest, 162,85,49 without it). Share of the outline read in gold, best gift: 0.87 or more on
    the faintest frame kept, 0.34 or less without it, at 13 sizes from 855x449 to 4110x2160 (the
    captures resampled); 0.88 or more over whole pulses at the 13 shapes (130 reads, the gift of
    the 24th), 0.13 or less on the page's real captures without it.
  - Tap on a gift: it flies to the middle, green "Open" 804..1116 x 656..732 (0x0BA108) 0.5 s
    later, the page not dimmed. Open: 1.5 s of animation, then "Here are your rewards!" (588..1332
    x 292..717) over the dimmed page, green "OK" 916..1176 x 604..668. OK: the page 0.2 s later,
    the outlines gone, the place of the gift empty, the card's bell out in the list.
  - From then on Crystal's bubble says "I have 2 offers for you!" with a green "Show me" (1200..1420
    x 308..364): two offers paid with real money ($0.99, $1.99). Not a button for the bot.
  - Milestone: an avatar of Crystal after gifts on 7 different days; its claim was not seen. A tap
    in the window's corner (1851,53) closes its panel and leaves the page open.
  - A pop-up dims the page to exactly half its light: six patches of six at half their colour
    under the reward and the Milestone's panel, four under the offers, none on the lit page. Of
    the other screens the chaos rift shop under "You need N more Dark rune" has three (that
    message's X, at (1284,318), is below what `close_x.top_right` reads), the others two at most.
    The reward has no X (its OK, read by its look, 918..1174 x 603..671); the Milestone's panel
    has one at (1455,244), the offers at (1509,122), and neither has a green button of the OK's
    size.
  - The owner's gift of 2026-12-23's game day, opened at 01:33 by hand: 100 strange dust. The next
    day's, opened by the bot: 2 chests.
- The finished feature on the game (the bot's own claim_events, the owner's bot stopped):
  - at 07:07, no gift to open and no bell lit (the test took those of the button and of the three
    cards for lit): the three pages opened, each one left by its own X, (1846,52), (1715,92) and
    (1721,79); the wait for a page took 0.1 s, the way back to the list 0.8 s.
  - at 10:05, five minutes after the reset, a bell on the Events button and on the Frostfire card.
    Taps: the card, a gift (680,941), Open (960,694), OK (1046,637), the page's X (1846,52). The
    card's bell went out.
  - Before the taps on the gift, on Open and on the OK, the window went through the 13 shapes. At
    each one: six patches of the scene of six; the 14 gifts left lit (0.71 of their outline or
    more on the pictures kept, most of them taken before the full glow; at full glow 0.88 or more,
    1.00 at 1920x1009), 0.00 on the place of the one opened the night before; Open about 311 x 72
    reference px, its centre within 1 px of atlas.XMAS_OPEN; the OK read as about 256 x 67 (64
    high on the screen), its centre 86 right of the client's and 132 below. With the pointer on
    them Open and OK are drawn lighter (11,160,7 to 22,187,17) and read the same.
    tests/fixtures/christmas-real-dec24.npz keeps what was read at 1000x1000.
  - World domination's bell lit a few minutes later (its challenge of the day had appeared, 0/100):
    its page opened, its Claim grey, nothing claimed, all the bells out.
- Winter festival ("Winter market"): centred. Tabs Candy exchange / Winter avatars / Candy market
  (that one real money). The candies come by themselves during the battle (10,553 to 10,574 in 9
  minutes, nothing clicked; 11,627 at 10:10, 125 an hour since 01:46, the bot running). Exchange,
  candies and limit: Mythic, Emerald and Cosmic chest 2,500 each (25 of each), exotic coins x500
  1,250 (50), pickaxe 375 (70), strange dust x20 500 (300), honor x5 1,500 (40), beer x500 1,250
  (150), meteorites x150 1,500 (50), golden and cobra key 3,000 (25), Twilight hourglass 1,820
  (25), Soul ember 1,500 (25); avatars 21,000 each. The basic events' reads (bell of the
  Challenges tab, the three Claims) find nothing on its Candy exchange tab at the 13 shapes, nor
  on its two other tabs at 1920x1009: the basic claim cannot exchange anything.
