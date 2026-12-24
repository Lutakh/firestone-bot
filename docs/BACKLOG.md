# Backlog (owner requests, not yet done)

- Any screen shape (owner, 2026-10-30: "the bot must work at every resolution; can we do it
  another way than with pixels?"): the screen is the only view of the game, but positions
  need not be fixed. An audit (five agents, 2026-10-30) found about a third of the bot
  already finding its targets by their look; the rest clicks atlas points through one
  guessed anchor each (the thirds rule, 77 % of 449 entries), wrong whenever the game's own
  anchor differs: 63 logical px at 16:9 on centred dialogs read edge-anchored, 236 at
  2560x1080, 56 / 168 vertically at 16:10 / 4:3 (no dialog was ever seen on a client taller
  than 16:9). The scale model (min(w/1920, h/1080)) is right to 0.2 %: the misses are anchor
  (origin) errors. Plan, in this order:
  1. Map mission popups by their look: done 2026-10-31 (vision/mission_popup.py: one read of
     the panel, start / in progress / Mission Rewards / unknown; buttons found inside it and
     clicked in screen px; closed by the popup's own X, else beside it; every click
     confirmed by the next reads; no map click and no search while a panel is open; the
     MS_* / MR_* popup entries, MR_DIALOG_OK and MAP_POPUP_CLOSE are gone). The Start probe
     missed below aspect 1.6 (16:10 fullscreen, 4:3, 5:4, MacBook): "goes to the next
     mission, which it also doesn't start" (a player, 2026-10-30); MR_DIALOG_OK landed on a
     start popup's middle reward ("the honor symbol") at every shape. The bench
     (tests/screens.py) draws the real crops at 16 client shapes, both placements on taller
     clients. Still to do in this step: the left mission list by its look (MR_NO_MISSIONS
     never matches the sea 0x114292: 3.7 s and a tap on the sea per empty-map visit;
     MR_MISSION_DONE / MR_FIRST_MISSION are (left, top) on a panel whose vertical anchor was
     never measured), the Refresh Now button (MR_FREE_RESET and the paid reset's
     MR_RESET_CONFIRM, a blind centred point), and one capture of each popup on a client
     taller than 16:9 to settle its placement (a player's mission-start-popup.png, now saved
     at every shape, will show it). After three adversarial reviews (2026-10-31): the reader
     only knows the looks it was measured on, so the centre of the client, where every
     popup draws, is compared before and after each click on the map and between two clicks
     (map_close.look / Watch): a change with no popup read is closed beside where any popup
     draws and must go, else the map section stops (StepAborted: the runner goes back to the
     main screen). The free speed-up needs the free layout's grey Cancel. A start popup whose
     Complete instantly shows no price at all was closed unstarted, said and captured in 0.3.36
     to 0.3.38 (never captured before; 0.3.35 started it): a mission of 3 minutes at most shows
     "Free" there (the World domination event's mystery missions, shortened by the account's
     bonuses: the owner's bot and report DLUVRH refused them at every visit on 2026-12-23). Since
     2026-12-24 its Start is pressed when the rest of the popup is a mission's (its X, the
     Start's width, the band of its two times, a mostly bare orange: mission_popup._free_start),
     never its orange; the next visit finishes it with the free speed-up. Anything short of that
     is still closed and captured (mission-start-unpriced.png). A mission of more squads than are
     idle has "You do not have enough squads." where the buttons stand: closed by its X and
     captured as an unknown popup (mission-dialog-unknown.png), not said as such.
     Open: the fixed list's own items hold again since it came back as detection's fallback,
     on small maps only (see "Map missions by detection" below): a 9.1.3a mission 36 px from
     the nearest point, the next point clicked 1 s after a click that showed nothing (the AHK
     timing: a late popup is started after that click; strict xfail), the waits around its
     north-edge points (+12 to +16 s per full pass). Closed 2026-10-31: the classic style's
     map popups need no capture of their own (owner: "the map is the same in the classic
     style"). Closed 2026-12-15: with Campaign=0 the Hero upgrades step ran on the map after
     every visit (its mode button search found the map's Rank List, clicked six times, and
     the heroes were never upgraded: report 89H9TQ). The visit now ends on the map's X, read
     by its look (close_x, or DIALOG_CLOSE_X at its place) with the pointer parked off it (a
     hovered button is drawn lighter), and read again until LATE_MS after the click (a tap
     the game takes late: tapped again sooner, the second tap went to the main screen's gear
     once the map closed), then tapped once more, then the map section stops ("the map's X
     stays"). With no X read nothing is tapped (the map is not open: big_close's blind tap
     would be on the classic main screen's gear, whose settings window would take the heroes'
     clicks). The last list tap that showed nothing is waited out until LATE_MS after its
     click before the first map click, the paid reset and the end: in fast timing the end
     read 2.2 s after it and a popup later than that took the X's tap, and the first map
     click came 1.7 s after it (reviews of the fix, 2026-12-16). The Hero upgrades step
     itself still does not check that it starts on the main screen.
  2. Daily reset (SHOP_MYSTERY_CLAIM_READY, (left, bottom) on the centred shop: misses at
     16:10, 4:3, 21:9, and every daily counter then freezes; add a time-based fallback);
     chaos rift entry (CHAOS_DOT / CHAOS_OPEN right-anchored on the centred guild map: 63 px
     off at 16:9, chaos hits and rift books silently never happen at 1920x1080); chests
     (new-style row and bag grid at 16:10 / 4:3); town buildings (the town is one picture
     centred on the client, measured 2026-12-17 at 12 shapes, tests/test_town_picture.py; only
     the alchemist's point takes the centre anchor yet: by the thirds rule the library's,
     battles' and exotic merchant's points are 189 px off at 1920x810 and 446 at 1920x540 (at
     21:9 the merchant's falls on the Pirate ship's mast, where the click opened nothing at
     1920x810 on 2026-12-24: the step is skipped; the merchant's page is centred there, but its
     tabs, upgrades and chests still take the thirds rule), the battles', magic quarter's,
     tavern's, oracle's and engineer's 120 px at 1280x960 and 219 at 1000x1000; move each once
     its own screen is measured at those shapes, since its step then runs there); battle pass,
     quests and settings close (BP_CLOSE, NS_OPTIONS_CLOSE miss at 16:9; game 9.1.3a's quest
     reward popup stops the quests loop at any shape); search helpers called without an anchor
     (per-corner stretch, then a thirds-rule click).
  3. Game start button, new-style columns, daily missions, guardian, oracle, personal tree
     (blind clicks that spend points), garage, exotic upgrades. The alchemist was done
     2026-12-17: its panel and the town measured at 12 shapes, both centred (MEASUREMENTS.md).
  The test bench (tests/screens.py: a scene model independent of the atlas, clicks inside the
  true button, never on a paid or forbidden one) grows with each screen moved to its look.
  A measurement session on the owner's 1920x1080 screen (windowed 1600x1000, ~1333x1000,
  1250x1000, 1900x815 via tools/window_tool.py, the game restarted in each for the map) would
  settle the vertical placement of dialogs on taller clients and the map's scale at 21:9.
  Done 2026-10-30: the Mission Rewards dialog after a free speed-up is told by its look (the
  event's purple mystery box was read as a gem price: free speed-ups were off for the run on
  the owner's bot at 22:56 and in report G8N62Y); detection reaches labels just under the HUD
  counters (report G8N62Y, the Doomfire Island mission).

- Game update of early December 2026 (players on Steam and Epic, 2026-12-09; fixed the same
  day, see MEASUREMENTS.md 2026-12-09): the mailbox was redesigned (no "Claim all"; a Claim,
  a rewards popup and a bin per mail; the bin deletes unclaimed mail too): read by its look
  (vision/mailbox.py), claimed then deleted mail by mail. The Arena of Kings closes by its X
  only, an X that follows the canvas while BIG_CLOSE clicks the window's corner: the bot
  stayed on the arena and ran its steps blind ("missclicks constantly in the upper right
  corner above the actual closing X"); big_close now reads the X where it shows
  (vision/close_x.py), the arena's "get 5 tokens" popup is closed by its own X. Hero
  upgrades stopped at the stage-25 change, which darkens the screen ("It would be great if
  it would wait 2 seconds in this case and proceed afterwards"): the dimming is waited out.
  The new style's mail icon is anchored to the bottom edge (it was missed on clients taller
  than 16:9). A review the same day hardened the bin (read from the bin, clicked at once,
  the next step once the deletion shows), the hero guard (the new style's mode button as the
  signal) and closes a bag left open on the new style's main screen. A second review that
  evening: the bin is held when the user's input or the game's return to the front comes
  between its read and its click, needs the selected mail's item in view whole (or its Claim
  grey), and sees deletions between mails alike; the mailbox is closed for sure at the
  visit's end; the hero mode button is read with the bottom bar's anchor (1920x800), a click
  read lit is held when the screen goes dark during its hover, a classic pass that ends in
  the dark runs again. Still to do: measure the stage-25 dimming (the thresholds come from a
  uniform darkening of captures: the owner's team fights a boss at stage 11288, no stage
  change at hand); the classic level guard misses a step started in the dark whose pass ends before the
  light is back; a popup over a panel dims the panel's X, which then does not read
  (big_close taps the corner as before); where the activity overlay shows in the captures
  (not capture-safe) over a small client, or with the list scrolled, the selected mail's
  item is not in view whole: a notice without rewards is then kept and the visit ends with
  mail-selected-hidden.png (moving the overlay off the list's first item would let it go);
  the style detection reads classic on clients wider than about 2.25:1 (NS_STYLE_PROBE
  follows the right edge, the button the centred bar), left as is.
  Seen on the way, not changed: MM_RATE_POPUP matches one pixel of the town's "Temple of
  eternals" banner (1221, 304) at 1920x1009, so main_menu logs "a brown title bar but no
  close X next to it" and saves rate-popup-no-x.png once a run when it starts from the town
  (nothing is clicked); an empty mailbox whose bell stays lit is still opened every cycle.

- A map click that opened the shop (a player, 2026-12-15, a shadow mission: "it ends up in the
  shop (clicks the shop instead of the mission), both are quite close to each other ... this
  repeats several times"; fixed the same day, see MEASUREMENTS.md 2026-12-15): the HUD counters'
  buttons take clicks below what they draw, and a mission icon 11 px under the honor "+" was
  clicked. The shop, a view over the whole client, was read as an unknown popup and tapped twice
  beside it (on a deal), then left to the runner's recovery, and the next visit clicked the same
  spot. Now icons are clicked 21 px under the counters at least (the others in the pass with the
  map dragged down); a click or a Start that opens a view over the map (map_close.over_map: a
  strip of the centre's look around the tap beside, and the centre itself) has it closed by its
  own X only, never tapped elsewhere (nothing tapped when no X reads); the spot is left alone
  6 h, a mission whose Start did it 30 min (MapStartState.ini [Held], kept through the memory's
  reset). Still to do: which HUD button opened the shop for the player (their log lines and
  diagnostics mission-click-other-screen.png / mission-popup-unread.png would tell); the reach
  of the counters' buttons below their drawing measured live (one click a few px lower at a
  time, on the honor and gems "+"); a view whose strip keeps the map's pattern (none among the
  144 screens measured) would still be tapped beside. Report G8N62Y's case (a fitted map 180 px
  above its place, its alignment off for the run) now leaves its Doomfire mission, whose icon
  shows 6 px inside the counters' reach in the pass with the map dragged down: when that pass
  leaves a label only for the HUD guard, drag the map MAP_NORTH_DRAG_DY further, detect, click
  and drag back (needs a live measurement of how far the north edge drags). A view that opens
  more than LATE_MS (3 s) after its click is seen at a later read (the check before a next
  click, or that click's own read or wait) and taken for the screen of the last click before
  that read, not always its own: with the labels that click's spot alone (its own when the check
  before the next click sees it), in the fixed list the points clicked less than LATE_MS before
  the last read that showed nothing (its own among them while that read came less than LATE_MS
  after its click). A view a Start opens after its popup has gone (more than about 0.65..0.75 s
  after the Start, in both timings: the Start's wait ends at the first confirmed read of the map
  as before) is not seen as the Start's: the mission is taken as started and not held, and the
  view is left open when map_start returns or, from about 3 s (1 s in fast timing), taken for
  the next click's screen (that spot held 6 h). Left open, it is closed by its X at map_redeem's
  clear only when the map has not moved since the Start's click; after a drag (the Start's pass
  dragged, a north point of the fixed list, in fast timing the next pass's drag when troops are
  left) it goes as after a north point (below): the drag back, and that pass's clicks, pressed
  on it, the clear blind to it, claim_campaign's first tap on it. One that opens before a north
  point's drag, or late after a drag (Watch.ref None: the drag drops the look before the click),
  is not seen before the drag and the click, which go onto it (the real troop probe ends the
  search on it); after a north point of the fixed list, one that opens between its wait
  (LATE_MS) and the troops' probe is left open with nothing held, map_redeem's clear does not
  see it either, and claim_campaign's first tap, the campaign icon on a deal card of the shop,
  lands on it (3.05..3.8 s after the click on the bench; keeping the look taken before the north
  drag as the reference after the drag back would settle it, once a live check shows the drag
  back puts the map exactly back). The drag back of a pass that stopped on a view that stays is
  still sent (a press on a deal card's edge). A north point whose drag showed a popup waits for
  the second round, and in the second for the next visit. Desktop notifications (second to seventh
  reviews): a screen a click or a Start opens over the map is waited on for about 7..8 s
  (NOTE_POLLS: 6.55 s of waits and their reads; about 4 s of polls once a mission popup reads)
  before it is taken for a view, so a notification shown longer over the strip and the band (a
  stack at the bottom right 0.56..0.6 of the client's height or more on a small window at 125 %
  and up, one at the top right from 0.23 of it at 150 % and up) still reads as one: the spot
  held 6 h or the mission 30 min, the map's own X tapped (or, under a top-right notification, no
  X read: the map section stops); one over the place of the popup the click opened hides it, the
  popup's X read as the view's (closed unstarted, the spot held; when it outlasts that close
  too, the map section stops, at 1366x697 after a tap on the map's own X). Only one that slides
  in after the look before the click goes unseen: one already in the look before a pass's first
  click (the visit's, or after a drag or a north point), and so in every look after it (the
  check before a click sees no change), reads as a view the same way after whichever click of
  the pass it goes (at that click's read or wait, or the check before the next; in the fixed
  list, clicks about 1 s apart, a 5 s toast goes after any of the first five; before this change
  at once), also within the wait that ends the fixed list (LATE_MS after its last click: the
  last points held 6 h, the map's X tapped); after a Start the section stops (the mission not
  counted: two taps beside on the map, or the mission held 30 min as a view's; or, gone once the
  Start's wait has read the map as before, the mission taken as started and the section stopped
  at the check after it, nothing tapped or held). One that slides in between a click and its
  Start (or over a popup that opened late and was read once it showed) and outlasts the Start's
  wait (about 5 s) leaves the map unread after the popup went: the started mission not counted,
  a tap beside on the map ("the popup stayed open after Start"; a second tap when it outlasts
  that close's wait too, and the section stopped when it outlasts the second's; the wait for a
  notification there too, when no view reads, would settle it). A notification already over the
  strip when the look on a late start popup is taken, and gone by the first check that the popup
  went, makes the strip read covered against that look for good: the mission held 30 min and not
  counted, the map's X tapped (a 5 s toast leaves a window of about 1.65 s in safe timing,
  0.85 s in fast). A mission popup closed under a notification gets no wait for it (map_close):
  one at the top right at 175 % that hides its X leaves nothing safe to tap, so the map section
  stops at once, nothing tapped (0.3.37 tapped beside it and closed it; also for a late one read
  in the wait for a notification), and a stack still over the strip and the band about 5.5 s
  after the X tap (6.5 s at reads of 25 ms: once no panel shows, the close's wait confirms each
  of its 12 reads; shown 9 s, 6.5 s in fast timing) reads as a view: the map's own X is tapped
  (1366x697 on the bench), or with no X read the map section stops (a wait for a notification in
  map_close, before it gives up or takes an X for a view's while the strip reads covered, would
  settle both). Each of these but the first (a notification shown longer than the wait, read as
  a view) has a strict xfail test in tests/test_map_other_screen.py. A mirror strip on the
  client's left, which no corner notification reaches, would settle most of them (it changes
  look_of and the fixtures). map_redeem's views (after a tap on the mission list or a speed-up)
  and map_clear's are closed with no wait at all. A wait cut short by a Stop or the mouse
  guard's new cycle (a click's or a Start's wait for a notification, a Start's wait from its
  press on) holds its point as a view's (a click's spot 6 h, in the fixed list with the points
  clicked less than LATE_MS before; a Start's mission 30 min), even when only a notification
  covered the map or the Start did start its mission; the hold is said ("cut short") and best
  effort (one that cannot be written lets the cut through). A view the player closes during the
  mouse guard's pause, the bot then told to continue, reads as a notification that went: its
  spot not held, clicked again (a pause count on InputGuard compared around the wait would
  tell). Under those heights a notification over the band is read as unknown and tapped beside
  once, as before this change: at mid-height, so on the notification itself once it is taller
  than about 0.47 of the client's height (342 px at 1280x720 at 150 %; its app may come to the
  front). The Squad popup's dim under a notification over the strip (from about 235 px light,
  400 dark, at the bottom right at 1920x1009) reads as a view, its spot held 6 h: closed by its
  own X when the notification outlasts the wait (the X read on a real capture; the bench's dim
  draws none), tapped beside (outside its frame) once it has gone. A start popup that goes 3.6 s
  or more after its Start gets a tap on its X once it has gone (on the map at about (1498, 203);
  before this change too).

