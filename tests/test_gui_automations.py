"""Source coverage, real automation gates and native list/detail settings writes."""

from collections import Counter

import pytest

from firestone_bot.gui.automation_catalog import (
    AUTOMATIONS,
    CARD_OPTIONS,
    CATEGORIES,
    GROUPS_BY_ID,
    WORKSHOP_GROUPS,
    disabled_reason,
    group_status,
    matches_group,
    setting_on,
)
from firestone_bot.gui.catalog import INVERTED_KEYS, OPTIONS, SELL_KEYS, WM_NONE
from firestone_bot.progress import Progress
from firestone_bot.settings import Settings


def settings(**values):
    model = Settings(path="unused-settings.ini", loaded=True)
    for key, value in values.items():
        model.set(key, str(value))
    return model


def enabled(model, group_id, key, progress=None):
    return disabled_reason(model, GROUPS_BY_ID[group_id], key, progress) is None


def test_catalog_places_every_current_option_once():
    counts = Counter(key for group in (*AUTOMATIONS, *WORKSHOP_GROUPS) for key in group.keys)
    # every option once: in one group, or in its hand-built card (CARD_OPTIONS)
    assert set(counts) | set(CARD_OPTIONS) == set(OPTIONS)
    assert not set(counts) & set(CARD_OPTIONS)
    assert set(counts.values()) == {1}
    assert len(GROUPS_BY_ID) == len(AUTOMATIONS) + len(WORKSHOP_GROUPS)
    assert {group.category for group in AUTOMATIONS} == set(CATEGORIES) - {"All"}
    for group in (*AUTOMATIONS, *WORKSHOP_GROUPS):
        assert group.summary and group.title
        assert group.master is None or group.master in group.keys
        assert set(group.independent) <= set(group.keys)
        assert set(group.parents) <= set(OPTIONS)


def test_search_matches_setting_names_labels_and_all_query_words():
    engineer = GROUPS_BY_ID["engineer"]
    assert matches_group(engineer, "Blueprints", "Develop")
    assert matches_group(engineer, "war engineer")
    assert not matches_group(engineer, "Blueprints", "Trade")
    assert not matches_group(engineer, "war alchemy")
    assert matches_group(GROUPS_BY_ID["chests"], "Keep jewel chests")
    assert matches_group(GROUPS_BY_ID["tree"], "PTree")


@pytest.mark.parametrize("key", sorted(INVERTED_KEYS))
def test_inverted_options_have_positive_enabled_meaning(key):
    model = settings(**{key: "0"})
    assert setting_on(model, key)
    model.set(key, "1")
    assert not setting_on(model, key)


def test_chest_controls_follow_independent_gifts_and_blessing_paths():
    model = settings(Chests=0, Bless=1, BlessingChests=1)
    assert not enabled(model, "chests", "GearChestExclude")
    assert not enabled(model, "chests", "JewelChestExclude")
    for key in ("OracleGifts", "MysteryBoxes", "BlessingChests", "CelestialChestExclude"):
        assert enabled(model, "chests", key)
    model.set("Chests", "1")
    assert not enabled(model, "chests", "BlessingChests")
    assert enabled(model, "chests", "CelestialChestExclude")
    model.set("Bless", "0")
    assert not enabled(model, "chests", "CelestialChestExclude")
    assert enabled(model, "chests", "OracleGifts")


def test_oracle_blessing_bag_option_survives_oracle_switch_and_level_lock():
    model = settings(SkipOracle=1, Bless=1)
    progress = Progress(account_level=12)
    assert enabled(model, "oracle", "Bless", progress)
    assert not enabled(model, "oracle", "Rituals", progress)
    assert group_status(model, GROUPS_BY_ID["oracle"], progress) == "Partly enabled"


def test_guardian_order_can_run_through_either_real_path():
    model = settings(GuardianVisit=0, NoGuild=0, Chaos=1, GuardianChaosUpgrades=1)
    assert enabled(model, "guardians", "ChaosGuardianOrder")
    model.set("NoGuild", "1")
    assert not enabled(model, "guardians", "ChaosGuardianOrder")
    model.set("GuardianVisit", "1")
    assert enabled(model, "guardians", "ChaosGuardianOrder")
    model.set("GuardianChaosUpgrades", "0")
    assert not enabled(model, "guardians", "ChaosGuardianOrder")
    model.set("GuardianTraining", "0")
    assert not enabled(model, "guardians", "GuardianTrain")


