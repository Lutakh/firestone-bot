"""The release part of .github/workflows/build.yml, read as text (no YAML library here).

GitHub is short of Mac machines: a job that none took within 15 minutes is cancelled. That held
v0.3.40 back for every player on 2026-12-24: the macOS archive has its own jobs since, asked for
again on a tag, and joins the release when it is ready."""

import itertools
import os
import re

from firestone_bot import update

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRIES = ["macos", "macos-2", "macos-3", "macos-4"]


def _jobs() -> dict[str, str]:
    path = os.path.join(ROOT, ".github", "workflows", "build.yml")
    with open(path, encoding="utf-8") as f:
        text = f.read().split("\njobs:\n")[1]
    parts = re.split(r"(?m)^  ([a-z0-9-]+):\n", text)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def test_the_release_does_not_wait_for_a_mac_machine():
    jobs = _jobs()
    assert re.findall(r"- os: (\S+)", jobs["build"]) == ["windows-latest", "ubuntu-22.04"]
    assert re.findall(r"(?m)^    needs: (.*)$", jobs["release"]) == ["build"]
    assert not [name for name in TRIES if name in re.findall(r"needs: .*", jobs["virustotal"])[0]]
    # each archive the launcher asks for is built, by one of the two lists of machines
    built = re.findall(r"archive: (\S+)", jobs["build"] + jobs["macos"])
    assert sorted(built) == sorted(update.ASSET_NAMES.values())


def test_on_a_tag_a_mac_machine_is_asked_for_again_after_each_failed_try():
    jobs = _jobs()
    assert [name for name in jobs if name.startswith("macos")] == TRIES
    assert "\n    if:" not in "\n" + jobs["macos"]
    for before, name in itertools.pairwise(TRIES):
        job = jobs[name]
        assert job.startswith(f"    needs: {before}\n")
        condition = re.search(r"(?m)^    if: \$\{\{ (.*) \}\}$", job).group(1)
        # !cancelled(): with no status function a job is skipped when the one it needs did not
        # succeed; and a run cancelled by hand asks for no other machine
        assert condition.startswith("!cancelled() && ")
        # not a list of failures: a job no machine took can have the result "abandoned", which
        # GitHub does not document (actions/runner-images issue 15291)
        result = f"needs.{before}.result"
        assert condition.endswith(f"{result} != 'success' && {result} != 'skipped'")
        # the same machine and the same steps as the first try, whose anchors they take
        assert "strategy: *macos-strategy\n" in job and "steps: *build-steps\n" in job
    # a branch asks once: the later tries hang on the second one, which only a tag starts
    assert "if: ${{ !cancelled() && startsWith(github.ref, 'refs/tags/v') && " in jobs["macos-2"]
    assert "steps: &build-steps" in jobs["build"] and "steps: *build-steps\n" in jobs["macos"]
    assert "strategy: &macos-strategy\n" in jobs["macos"]


def test_the_macos_archive_joins_the_release_then_the_checksums_with_its_line():
    jobs = _jobs()
    job = jobs["release-macos"]
    assert job.count("    needs: [release, " + ", ".join(TRIES) + "]\n") == 1
    condition = re.search(r"(?m)^    if: \$\{\{ (.*) \}\}$", job).group(1)
    one_try = " || ".join(f"needs.{name}.result == 'success'" for name in TRIES)
    assert condition == f"always() && needs.release.result == 'success' && ({one_try})"
    # the checksums of the same archives, by the same step: the other lines do not change
    assert "- &checksums\n" in jobs["release"] and "- *checksums\n" in job
    # the archive first: a line of SHA256SUMS.txt never names a file that is not there yet
    files = re.search(r"for file in (.*); do", job).group(1).split()
    assert files == [update.ASSET_NAMES["darwin"], update.CHECKSUMS_NAME]
    steps = ["download-artifact@", "- *checksums", "gh release download", "gh release upload"]
    assert [job.index(step) for step in steps] == sorted(job.index(step) for step in steps)
    assert "\n      contents: write" in job and " --clobber " in job