- AlchCollect=0 collected a finished experiment (audit of the [Actions] switches, 2026-12-16;
  fixed the same day): with the switch off the collect pass was skipped, but the start click
  landed on the finished slot's green button, which collected it (the AHK collected before
  starting, always); the slot was restarted at the next visit. The start click is now skipped
  when the switch is off and the slot reads complete: its green button read, its idle marker
  read nowhere. An idle slot's Start button is green too (the owner's captures), so the yellow
  marker alone tells them apart, as in the collect pass. The thirds rule anchored the slots'
  entries apart (Dialog content anchors): at 16:9 with the panel centred, an idle Strange Dust
  or Exotic Coins slot's marker was read 63 px off while its wide green button still read, and
  the slot was left unstarted (first review of the fix); read at four places, the marker still
  missed every slot of a panel anchored to the top on clients a little taller than 16:9
  (1440x829; second review); read at its own anchor, the green button fell past a centred
  panel's Strange Dust or Exotic Coins button on clients a little wider than 2:1 (aspects about
  2.03 to 2.12: 2880x1369, a 2880x1440 screen with the window maximised, or 1920x920 and
  2200x1080 windows) while the start point, nearer the button's middle, stayed on it, and the
  start click still collected the experiment (third review; 0.3.38 did the same). Both were then
  read at six places, until the panel was measured centred (2026-12-17, Dialog content anchors):
  each is now read once, at that anchor, where no neighbour's marker falls at any shape. A
  marker missed there would still leave an idle slot unstarted while the switch is off (the
  status line says complete; one capture per slot and session).