def test_enlightenment_limits_follow_their_switch_and_keep_the_roster_picker():
    model = settings(GuardianEnlighten=0, GuardianVisit=0, GuardianTraining=0)
    limits = ("MaxEnlighten", "MaxEnlightenDust", "EnlightenDustReserve")
    assert enabled(model, "enlightenment", "GuardianEnlighten")
    assert not any(enabled(model, "enlightenment", key) for key in limits)
    assert not enabled(model, "guardians", "GuardianTrain")
    assert group_status(model, GROUPS_BY_ID["enlightenment"]) == "Off"
    model.set("GuardianEnlighten", "1")
    assert all(enabled(model, "enlightenment", key) for key in limits)
    # the guardian it enlightens is the one chosen for training, visits and training off
    assert enabled(model, "guardians", "GuardianTrain")
    assert group_status(model, GROUPS_BY_ID["enlightenment"]) == "Enabled"
    model.set("GuardianEnlighten", "0")
    model.set("EventDecoratedHeroes", "1")
    assert enabled(model, "guardians", "GuardianTrain")
    # the auto switch: the guardian is chosen before the bot turns the event on
    model.set("EventDecoratedHeroes", "0")
    model.set("EventDecoratedHeroesAuto", "1")
    assert enabled(model, "guardians", "GuardianTrain")


def test_decorated_heroes_switch_is_read_only_while_the_bot_turns_it_on_and_off():
    """The auto switch (2026-09-29): the event switch keeps showing its state, but a hand
    turning it off during the event would be undone at the bot's next look."""
    group = GROUPS_BY_ID["daily_rewards"]
    keys = group.keys
    assert keys.index("EventDecoratedHeroesAuto") == keys.index("EventDecoratedHeroes") - 1
    model = settings(EventDecoratedHeroes=1, EventDecoratedHeroesAuto=0)
    assert enabled(model, "daily_rewards", "EventDecoratedHeroes")
    assert enabled(model, "daily_rewards", "EventDecoratedHeroesAuto")
    model.set("EventDecoratedHeroesAuto", "1")
    before = dict(model.values)
    reason = disabled_reason(model, group, "EventDecoratedHeroes")
    assert reason == (
        "Turned on and off by the bot while 'Turn Decorated Heroes on when the event starts' is on."
    )
    assert OPTIONS["EventDecoratedHeroesAuto"].label in reason
    assert enabled(model, "daily_rewards", "EventDecoratedHeroesAuto")
    assert model.values == before  # the switch's own value is kept (and shown)
    model.set("EventDecoratedHeroes", "0")  # the same while the event switch is off
    assert not enabled(model, "daily_rewards", "EventDecoratedHeroes")
    model.set("EventDecoratedHeroesAuto", "0")
    assert enabled(model, "daily_rewards", "EventDecoratedHeroes")


def test_the_christmas_event_has_its_own_switch_on_by_default():
    """Owner request 2026-12-24: the player chooses whether the bot handles the event. It asks
    nothing of the other event switches."""
    group = GROUPS_BY_ID["daily_rewards"]
    assert group.keys.index("EventChristmas") == group.keys.index("Events") + 1
    assert OPTIONS["EventChristmas"].kind == "switch"
    assert Settings().flag("EventChristmas")
    model = settings(Events=0, EventDecoratedHeroes=0, EventDecoratedHeroesAuto=0)
    assert enabled(model, "daily_rewards", "EventChristmas")
    model.set("EventDecoratedHeroesAuto", "1")
    assert enabled(model, "daily_rewards", "EventChristmas")


def test_guild_and_campaign_dependencies_do_not_erase_children():
    model = settings(NoGuild=1, Chaos=1, ChaosBooks=1, MapMissions=1, Campaign=1, Liberation=0)
    before = dict(model.values)
    for group, key in (("chaos", "ChaosBooks"), ("tree", "PTree"), ("awakening", "Awaken")):
        assert not enabled(model, group, key)
    assert not enabled(model, "campaign", "DungeonQuest")
    assert model.values == before
    model.set("Liberation", "1")
    assert enabled(model, "campaign", "DungeonQuest")
    model.set("MapMissions", "0")
    assert not enabled(model, "campaign", "Campaign")


