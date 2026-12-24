"""Tests for app.paths base-dir resolution."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from app import paths


def test_base_dir_in_development_is_cwd() -> None:
    assert paths.base_dir() == Path.cwd()


def test_app_path_joins_under_base_dir(monkeypatch) -> None:
    monkeypatch.setattr(paths, "base_dir", lambda: Path("/opt/app"))
    assert paths.app_path("data", "config.json") == Path("/opt/app/data/config.json")


def test_base_dir_frozen_uses_executable_folder(monkeypatch) -> None:
    monkeypatch.setattr(paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        paths.sys, "executable", "/downloads/StravaProtocolGenerator", raising=False
    )
    assert paths.base_dir() == Path("/downloads")


def test_base_dir_frozen_macos_app_uses_bundle_parent(monkeypatch) -> None:
    monkeypatch.setattr(paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(
        paths.sys,
        "executable",
        "/Applications/StravaProtocolGenerator.app/Contents/MacOS/StravaProtocolGenerator",
        raising=False,
    )
    assert paths.base_dir() == Path("/Applications")


@pytest.mark.parametrize(("ours", "dialogs"), [("NFC", "NFD"), ("NFD", "NFC")])
def test_a_picked_file_is_known_in_a_folder_with_marked_letters(
    monkeypatch, tmp_path, ours, dialogs
) -> None:
    # A Mac names one folder with U+0439 or with U+0438 U+0306; the dialog may differ.
    race = "\u0413\u043e\u043d\u043a\u0430 \u0437\u0438\u043c\u043d\u0438\u0439"
    home = tmp_path / unicodedata.normalize(ours, race)
    picked = tmp_path / unicodedata.normalize(dialogs, race) / "output/gr.html"
    monkeypatch.setattr(paths, "base_dir", lambda: home)
    assert paths.portable_path(str(picked), home / "output") == "gr.html"


def test_a_picked_file_stays_whole_when_the_output_is_kept_elsewhere(
    monkeypatch, tmp_path
) -> None:
    # Its way from there would lead a copy of the folder back to the original.
    home = tmp_path / "event"
    monkeypatch.setattr(paths, "base_dir", lambda: home)
    picked = str(home / "gr.html")
    assert paths.portable_path(picked, tmp_path / "site") == picked