- A fullscreen game picture between black bars (report 89H9TQ, fixed 2026-12-16): that player's
  game, in fullscreen on a 1920x1080 screen, drew a 1920x1010 picture between two black bars
  35 px tall (the eight captures from 16:48 to 17:03), and the bot took the whole client for the
  picture (MEASUREMENTS "No letterbox", measured on the owner's fullscreen): the interface style
  read as classic ("main screen not reached"), a dialog's X not found nine times (two of them
  captured, the last one twice), a bag's X twice, until the player went back to a window
  (maximised from 17:04: 1920x1009, where the bot ran as usual). The Windows backend now
  measures the bars of a frameless window on a capture of the screen, the game in front, and
  takes them out of the client rect (platform/letterbox.py; said in the status line and the
  Environment). A bar line is judged on its middle part, so an overlay in a corner (an FPS
  counter, a voice chat's widget) leaves the bars read; the Environment drops them once they are
  gone; when bars were said for the old window, a relaunched frameless window that shows none
  yet says once that none are read on it yet (one with a frame, that there are none any more),
  and its bars are said once they are measured (reviews of the fix, 2026-12-16). Left: the bars
  are not found while the bot's activity overlay sits over the top one (Windows before 10 2004,
  no capture exclusion), nor while a window covers the middle part of a bar when they are first
  read. A reading is kept until a read of the window made with the game already in front 10 s or
  more later (the next focus() with the game in front, an environment check; bringing the game
  back to the front reads again only a window without bars taken out): a feature that runs
  longer without one, such as a research visit of 30 to 50 s in that report, keeps it that long.
  A dark screen of the game with black bands at both ends and its first lines inside them half
  lit at least would be read as bars while it shows, and until such a read shows each bar's
  place half lit; a picture whose edge rows are black reads as bigger bars until such a read
  (none seen). macOS keeps its own measure (platform/mac/window.py).

- Activity overlay not visible on Windows (owner, 2026-09-07): the log says "overlay ready
  (capture-safe: True)" and the panel hides for clicks under it, so it exists but the owner
  never sees it over the game; to check on the Windows machine (topmost / click-through
  flags, placement over the maximised game window, WDA_EXCLUDEFROMCAPTURE also hiding it
  from a Parsec stream?). Owner uses the machine through Parsec: a window excluded from
  capture is invisible in a remote-desktop stream, which may be the whole explanation.
