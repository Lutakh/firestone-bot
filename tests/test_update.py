"""Self-update: version comparison, release parsing, checksums, payload lookup, updater script."""

import os
from types import SimpleNamespace

import pytest

from firestone_bot import app as app_module
from firestone_bot import update


def test_version_parsing_and_comparison():
    assert update.parse_version("v1.2.3") == (1, 2, 3)
    assert update.parse_version("0.1") == (0, 1)
    assert update.parse_version("nightly") == ()
    assert update.is_newer("v0.2.0", "0.1.0")
    assert update.is_newer("0.1.1", "0.1")
    assert not update.is_newer("0.1.0", "0.1.0")
    assert not update.is_newer("v0.0.9", "0.1.0")
    assert not update.is_newer("beta", "0.1.0")


def test_release_from_api_picks_assets_and_notes():
    r = update.release_from_api(
        {
            "tag_name": "v0.3.0",
            "body": "notes",
            "html_url": "https://x/releases/v0.3.0",
            "assets": [
                {"name": "FirestoneBot-windows.zip", "browser_download_url": "u1"},
                {"name": "SHA256SUMS.txt", "browser_download_url": "u2"},
                {"name": "broken"},
            ],
        }
    )
    assert r.version == "0.3.0" and r.tag == "v0.3.0" and r.notes == "notes"
    assert r.assets == {"FirestoneBot-windows.zip": "u1", "SHA256SUMS.txt": "u2"}
    assert r.checksums_url == "u2"


def test_asset_name_per_platform():
    assert update.asset_name("win32").endswith("windows.zip")
    assert update.asset_name("darwin").endswith("macos.zip")
    assert update.asset_name("linux").endswith("linux.tar.gz")
    assert update.asset_name("freebsd") == update.asset_name("linux")


def test_parse_checksums():
    text = (
        "ab" * 32 + "  FirestoneBot-windows.zip\n" + "cd" * 32 + " *FirestoneBot-macos.zip\nnoise\n"
    )
    assert update.parse_checksums(text) == {
        "FirestoneBot-windows.zip": "ab" * 32,
        "FirestoneBot-macos.zip": "cd" * 32,
    }


def test_checksums_listing_the_exe_still_give_the_archive_hash():
    """CI also lists the FirestoneBot.exe inside the Windows zip (README, antivirus warnings);
    the updater, every installed one included, reads only the line of its own archive."""
    text = "ab" * 32 + "  FirestoneBot-windows.zip\n" + "ef" * 32 + "  FirestoneBot.exe\n"
    sums = update.parse_checksums(text)
    assert sums[update.asset_name("win32")] == "ab" * 32
    assert sums["FirestoneBot.exe"] == "ef" * 32


def test_find_payload_layouts(tmp_path):
    win = tmp_path / "win"
    (win / "_internal").mkdir(parents=True)
    (win / "FirestoneBot.exe").write_text("")
    assert update.find_payload(str(win)) == str(win)
    lin = tmp_path / "lin" / "FirestoneBot"
    (lin / "_internal").mkdir(parents=True)
    (lin / "FirestoneBot").write_text("")
    assert update.find_payload(str(tmp_path / "lin")) == str(lin)
    mac = tmp_path / "mac"
    (mac / "FirestoneBot.app").mkdir(parents=True)
    assert update.find_payload(str(mac)) == str(mac / "FirestoneBot.app")
    with pytest.raises(update.UpdateError):
        update.find_payload(str(tmp_path))


def test_safe_members_rejects_escapes():
    with pytest.raises(update.UpdateError):
        update._safe_members(["ok/x", "../evil"])
    with pytest.raises(update.UpdateError):
        update._safe_members(["/abs"])


def test_swap_script_posix_moves_only_program_files_and_keeps_previous():
    text, runner = update.swap_script(
        4242,
        "/inst",
        "/FirestoneBot.update",
        ["FirestoneBot", "_internal"],
        ["/inst/FirestoneBot"],
        platform="linux",
    )
    assert runner == ["/bin/sh"] and "kill -0 4242" in text
    # settings.ini lives in /inst: only the program entries move
    assert "mv '/inst/FirestoneBot' '/inst/FirestoneBot.swap/FirestoneBot' || undo" in text
    assert "mv '/inst/_internal' '/inst/FirestoneBot.swap/_internal' || undo" in text
    assert "mv '/FirestoneBot.update/FirestoneBot' '/inst/FirestoneBot' || undo" in text
    assert "mv '/inst'" not in text
    # the replaced version is kept for a rollback, and put back on failure
    assert "mv '/inst/FirestoneBot.swap' '/inst/FirestoneBot.previous'" in text
    assert "mv '/inst/FirestoneBot.swap/_internal' '/inst/_internal'" in text


def test_swap_script_macos_swaps_the_bundle_and_reopens_it():
    text, _ = update.swap_script(
        7, "/Apps/FirestoneBot.app", "/Apps/FirestoneBot.update", ["FirestoneBot.app"], [], "darwin"
    )
    assert "mv '/Apps/FirestoneBot.app' '/Apps/FirestoneBot.swap/FirestoneBot.app' || undo" in text
    assert "mv '/Apps/FirestoneBot.update/FirestoneBot.app' '/Apps/FirestoneBot.app'" in text
    assert "open -n '/Apps/FirestoneBot.app' &" in text
    assert "mv '/Apps/FirestoneBot.swap' '/Apps/FirestoneBot.previous'" in text