def test_scarab_claim_and_artifact_crafting_are_independent_of_play():
    model = settings(Beer=1, Scarab=1, Token=0)
    assert enabled(model, "scarab", "ScarabTokenClaim")
    assert not enabled(model, "scarab", "MaxScarab")
    assert not enabled(model, "tavern", "CraftArtifact")
    model.set("Beer", "0")
    assert enabled(model, "tavern", "CraftArtifact")
    assert not enabled(model, "tavern", "MaxTokens")


def test_engineer_controls_follow_the_upgrade_mode():
    model = settings(NoEng=0, UpgradeWM=WM_NONE)
    assert not enabled(model, "engineer", "WMOptions")
    model.set("UpgradeWM", "Upgrade Aegis")
    model.set("WMOptions", "Level Only")
    assert enabled(model, "engineer", "WMOptions")
    assert not enabled(model, "engineer", "Blueprints")
    model.set("WMOptions", "Blueprints Only")
    assert enabled(model, "engineer", "Blueprints")


def test_the_map_editor_has_no_coordinates_mode_left():
    """No setting chooses how the missions are found (owner, 2026-10-31: their labels, the
    fixed list only as the automatic fallback): no mode, no category order; every map option
    follows the map switch alone."""
    keys = GROUPS_BY_ID["map"].keys
    assert keys == ("MapMissions", "MapOpen", "MapHotkey", "MapReset")
    assert not {"MapMode", "Priority1", "Priority5"} & set(OPTIONS)
    model = settings(MapMissions=1, MapOpen="hotkey", MapReset=1)
    assert all(enabled(model, "map", key) for key in keys)
    model.set("MapMissions", "0")
    assert not any(enabled(model, "map", key) for key in keys if key != "MapMissions")


def test_known_level_locks_preserve_configuration_and_unknown_levels_do_not_gate():
    model = settings(Crystal=1, NoGuild=0, MaxCrystals=17)
    before = dict(model.values)
    assert not enabled(model, "crystal", "MaxCrystals", Progress(account_level=49, guild_level=5))
    assert not enabled(model, "crystal", "MaxCrystals", Progress(account_level=200, guild_level=4))
    assert enabled(model, "crystal", "MaxCrystals", Progress())
    assert model.values == before
    assert not enabled(model, "merchant", "BuyEx", Progress(account_level=64))
    assert enabled(model, "merchant", "SellEx", Progress(account_level=64))


def test_compatibility_is_read_only_and_restart_test_requires_restarts():
    model = settings(RestartGame=0)
    assert not enabled(model, "restart", "RestartGameTime")
    assert not enabled(model, "restart", "RestartGameTest")
    model.set("RestartGame", "1")
    assert enabled(model, "restart", "RestartGameTest")
    assert not enabled(model, "compatibility", "Talents450")
    assert not enabled(model, "compatibility", "Talents800")


def test_map_key_only_applies_when_keyboard_opening_can_be_used():
    model = settings(MapOpen="icon", InterfaceStyle="new")
    assert not enabled(model, "map", "MapHotkey")
    model.set("MapOpen", "hotkey")
    assert enabled(model, "map", "MapHotkey")
    model.set("MapOpen", "auto")
    assert not enabled(model, "map", "MapHotkey")
    model.set("InterfaceStyle", "classic")
    assert enabled(model, "map", "MapHotkey")