- Robustness against network / server slowness (mostly done 2026-09-06): `Game.tap(expect=)`,
  `open_screen()` (main-menu recovery), `wait_for` / `wait_gone` and the `DIALOG_CLOSE_X`
  probe cover the shop, character window, map, town, town buildings with the standard close
  button and the guild map; mail, bag, events, battle pass and tavern have their own entry
  probes (orange ring of their close button). Still to do: measure on a slow connection; the
  Windows client of the owner is not checked yet with the fast mode.
- Chest icons without a reference (new style, `vision/chest_refs.py`): Titan, Platinum,
  Galaxy, Cosmic, Nebula, Solar, the Oracle gift and the Mystery box were not in the
  owner's bag on 2026-09-07; they fall back to the AHK colour search, which proved
  unreliable in this style (see MEASUREMENTS). To record from the bag when the owner owns
  one (tools: capture the Chests tab, `chest_grid.thumbnail` of the 96 px window).
- Liberation / Dungeon missions with something to do (2026-09-09): everything was already
  finished on the owner's account, so only the "nothing to start" path was verified live.
  The click on a card's green button saves `liberation-mission.png` / `dungeon-mission.png`
  in the diagnostics folder: use it to check the wait for the reward (`liberation_in_progress`
  still uses the AHK probes LIB_DONE / LIB_DONE_CLAIM).
- 125 % DPI and 4K (Parsec virtual display) validation runs (plan 4.6).
- macOS follow-ups (port done 2026-09-05, docs/MACOS_PORT.md): mixed-scale multi-monitor
  setups (one Retina factor is applied to every coordinate), `window_tool --client` through
  the Accessibility API is untested. (GUI cycles, CI-built signed `.app`, self-update: done.)
- Linux (plan 4.9) and browser build (plan 4.10 / section 8).
- Global optimisation (mostly done 2026-09-06, "Click timing" fast mode: 150 ms hover,
  screen-change waits, 300 ms toasts, 50 ms wheel notches, guardian screen waited for instead
  of a flat 6.5 s; cycle 5m45s -> about 2m30s on the owner's account; per-section timing
  logged; scarab / arena / crystal loops poll every 250 ms). Still to do: measure on a slow
  connection and on an account with everything unlocked (scarab, arena, crystal loops were
  only exercised through unit tests: the owner's account has them locked).
- Map missions by detection, the fixed list as its fallback (owner, 2026-10-31: "remove the
  coordinates mode and make detection the default, since it is the only one left"; then,
  after the review of that change measured detection on small clients: "fix detection +
  coordinates as a fallback; yes, fix the alignment"): done 2026-10-31. The missions are found
  by the duration label under their icon (features/map_detect.py): the missions come at
  random from a pool, so no fixed list can be completed by observation (owner, 2026-09-06).
  The labels' size is now the scale the map is drawn at (map_align.drawn_scale: the client's
  canvas scale times the map scale the landmark measures), no longer the detection area's
  width, which stretches with the client's shape (1.386 at 2560x1080 for a map at 1.070);
  under 0.9 the digits' white is 220 instead of 240, and the outline reach never under 2 px.
  The owner's client (1.0) is unchanged. On a client under 706 px tall (map_start compares
  DETECT_MIN_SCALE 0.7 with the client's height against 1009 px, which drawn_scale never
  exceeds; a window made taller than 16:9 draws the map at its height) the fixed list of 78
  points (MAP_MISSION_GROUPS, the default category order of Priority1..5, with its 80 px north
  drag and the map scale for its points) is clicked instead, said once a run with both
  values. MapMode and Priority1..5 are no settings: left in an
  older settings.ini they stay in the file, unused. Fixed with it (review F2): a search
  beyond the edge cut short by the mouse guard's pause, GameNotInFront or an error tries to
  drag the map back on its way out, the game brought to the front first; with the game still
  not in front, or after a Stop (also one pressed during the pause: Game.sleep now ends the
  wait at once), nothing is sent and the next alignment looks for the map higher up (the
  runner drops RECOVERY_OFF and map_align_off at each run start);
  a landmark not found makes the alignment drag the map up 220 px once to look again (a map
  left down hid it under the bottom HUD for every later visit), only when the map's own X
  shows (go_map may have given up: "the map is not open, alignment skipped").
  Real captures (owner's PC, 2026-10-31 16:55, the window resized while the game ran;
  MEASUREMENTS): 10 of the reference's 10 missions at 1600x900, 1440x900 and 1920x823, 9 at
  1366x768 and 1280x720, 8 at 1280x1024, none taken from the empty map at any size (0.3.36:
  10, 3, 0, 1, 0, 1). The map of a window made taller than 16:9 follows the window's height
  (h/1009) and its landmark is not found there.
  Open:
  - No real map under 0.714 (DETECT_MIN_SCALE 0.7: synthetic, 23 or 24 of 27 at 0.68..0.70,
    17 at 0.62, 14 at 0.60). A maximised window on a screen 768 px tall (about 697 px, 0.691)
    takes the fixed list by that margin: a real capture there (the owner's window at
    1366x697 and 1280x656) would tell whether 0.65 is enough; a game started at a shape taller than 16:9 (fitted to its width?) and a game
    started at 21:9 are unmeasured; the fixed list's points assume the canvas scale, wrong on
    a window made taller than 16:9 (only tiny ones, under about 706 px tall, take it).
  - The zoom knob is misread on clients narrower than 1920 (MAP_ZOOM_KNOB_ROW: 1392..1394
    for the knob at home, 1374 expected, on the 2026-10-31 captures): every alignment there
    logs "zoomed in" and wheels 30 notches out (harmless at minimum zoom, 1.8..3 s).
  - With idle squads that no remaining mission can take (the owner, 2026-10-31 18:20 on:
    "idle troops left but no mission to start was found" at every visit), each visit spends
    about 20 s searching beyond the edges and re-aligning.
  - A blind client still looks like an empty map in the log ("0 mission icon(s) detected"):
    a line or a heartbeat when no label is found in any pass while the map is not empty
    (review F1's interim item).
- Windows checks of the 2026-09-06 work: the activity overlay (click-through, excluded from
  captures by `SetWindowDisplayAffinity`), the taskbar icon after an update (`ie4uinit`), the
  rollback button on a packaged install.
- Classic interface style: the hero-upgrade mode reader returned "unknown" three times in a
  row on the owner's Mac (2026-09-06, cycle 4, references resampled from the classic
  reference screens); `hero-mode-miss.png` is now saved next to the settings when it
  happens, to extend the references from a real screen. The main-menu safety cap was also
  reached twice at the start of a cycle without a visible cause (something left open after
  the shop step?).