def test_swap_script_windows_has_undo_label():
    text, runner = update.swap_script(
        99,
        r"C:\Bot",
        r"C:\FirestoneBot.update",
        ["FirestoneBot.exe", "_internal"],
        [r"C:\Bot\FirestoneBot.exe"],
        "win32",
    )
    assert runner == ["cmd", "/c"] and "tasklist" in text
    assert "ping -n 2" in text and "timeout" not in text  # timeout.exe needs a console
    assert (
        r'move "C:\Bot\FirestoneBot.exe" "C:\Bot\FirestoneBot.swap\FirestoneBot.exe" || goto undo'
        in text
    )
    assert r'move "C:\FirestoneBot.update\_internal" "C:\Bot\_internal" || goto undo' in text
    assert r'move "C:\Bot\FirestoneBot.swap" "C:\Bot\FirestoneBot.previous"' in text
    assert text.index(":undo") > text.index('start ""')


def test_program_entries_per_platform():
    assert update.program_entries("/x/FirestoneBot.app", "darwin") == ["FirestoneBot.app"]
    assert update.program_entries(r"C:\Bot", "win32") == ["FirestoneBot.exe", "_internal"]
    assert update.program_entries("/inst", "linux") == ["FirestoneBot", "_internal"]


def test_previous_version_reads_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(update.sys, "platform", "linux")
    inst = tmp_path / "inst"
    inst.mkdir()
    assert update.previous_version(str(inst)) is None
    prev = inst / "FirestoneBot.previous"
    (prev / "_internal").mkdir(parents=True)
    (prev / "FirestoneBot").write_text("")
    assert update.previous_version(str(inst)) == "unknown"
    (inst / "FirestoneBot.previous.json").write_text('{"version": "0.1.9"}')
    assert update.previous_version(str(inst)) == "0.1.9"
    with pytest.raises(update.UpdateError):
        update.rollback(str(tmp_path / "nothing"))


def test_install_target_is_none_from_source():
    assert update.install_target() is None
    if update.sys.platform != "darwin":
        assert update.staging_dir("/x/FirestoneBot") == os.path.abspath(
            os.path.join("/x", "FirestoneBot.update")
        )


def test_swap_script_keep_dir_puts_previous_with_the_user_files():
    text, _ = update.swap_script(
        1,
        "/Applications/FirestoneBot.app",
        "/Users/u/Library/Application Support/FirestoneBot/FirestoneBot.update",
        ["FirestoneBot.app"],
        [],
        "darwin",
        keep_dir="/Users/u/Library/Application Support/FirestoneBot",
    )
    assert (
        "mv '/Applications/FirestoneBot.app' '/Users/u/Library/Application Support/FirestoneBot/FirestoneBot.swap/FirestoneBot.app'"
        in text
    )
    assert "'/Users/u/Library/Application Support/FirestoneBot/FirestoneBot.previous'" in text


def test_render_notes_headings_bullets_bold():
    from firestone_bot.gui.update_dialog import render_notes

    runs = render_notes("## Updates\n- The **updater** moves files.\n\nPlain line\n")
    assert runs[0] == ("Updates\n", "h2")
    assert runs[1] == ("•  ", "bullet")
    assert ("updater", "bold") in runs
    assert runs[-1] == ("Plain line", "text")  # trailing newline runs are dropped
    assert render_notes("") == []


@pytest.mark.parametrize("arrived", [True, False], ids=["archive there now", "still missing"])
def test_retry_asks_github_again_when_the_release_was_read_before_its_archive(
    monkeypatch, tmp_path, arrived
):
    """The macOS archive can join a release later than the others (build.yml, release-macos):
    the release the launcher read before that has no archive for a Mac, whatever GitHub has."""
    name = update.asset_name()
    early = update.Release("9.9.9", "v9.9.9", "notes", {"SHA256SUMS.txt": "sums"})
    now = update.Release("9.9.9", "v9.9.9", "notes", {"SHA256SUMS.txt": "sums", name: "archive"})
    asked, downloaded, shown = [], [], []

    def check_latest():
        asked.append(1)
        return now if arrived else early

    def download(release, dest, progress):
        if not release.asset_url:
            raise update.UpdateError(f"release {release.tag} has no {name} asset")
        downloaded.append(release)
        return str(tmp_path / name)

    monkeypatch.setattr(update, "install_target", lambda: str(tmp_path))
    monkeypatch.setattr(update, "staging_dir", lambda target=None: str(tmp_path / "staging"))
    monkeypatch.setattr(update, "check_latest", check_latest)
    monkeypatch.setattr(update, "download", download)
    monkeypatch.setattr(update, "extract", lambda archive, staging: "payload")
    monkeypatch.setattr(
        app_module.threading, "Thread", lambda target, **kw: SimpleNamespace(start=target)
    )
    app = SimpleNamespace(
        _update={"release": early, "payload": None, "busy": False},
        window=SimpleNamespace(
            post_call=lambda fn: fn(), show_update=lambda text, *rest: shown.append(text)
        ),
        _ask_install=lambda: shown.append("ask"),
    )
    app_module.App._download_update(app)
    assert asked == [1] and app._update["busy"] is False
    if arrived:
        assert downloaded == [now] and app._update["release"] is now
        assert app._update["payload"] == "payload" and shown[-1] == "ask"
        app_module.App._download_update(app)  # a complete release is not asked for again
        assert asked == [1]
    else:
        assert not downloaded and app._update["payload"] is None
        assert shown[-1] == f"Update failed: release v9.9.9 has no {name} asset"