def test_native_editors_write_live_settings_cache_views_and_release_observers(tmp_path):
    """No game input is connected: exercise real controls with an isolated settings file."""
    import tkinter as tk
    from types import SimpleNamespace

    ctk = pytest.importorskip("customtkinter")
    from firestone_bot.gui import theme
    from firestone_bot.gui.binding import Binder
    from firestone_bot.gui.context import PageContext
    from firestone_bot.gui.pages.automations import AutomationsPage

    theme.set_skin("Fieldbook")
    try:
        root = ctk.CTk()
    except tk.TclError as exc:
        pytest.skip(f"no display: {exc}")
    root.geometry("1280x850")
    errors = []
    root.report_callback_exception = lambda *exc: errors.append(exc)
    model = Settings(path=str(tmp_path / "settings.ini"), loaded=True)
    binder = Binder(model, root, lambda *_: None, save_delay_ms=60000)
    ticks = []

    def register_tick(callback):
        ticks.append(callback)
        return lambda: ticks.remove(callback) if callback in ticks else None

    ctx = PageContext(
        settings=model,
        binder=binder,
        callbacks={},
        show_page=lambda *_: None,
        base_dir=str(tmp_path),
        register_tick=register_tick,
        root=root,
        window=SimpleNamespace(gui_state={"automation_query": "no matching setting"}),
    )
    page = None
    try:
        page = AutomationsPage(root, ctx)
        page.pack(fill="both", expand=True)
        root.update()
        alchemy = page.editors["alchemy"]
        alchemy.rows["Alch"].control.widget.deselect()
        root.update()
        assert model.get("Alch") == "1"
        assert alchemy.rows["Coin"].control.widget.cget("state") == "disabled"
        alchemy.rows["Alch"].control.widget.select()
        root.update()
        assert model.get("Alch") == "0"
        assert alchemy.rows["Coin"].control.widget.cget("state") == "normal"
        page.open_group("guardians")
        root.update()
        guardian = page.editors["guardians"]
        assert model.get("GuardianTrain") == "Vermilion"
        assert guardian.rows["GuardianTrain"].control.widget.get() == "(unknown) Vermilion"
        model.set("EnlightenCountDaily", "25")
        model.set("EnlightenDustDaily", "500")
        page.open_group("enlightenment")
        enlightenment = page.editors["enlightenment"]
        enlightenment.refresh(None)
        rows = enlightenment.rows
        assert rows["MaxEnlighten"].control.live.cget("text") == "25 today"
        assert rows["MaxEnlightenDust"].control.live.cget("text") == "500 dust today"
        page.open_group("merchant")
        radio = page.editors["merchant"].composites["selling"][0].control
        radio.var.set("SellNoGold")
        radio._changed()
        assert {key: model.get(key) for key in SELL_KEYS} == {
            "SellScrolls": "0",
            "SellNoGold": "1",
            "SellAll": "0",
            "SellNone": "0",
        }
        page.open_group("guardians")
        ordered = guardian.composites["guardian_order"][0]
        assert model.get("ChaosGuardianOrder") == "1,2,3,4"
        ordered._move(0, 1)
        assert model.get("ChaosGuardianOrder") == "2,1,3,4"
        binder.var("GuardianChaosUpgrades").set("0")
        root.update()
        assert all(button.cget("state") == "disabled" for button in ordered.buttons)
        assert "automation_query" not in ctx.window.gui_state
        assert not hasattr(page, "query")
        page.set_category("Expeditions")
        root.update()
        assert not errors, [(kind.__name__, str(error)) for kind, error, _ in errors]
        assert not page.group_buttons["alchemy"].winfo_ismapped()
        page.open_group("alchemy")
        root.update()
        assert page.selected == "alchemy" and page.category == "All"
        trace_counts = {key: len(var.trace_info()) for key, (var, _) in binder._vars.items()}
        for _ in range(3):
            page.open_group("merchant")
            page.open_group("alchemy")
        assert page.editors["alchemy"] is alchemy
        assert trace_counts == {
            key: len(var.trace_info()) for key, (var, _) in binder._vars.items()
        }
        # At the supported compact window size the settings remain inside the inspector.
        root.geometry("980x780")
        root.update()
        for group in AUTOMATIONS:
            page.open_group(group.id)
            root.update()
            editor = page.editors[group.id]
            canvas = page.inspector._parent_canvas
            right_edge = canvas.winfo_rootx() + canvas.winfo_width()
            for row in editor.rows.values():
                control = row.control_widget
                assert control.winfo_rootx() + control.winfo_width() <= right_edge, group.id
        root.update()
        assert len(page.editors) == len(AUTOMATIONS)
        assert binder.keys() == {key for group in AUTOMATIONS for key in group.keys}
        assert not errors
        page.destroy()
        page = None
        binder.release_view()
        assert not ticks and not binder._reload_hooks
        assert all(len(var.trace_info()) == 1 for var, _ in binder._vars.values())
        binder.var("MapOpen").set("icon")
        binder.flush()
        binder.reload()
        root.update()
        assert model.get("MapOpen") == "icon"
        assert not errors
    finally:
        if page is not None:
            page.destroy()
        binder.flush()
        root.destroy()