- Classic style claims (owner, 2026-09-07): the battle pass was fixed on the 4K client
  (red-dot bells tolerant to the display's red, wider entry probe; two rewards claimed live).
  The events could not be exercised: no event bell during the check. Still to verify with a
  bell: the centred-dialog anchors of the events list and page (EVENTS_* in atlas.py) on the
  3840x2022 client, where the battle pass dialog did not follow the HUD anchor model.
- 4K client (3840x2022 window, 2026-09-07): three cycles clean at 1m50-2m34 with the fixes
  above; the new-style button probe (NS_STYLE_PROBE) is not checked at 4K yet (no button in the
  classic layout: its absence now simply means classic); the account is level 46, so the
  level-50+ features (arena, engineer, awakening, crystal) are still unchecked at 4K.
- macOS memory (2026-09-07): the per-capture leak is fixed and the two full-frame copies
  (bitmap copy, float32 cast for thumbnails) were removed without a Mac at hand; to measure
  on the 4K Mac (expected well under the 0.7-1.3 GB seen before).
- Step recovery (done 2026-09-08, `Runner._step`, `Game.require_screen`): the shop,
  engineer, arena, quests, battle pass and research raise ScreenNotReached; the other town
  buildings still click blind after `tap()` (guardian, tavern, scarab, rituals, exotic
  merchant, alchemist): give each an entry probe. The engineer's new-war-machine animation itself was
  not captured (only its consequence, the arena looping on the garage).
- Level 50+ choosers (done 2026-09-08, verified live on the owner's Mac at level 51): the
  engineer and battles buildings open a centred chooser (engineer 3 cards, battles 2 cards);
  the arena card shows "Unlocks once you acquire at least 2 war machines" and is skipped for
  the game day. Still unverified: the same choosers at 4K and on Windows, the war-machine
  branch of the engineer, the events claim in the classic layout, and the classic bag close
  probe on the built-in 16:10 screen (misses, measurement inconclusive).
- Library research (rewritten 2026-09-08 for the tree of game 9.1.1, verified live on the
  Mac: slot 2 started from page 2): the finished state (a green button in the slot panel)
  has not been seen yet; if the game shows something else when a research completes, the
  slot reads "empty" and the node clicks fail harmlessly (popup closed, diagnostic saved).
  A locked second slot is untested. The Windows node colour (0x0D49DE) is covered by the
  tolerance but unverified there.
- Bottom-bar anchors (done 2026-09-08): Battle pass / Events are centre-anchored. Other HUD
  groups may hide the same error on non-reference aspects; only the 1920x1009 reference and
  16:9 clients have been checked. The events bell with a bell actually present is unverified
  on the Mac (probe moved off the gift's own red).
- Dialog content anchors (2026-09-09): centred dialogs' buttons that sit in the left or right
  third of the reference take an edge anchor from the thirds rule and land 64 px off on a 16:9
  client (the mailbox delete button clicked beside on the Mac; fixed with `ANCHOR_CENTER` on the
  mail entries). Every atlas point inside a centred dialog with x < 640 or x > 1280 and no
  explicit anchor has the same latent error: audit them (the events list, event page, battle
  pass, character page, chest dialog, guardian, tavern, arena, engineer, research popup were
  given centre anchors as they were hit). The alchemist's slots (done 2026-12-17): the panel,
  measured centred across and down at 12 client shapes from 1000x1000 to 1920x540, gives its
  anchor to every slot entry and to the button's body; the thirds rule had anchored Strange
  Dust's and Exotic Coins' entries to the right (35 to 446 px off the measured panel) and the
  buttons and start points to the bottom row (up to 219 px off; on 3440x1440 and 3840x1600
  screens Strange Dust's start and collect points fell on Exotic Coins' button). The bot's click
  on the alchemist in the town (left and bottom by the thirds rule) missed the building at
  1920x810, 1280x960 and 1920x540, where the alchemist never ran; it takes the town picture's
  centre anchor now. Still unmeasured: the classic interface style's alchemist and clients
  taller than 1:1.
- Events bell (2026-09-09): the gift's own red moves between x 595 and 608 and a one-pixel
  probe kept passing for the bell; the rect now sits above the gift and the classic layout
  counts red pixels (`bells.bell_in`, threshold scaled with the client). Still unverified
  with a bell actually present.
- Overlay on macOS (2026-09-09): hiding the click-through panel before a click under it
  brought the bot's own window over the game and the click landed on it (events button,
  mail icon); the panel is no longer hidden on macOS (`GameOverlay.click_through`). Windows
  keeps the hide, where the owner saw the click-through flags fail (2026-09-06).
- Restart noise: a run killed mid-cycle leaves its dialog open; the next start hits the
  main-menu cap once before recovering (choosers and the bag panel are now closed there,
  the town window is not, it gets closed by the first step recovery).
- Level gating follow-ups: the "not in a guild" case (no banner: today the guild features
  simply run and miss), the digit reader on other resolutions than the owner's Mac (templates
  are size-normalised but only checked at 3024x1709), the level regions in the classic
  interface style (measured in the new-adventure style only).
- Linux: overlay without capture exclusion (top strip only), X11 input shape untested.
- 1440p sweep (2026-09-09, client 2560x1302, aspect 1.97 against the reference 1.90): the
  layout was read as "new" on a classic account (the centred bottom bar's blue Fellowship
  shield entered the edge-anchored style probe; the mode button's label is read now), the
  events card bells missed at variation 3, the quests Claim rect sat past the button and the
  research slot zones landed on the neighbouring widgets (the running slot's "Speed up" gem
  button was clicked). All fixed and verified live. Still to check at this aspect: the map,
  the guild, the arena, the awakening and the hero upgrade screens.
- Blind clicks (2026-09-09): the shop check-in clicked two fixed points without any probe;
  at 2560x1302 the tab click missed and those two clicks opened the Steam checkout of a
  $4.99 bundle (nothing bought). The shop now finds its tabs and its Check In button as
  colour blobs. Every other `g.click()` that follows a bare `move_to` deserves the same
  audit, starting with the ones inside dialogs that also hold paid offers.
- Shop tab row (2026-09-09): the row is centred and its length depends on the account, so
  the tabs can only be addressed by rank (leftmost = bundles, rightmost = check-in) and the
  selected tab is not tan, i.e. not in the blob list. Reading the selected tab (a purple
  fill that no blob search matched yet) would make the order of the two steps free again.
- Town entry (2026-09-09, fixed): `open_town` returned nothing, so a cycle whose T never
  opened the town (a new war machine animation was playing, then the settings window was
  open) ran the whole town section by position on the main screen and clicked "Patch notes"
  while announcing the tavern and the scarab. `open_town` now returns whether the town is
  really there, never clicks the battlefield's neutral spot while a dialog is up, and the
  runner re-checks `town_is_open` before every town step (one recovery, then the step is
  skipped). The town features that opened a building with a plain `tap(..., expect=...)`
  now use `require_screen`. The same audit is worth doing on the map section, whose steps
  also click by position (`map_redeem`, `map_start`).

- Shop: read the tab icons rather than rebuilding the row from the pitch, so a future layout
  with uneven tabs cannot shift the indices again (2026-09-09).

- main_menu (done 2026-09-10): the "rate the game" pop-up is only closed through an X seen
  next to its brown title bar, and SafetyCap counts closes that change nothing. Still to do:
  capture a real rate pop-up (diagnostic `rate-popup-no-x.png`) to replace the brown-bar
  trigger, which also matches ordinary screens.

- Decorated Heroes auto switch-off (done 2026-09-28, `features/event_watch.py`): to verify at
  the event's end (~2026-10-02 10:00): does the card leave the active part of the list at
  once (a claim period that keeps it active would keep the switch on), and does the first
  cycle after the reset log two looks and "switch turned off" (`decorated-heroes-gone.png`)?
  `EVENTS_PAGE_CLOSE_X` (basic event page) decides that a page is another event's (read on World
  domination's and the Winter festival's on 2026-12-24): should it miss one, a basic event active
  after the end keeps the switch on (no verdict). The wheel back to the list's top (`TOP_NOTCHES`) is not measured
  (the list held 3 cards and did not scroll); only 4 list slots are modelled (a 5th active
  event gives no verdict).
- Christmas event (done 2026-12-24, `features/christmas_event.py`): the free gift of the day of
  the Frostfire Festival, opened by the bot on the owner's game that day. Not done:
  - its "Milestone" avatar (gifts opened on 7 different days): the claim could not be seen. Its
    bell would keep the card lit, and the card would then be looked at every 30 min (3 h with the
    basic events off) and captured once a day (`christmas-no-gift.png`). The first player who
    reaches it will show the panel;
  - the Winter festival, the season's other event (until 2027-01-01): its candies are collected by
    the game itself and lost at its end; the bot does not exchange them. What for is the player's
    choice (chests 2,500, pickaxe 375, honor x5 1,500, avatars 21,000...), and what follows a tap
    on an exchange button was not measured (it spends candies): to ask the owner;
  - next December: the picture of the page, or the number of gifts, may change. A page that is not
    recognised is left by its X like any other event's (`events-other-card-N.png`, once a day);
  - January 2027, at the next Decorated Heroes event: check that its page's X is read by its look
    (`event_pages.wait_page`; no capture of that page was kept). If it is not, each visit of the
    page waits 5.5 s for nothing.
- Guardian enlightenment automation (done 2026-09-28): `GUARDIAN_ENLIGHTEN_COST` and the
  multiplier reads were measured on the owner's 1920x1009 client only (an unreadable cost only
  loses the x5/x10/x20 tiers). Unknown: an enlightenment cap per guardian (the button would go
  grey), and whether the event's challenge counts clicks or enlightenments (its 3 stay x1).
- Tavern plays on the counter and guild expedition logs (done 2026-09-28): whether Play stays
  green at 0 tokens is not measured (the bot now leaves at 0); `TAVERN_TOKEN_DIGITS` is unproven
  on other aspects (unreadable = the digits' pixels). Claimed vs started expeditions are not
  told apart (no probe on the expeditions dialog).
- Scarab game plays are still counted on any pixel change of the free-coin counter
  (`scarab._wait_counter_change`), the weakness the crystal and the tavern had: read the number
  like `token_counter` does.

- Game launch held by the store (done 2026-09-29, a35aea8): the Epic launcher is closed and
  reopened when a launch does not start the game, and a failed launch is retried every 10 min
  instead of stopping the bot. Not seen live yet: the next Firestone update installed at a
  scheduled restart shows whether a fresh launcher clears the "Application is busy" window
  (closing Epic during a long download interrupts it; Epic is expected to resume it).

- Research priorities and meteorite research (done 2026-09-29): locked firestone boxes were
  first seen on 2026-10-09 (tree XIV, grey boxes reading "Locked", not counted by the scan; their
  popup: "Research is locked / Requires:" each research of the column before at the unlock
  level, no Research button). The right-most-then-top choice never started the third box of
  column 1 and column 2 stayed locked for 31 h: within a column the research busy longest ago
  (seen running or started; session memory) now goes first. Locked meteorite nodes
  were first seen on 2026-10-09 (tree XI, after tree X was maxed: grey icons, a dark ring,
  dark lines, "0"): the bot finds only the cyan-ringed nodes ("4 nodes"), so a locked
  priority is "not found in this tree" and its unlock path is never walked; the next
  priorities are bought instead. To do: detect the grey nodes and name them by the
  layout, then let a locked priority buy the node before it. The 24 h watch (2026-09-29) counted 25 starts and no error. Icon
  references come from the owner's Windows captures (colour-cast correction for the Mac is
  modelled, not measured). What the meteorite popup does right after Research was handled both
  ways; one live purchase worked. Meteorite names are the wiki's (Weak Boss, All Attributes...);
  the in-game meteorite names are only confirmed for Tank specialization and Attribute armor.
  Trees past firestone XIII and meteorite X were never seen (they reuse the same names).

- Gems spent by the bot (three users, 2026-10-22: "missions finished with gems" since a
  game update). The map's early completion was decided by a brown pixel at variation 0
  (paid) and an orange one (free); the paid button is orange too (the owner's "Refresh
  Now 120" and the research popup's "Complete instantly" carry a purple gem). Fixed: no
  click believed free when a gem shows in the button (vision/gems.py, read twice) for the
  mission speed-up, the map refresh, the mission Start, the guild's free pickaxes, the
  tavern's Play and the daily shop's free box; a gem dialog after a speed-up click is
  never confirmed (free speed-ups off for the run, important heartbeat); a paid map reset
  (MapReset, opt-in) happens once a visit. The mission dialog of today's interface was
  never captured (mission-paid-speed-up.png will show it). Left from the gem audit
  (low): the chaos rift reads its free icon before the paid one (its icons share a rect,
  not measured together), the arena's buy-more popup has one probe, the personal tree
  clicks blind, the map step does not prove the map is open.

- Research never started on game 9.1.3a (report VNHYHL, the first sent with the Send report
  button, 2026-10-22): the popup's Research button and X moved ~67 px lower (MEASUREMENTS
  2026-10-22); "shows no Research button" for every box, then a silent 15 min pause. Fixed:
  both are located; a search where boxes answered "no button" is retried in 3 min with the
  heartbeat at the fourth; a popup left open after a press is closed before the panels are
  read. To check with a 9.1.3a capture: after a press, the slots-occupied window, the
  meteorite popup (measured 2026-10-28, see below). Follow-up from the same report: the
  guild step ran blind when its icon click was lost (0.4% of cycles, owner 0.5%) or a layer
  stayed over the town; the crystal tap then hit the hero mode button. Done 2026-10-28: the
  guild is opened with require_screen (retried once from the main screen, else skipped).

- Mystery boxes / Oracle's gifts not opened on the latest game version (Qualitas's video,
  Steam, classic style, 2026-10-22): the gift dialog's x1 sits ~50 px lower (logical
  850..1068 x 912..982) and the AHK click (914,898) landed above it. Fixed: the green
  buttons are located in GIFT_BUTTON_ROW (both rows), centre-anchored, the rightmost
  clicked; the AHK points stay as the fallback. Not seen yet on the latest version: the
  gift result screen (open more) and, in the new style, the dialog's X (its tap point
  NS_CHEST_DIALOG_CLOSE 1413,86 falls inside the wider new dialog; its X is near
  1585,84). The chest row NS_CHEST_BUTTON_ROW has the same per-corner anchors.

- New mission dialogs (Steam has the game update, Epic not yet; the owner's crops,
  2026-10-22). In progress: a red Cancel left of an orange Speed up with a gem and a price
  (paid with 1:17:16 left), so the AHK rule "orange = free" picked the paid button; the
  v0.3.31 gem guard catches its gem at every aspect checked (margin 1.6x at 5:4, 3.4x at
  1920x1009). Start: Start mission, then Complete instantly (gem) to its right, as before.
  Fixed now (the owner's setup unchanged): a popup neither brown nor orange is captured
  (mission-dialog-unknown.png) and closed instead of left open under the next map clicks;
  a start popup still showing after Start is closed, and when it stays, the map search
  stops (mission-start-stuck.png); the in-progress popup is read once it has scaled in.
  2026-10-28: 16:9 works as is (report ANHNX9 at 1920x1080: 29 in-progress reads, 11 free
  speed-ups, 21 starts, no gem spent); the in-progress and start popups are now captured
  once a run (mission-in-progress.png, mission-start-popup.png) for the anchors at 16:10,
  4:3 and 21:9, where they are 60-250 px off. 2026-10-31: the popups are read by their look
  (see "Any screen shape" above); the free state was captured (grey Cancel, "Free", no gem).

- Meteorite research dead on game 9.1.3a (the owner's Epic game since 2026-10-23 15:26:
  111 hourly "the popup shows an unknown research", 20,581 meteorites unspent; report
  ANHNX9, Steam, 2026-10-25: "not recognising Raining Gold"): the popup draws the icon
  bigger and higher (MEASUREMENTS 2026-10-28). Fixed: both places read, a loose match
  guarded by the runner-up for icons whose light shows on the panel; the line names the
  closest research and its distance; "no icon at all" is a runner-up of the loose match
  (a few specks on an empty panel read Mana Heroes in trees without Damage Specialization).
  Not seen on 9.1.3a yet: the tree right after a purchase (the pressed node turns into a
  full gold disc on the captures; if it stays gold, the visit ends after that purchase and
  captures meteorite-after-purchase.png once a run, and a counter drop smaller than the
  cost cannot be confirmed by the node's level: 6 h pause), the 26 other popup icons. The
  owner's Raining Gold is grey-locked in tree XI (the locked-nodes follow-up above).

- Arena of Kings never run on a 1920x1080 client (report ANHNX9, 2 of 2 tries "did not
  show"): its X probe was edge-anchored on a centred dialog. Fixed: every arena entry is
  centre-anchored (same points at 1920x1009). Taller clients (16:10) are unverified: the
  battle result screen was never seen there; a claim button that never shows now ends the
  arena after SafetyCap x 20 s (180 s at most, also with SafetyCap 0) with
  arena-battle-miss.png, instead of waiting forever or tapping on blind.

- World map at 16:9 (reports ANHNX9 and PPJMWR, 2026-10-25..28; PPJMWR: "the bot doesn't
  work properly in the map", Epic fullscreen 1920x1080, coordinates mode, no capture: the
  bot ran from WinRAR's temp folder). A game started at 16:9 draws the map fitted to the
  width, 1009/1080 of the size the mission points were measured at (MEASUREMENTS
  2026-10-28). Fixed: the landmark measures the map's scale at every alignment and the
  fixed points are scaled around the centre (gone with the coordinates mode on 2026-10-31,
  back with the fixed list as detection's fallback the same day, the scale now also sizing
  the labels); an
  offset too short to drag (under 10 px) no longer turns the alignment off for the run;
  detection maps a label through the centre anchor (it was up to 45 px off at 1080); a label
  whose digits are cut in two ("15:55") is found. Left: MR_NO_MISSIONS never matches (the
  empty map is tapped twice and saves mission-dialog-unknown.png; proposed: a probe on the
  panel's navy band, MR_PANEL (60,220)-(240,240) 0x163059); the gem guard after a free
  speed-up fires on a purple mission's Rewards (owner, 8 times since 2026-10-22, no gem
  spent; proposed: no gem in the Okay band = rewards); the zoom knob row is right-anchored
  on a bottom-centre slider (reads the home value at 1080 by chance). PPJMWR's case is
  unproven until a report from a real folder.

- Game window not in front (owner, 2026-10-28: "do something for this case instead of
  clicking in the void"): on 2026-10-25 17:18..00:34 the game could not be brought to the
  foreground (5,605 warnings) while the bot sent some 3,000 clicks and 2,000 T presses to
  whatever window was in front. Done, verified live 2026-10-29 (PickerHost.exe,
  Shell_SystemDialog, held the front 02:18-03:12: one Paused line, no input, then the bot
  went on by itself; released in 0.3.35): on Windows every click, key and
  wheel notch is checked first (foreground.py); when three activations fail nothing is
  sent, one line names what is in front by its exe and window class (never its title), one
  coarse capture (game-not-in-front.png, about 240 px wide, no readable text) and, after
  30 s, one important heartbeat; the bot tries again every 5 s and goes on by itself. A due
  restart (scheduled or asked for) is done meanwhile only when the game itself is in the way
  (hung, or a dialog of the game), else once the game is in front, also when the cycle that
  finds it due starts behind the other window; a relaunch whose start screen waits behind
  another program's window is waited for, not killed as a failed launch (review
  2026-10-28). What held the front on 2026-10-25 is unknown: a dark layer at 27 % over a
  live game that outlived three relaunches (the Xbox Game Bar, a GPU overlay?); the next
  "Paused:" line will name it. Left: a window Windows will not let the bot replace (an
  elevated one) now pauses the bot where a click on the game used to take the front back (a
  click on the game's title bar, hit-tested, would); a "new cycle" of the mouse guard during
  the start-button wait of a restart abandons the restart and leaves the game on its start
  screen, which main_menu does not handle (older than the guard); macOS and Linux
  unchanged.

- Antivirus (several players, 2026-10-28: Microsoft Defender quarantines FirestoneBot.exe as
  Trojan:Win32/Bearfoos.B!ml, a machine-learning verdict; microsoft/apm#487 has the same):
  the exe carries a version resource (Lutakh, Firestone Bot, the version, the license's
  copyright line), PyInstaller is pinned (6.22.3) and the Windows CI job compiles its
  bootloader from source (the stock one stays when that fails, a warning says which one was
  used), a smoke test runs the built exe, a `virustotal` job that nothing waits for gives the
  exe to VirusTotal (tools/virustotal.py, secret VT_API_KEY, set by the owner 2026-10-28) and
  puts the verdict in the run summary and, on a tag, the report link in the release notes,
  SHA256SUMS lists the exe too, and the README tells players how to check, restore and report
  it. This branch is MIT since 2026-10-28 (LICENSE; Deaeth85 and GeSpot1, authors of the AHK
  bot, agreed; main, the AHK bot, has no license). Not done: optimize=2 (the exe 17.6 % smaller, its
  effect unknown, needs a live run), append_pkg=False (every installed updater would leave
  the new FirestoneBot.pkg behind). The owner's levers: report each release's exe to
  Microsoft (WDSI, as a software developer; 0.3.34 prepared in dist/wdsi-0.3.34, 0.3.35's
  text in dist/wdsi-0.3.35, owner's machine) when Defender or VirusTotal flags it (VirusTotal,
  2026-10-29: the branch builds of b74bca7 and 666d343 were flagged by SecureAge only,
  1/70 and 1/71; the v0.3.35 tag build, e7aa2e38..., by Microsoft too, as
  Trojan:Win32/Wacatac.B!ml, 2/71: the ML verdict differs from one build to the next, so
  every release needs its own look; the owner's Defender has cloud protection
  off and cannot reproduce the players' verdict); code signing by SignPath Foundation
  (docs/CODE_SIGNING.md: the application;
  then the README section and the CI step). First release with the compiled bootloader
  (0.3.35): its CI artifact ran on the owner's PC before the tag (2026-10-29: SmartScreen's
  unknown-publisher prompt, then the window and the privacy banner). SignPath
  prerequisites done 2026-10-29
  (the privacy policy in the top banner until closed once, in Workshop > Help and linked from
  the heartbeat card and the report dialog; the AutoUpdateCheck switch; python-rework
  default branch; the owner's 2FA, already on): the application is the owner's
  (docs/CODE_SIGNING.md). Not done: an imported gui_state.json is overwritten by the
  running window's state at the first exit (MainWindow read it before the start-up import
  copied it; older than this), so its layout and the privacy notice's closed mark are
  lost. Third-party
  notices: the archives carry LICENSE, numpy's license files (its dist-info, collected by
  PyInstaller) and Tk's license.terms, but not the other notices: the Python runtime (PSF-2.0,
  which asks that its license agreement be kept; the Windows Python's LICENSE.txt also covers
  the OpenSSL, libffi and MSVC runtime DLLs it brings), psutil, customtkinter, mss,
  darkdetect, six, packaging and, in the macOS archive, pyobjc (BSD/MIT, which ask for their
  notice in binary copies); certifi is MPL-2.0, which also asks that users are told where its
  source is; pynput (LGPL-3.0) and, in the Linux tarball, python-xlib (LGPL-2.1+) also ask
  that users can swap them, hard inside the PYZ. Build the notice set from what PyInstaller
  collects on each platform, not by hand; not done.

- Releases and GitHub's missing Mac machines (done 2026-12-24): GitHub cancels a macOS job that
  no machine took within 15 minutes (actions/runner-images issue 15291, since November 2026) and
  the release needed it: v0.3.40 went out 53 minutes after its tag, at the third push. The macOS
  archive now has its own jobs in build.yml, up to four tries in a row on a tag, and
  `release-macos` adds it to the published release with its checksum line (v0.3.40: at the
  second try, 14 minutes after the two other archives). The launcher's Retry
  asks GitHub for the release again when the archive was not there the first time (after
  0.3.40). Not done: a try later in the day once the four failed (the owner's "Re-run failed
  jobs" for now; a `workflow_run` workflow could do it), and a Mac's banner that would wait for
  the archive before it offers the version.

- Other findings of the 2026-10-28 log review (owner, ANHNX9), not done: an empty mailbox
  opened every cycle for hours while its bell stays lit (512 visits in 17 h); ANHNX9's
  Scarab game waits 23 s for a Play button that never turns green, every cycle (no token?);
  after the 10th scarab play the screen is left open (the next step recovers); a fresh
  install opens the shop every cycle until the first daily reset is seen; the routine
  liberation / dungeon captures fill the 50 MB diagnostics budget in two days; a bot run
  from a temp folder (WinRAR) loses its settings, logs and updates (proposed: a warning at
  start-up).

- Send report (owner request, 2026-10-22): a button of the bottom bar uploads a zip of the
  logs, the newest captures, the settings without DiscordID/ClientID and the last logged
  environment to fs-bot-logs.lutak.ovh/api/report (docs/REPORT_API.md); the player gets an
  ID for Discord, or saves the zip when the upload fails. The environment is logged as an
  `Environment:` line by the environment check and at every cycle when it changed.

- Heartbeat slowing the bot (owner, 2026-10-22; why it is off by default): every message
  was sent by the bot's own thread, which waited for fs-bot-logs.lutak.ovh (up to 10 s a
  message, unbounded while a DNS lookup hung), about 35 places a cycle. Fixed: messages
  go to a queue of 32 sent by a background thread (5 s timeout); a full queue drops them,
  and after a failed send none is tried for 5 min. The exit message gets 2 s at most.

- Research popups whose close button does not read (three users' logs, 2026-10-22: "the
  popup of <box> did not open", then every other box "lost from view"): a popup is now
  told by its close button, its green Research button or the dim over the library's
  close button, and closed by a tap beside it. Why their close button does not read is
  unknown (a research-popup.png of theirs would show).

- Chaos rift restarts with game restarts off (a user, 2026-10-22): asked-for restarts obey
  RestartGame; the stuck Hit button waits for a new game process; a relaunched game is
  maximized again when it was (Windows). Wish: switch the chaos hit amount to the most
  (like the hero upgrade's next milestone), and the same for the exotic merchant.

- Research idle for whole nights (several users, 2026-10-21; Qualitas's video: Tree III left
  at its end, both slots free, the paused visits saying only "slot 1 free / slot 2 free").
  Found live: a Research press with no free slot (a finished research not claimed counts as
  busy) opens "Your current research slots are occupied" over a dimmed screen; the bot did
  not know it, closed nothing, and every tap and wheel after it went to that window. Fixed:
  the window is closed and the search stops, any other window ends the search with a
  capture, every box tried is listed in the "no research could start" line, failed searches
  are retried in 3 min (three times) with an important heartbeat at the fourth, paused visits
  say why. Why the users' bots took a busy slot for a free one is still unknown: their
  `Research:` log lines and `research-*.png` captures will tell.

- Meteorite purchases (fixed 2026-10-09): 2026-10-04 00:10, "810" read when the tab opened,
  an 800 level bought, 29 left (the node's level up by one): the exact-drop check called it
  unconfirmed and meteorite research stayed off for five days. A drop other than the cost is
  confirmed by the node's level when it is smaller than the cost (never when larger); an
  unconfirmed click pauses 6 h (Discord heartbeat), the third in a row turns it off.

- Battle pass Claim buttons under a labelled tile ("100%", "5%") sit 22 px lower (Qualitas,
  2026-10-09, Windows 1080p): fixed (bands widened, click in the button's middle, a claim counts
  once the button is gone), awaiting Qualitas's confirmation.

- Chest step (a user's suggestion, 2026-10-28: check whether the bag is empty instead of
  going through the whole list): done, verified live 2026-10-29 (released in 0.3.35): a
  visit with nothing to open went from 21.4 s to 6.5 s (medians of 1,026 visits on
  2026-10-27 and 965 on 2026-10-29, Mail line to Open Town line), and 56 visits opened
  chests. The visible slots are read once
  (two reads that agree) and a chest with an icon reference is tried only when a slot holds
  it; chests without one are still searched by colour; no wheel when the list ends in view.
  Reads that disagree, the bag's X not seen, a dry run, the first visit of a run and one an
  hour go the old way (a full check counts once it saw the bag's X). Expected 21.3 s -> about 6 s a visit on the owner's account
  (MEASUREMENTS 2026-10-28). Still to check: the "the bag shows ..." line against the bag
  itself, bag-look.png if it ever shows. Left: opening the bag takes 3.6 s,
  probably 2.5 s of it in waits that run out (wait_still on the animated battlefield, the
  click on a Chests tab that is already open; not traced); a grid read is 0.2 s of Python
  loops (an integral image would make it a few ms).

- Celestial chests (fixed 2026-09-29, a user's report; verified live 2026-10-01): "Nebula and
  Higher" / "Cosmic and Higher" opened every celestial chest (AHK ladder). On the owner's game
  "Nebula and Higher" opened Solar x30, Lunar x30 and Comet x27 and kept Nebula x4 (the owner's
  setting is back to "Don't Exclude Any"). Solar and Nebula keep the colour search (it hit the
  right slots, docs/MEASUREMENTS.md 2026-10-01); icon references for them are not added: the
  chest grid slides its window by 4 px, and 2 px off that grid Solar reads 11 levels away (the
  limit is 10). Comet matched at 9.1 that day: a finer slide (2 px) would make every chest icon
  sturdier. Galaxy and Cosmic were never in the owner's bag.
