"""Qt-level tests for the main window.

``main_window`` is excluded from coverage, so these run under the offscreen Qt platform
to guard the widget wiring (here: the stage tab label tracking the stage name field).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import pytest
from PySide6.QtCore import QDate
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton

from app import main_window as mw
from app.config import (
    AppConfig,
    CupConfig,
    ProtocolFormat,
    SegmentConfig,
    StageConfig,
)
from app.pipeline import _cup_paths, _stage_paths

_app = QApplication.instance() or QApplication([])


def test_app_icon_exists_and_loads() -> None:
    assert Path(mw.ICON_PATH).exists()
    assert not QIcon(mw.ICON_PATH).isNull()


def test_tab_title_follows_stage_name() -> None:
    window = mw.MainWindow()
    first_tab = window._tabs.widget(0)
    first_tab.name.setText("Day 1")
    assert window._tabs.tabText(0) == "Day 1"


def test_tab_title_falls_back_when_name_cleared() -> None:
    window = mw.MainWindow()
    first_tab = window._tabs.widget(0)
    first_tab.name.setText("")
    assert window._tabs.tabText(0) == "Stage 1"


def test_added_stage_tab_also_tracks_its_name() -> None:
    window = mw.MainWindow()
    window._add_stage_copy(1)
    new_index = window._tabs.currentIndex()
    window._tabs.widget(new_index).name.setText("Day 2")
    assert window._tabs.tabText(new_index) == "Day 2"


def test_add_stage_right_inserts_copy_after_current() -> None:
    window = mw.MainWindow()
    window.apply_config(AppConfig(stages=[StageConfig(name="A")], cup=CupConfig()))
    window._tabs.setCurrentIndex(0)
    window._add_stage_copy(1)
    assert window._tabs.count() == 2
    assert window._tabs.currentIndex() == 1
    assert window._tabs.widget(0).name.text() == "A"
    assert window._tabs.widget(1).name.text() == "A"


def test_add_stage_left_inserts_copy_before_current() -> None:
    window = mw.MainWindow()
    window.apply_config(
        AppConfig(
            stages=[StageConfig(name="A"), StageConfig(name="B")], cup=CupConfig()
        )
    )
    window._tabs.setCurrentIndex(1)
    window._add_stage_copy(0)
    assert window._tabs.count() == 3
    assert window._tabs.currentIndex() == 1
    assert window._tabs.widget(1).name.text() == "B"
    assert window._tabs.widget(2).name.text() == "B"


def test_stage_form_uses_compact_spacing() -> None:
    # The stages tab drives the window height, so its form and race panel are tight.
    tab = mw.StageTab(StageConfig())
    assert tab._form.verticalSpacing() == 3
    assert tab._form.contentsMargins().top() == 0
    assert tab.race_info.layout().verticalSpacing() == 3


def test_stage_date_fields_are_date_fields() -> None:
    tab = mw.StageTab(StageConfig(date_from="2026-08-01", date_to="2026-08-02"))
    assert isinstance(tab.date_from, mw.DateField)
    assert tab.date_from.iso() == "2026-08-01"
    assert tab.date_to.iso() == "2026-08-02"


def test_stage_date_field_keeps_typed_text() -> None:
    tab = mw.StageTab(StageConfig())
    tab.date_from.edit.setText("2026-07-14")  # plain text survives, like a line edit
    assert tab.date_from.iso() == "2026-07-14"
    assert tab.to_config().date_from == "2026-07-14"


def test_stage_date_field_calendar_fills_iso() -> None:
    tab = mw.StageTab(StageConfig())
    tab.date_from._apply_date(QDate(2026, 7, 14))
    assert tab.date_from.iso() == "2026-07-14"


def test_stage_date_field_calendar_popup_reflects_current_value() -> None:
    tab = mw.StageTab(StageConfig(date_from="2026-07-14"))
    tab.date_from._open_calendar()
    assert tab.date_from._calendar.selectedDate() == QDate(2026, 7, 14)
    tab.date_from._calendar.close()


def test_stage_date_labels_mark_bounds_inclusive() -> None:
    tab = mw.StageTab(StageConfig())
    assert tab.field_label(tab.date_from) == "Date from (including)"
    assert tab.field_label(tab.date_to) == "Date to (including)"


def test_stage_broadcast_token_label_links_to_site_url() -> None:
    tab = mw.StageTab(StageConfig())
    assert tab.field_label(tab.token) == "Broadcast token (to Site URL)"


def test_two_column_stage_keeps_all_fields() -> None:
    stage = StageConfig(
        name="Day 7",
        date_from="2026-08-01",
        date_to="2026-08-02",
        token="bcast",
        stage_label="D7",
        section=3,
        absolute_file="abs.html",
        group_file="grp.html",
        cup_column_label="col",
        place_label="Pos",
        name_label="Rider",
        result_label="Time",
    )
    config = mw.StageTab(stage).to_config()
    assert config.name == "Day 7"
    assert config.date_from == "2026-08-01"
    assert config.date_to == "2026-08-02"
    assert config.token == "bcast"
    assert config.stage_label == "D7"
    assert config.section == 3
    assert config.absolute_file == "abs.html"
    assert config.group_file == "grp.html"
    assert config.cup_column_label == "col"
    assert config.place_label == "Pos"
    assert config.name_label == "Rider"
    assert config.result_label == "Time"


def test_stage_dates_round_trip_through_config() -> None:
    tab = mw.StageTab(StageConfig(date_from="2026-08-01", date_to="2026-08-02"))
    config = tab.to_config()
    assert config.date_from == "2026-08-01"
    assert config.date_to == "2026-08-02"


def test_stage_empty_dates_round_trip_to_empty_string() -> None:
    tab = mw.StageTab(StageConfig())
    assert tab.date_from.iso() == ""
    config = tab.to_config()
    assert config.date_from == ""
    assert config.date_to == ""


def test_auto_refresh_state_round_trips_through_config() -> None:
    window = mw.MainWindow()
    window.apply_config(AppConfig(auto_refresh=True, refresh_interval=120))
    assert window._auto_refresh.isChecked() is True
    assert window._interval.value() == 120
    collected = window.collect_config()
    assert collected.auto_refresh is True
    assert collected.refresh_interval == 120


def test_two_column_top_keeps_globals_and_cup_fields() -> None:
    window = mw.MainWindow()
    assert isinstance(window._cup, mw.CupPanel)
    config = AppConfig(
        site_url="https://s.test",
        roster_token="rt",
        template_file="t.html",
        output_dir="out",
        cup=CupConfig(name="Grand Cup", token="cup-token"),
    )
    window.apply_config(config)
    collected = window.collect_config()
    assert collected.site_url == "https://s.test"
    assert collected.roster_token == "rt"
    assert collected.template_file == "t.html"
    assert collected.output_dir == "out"
    assert collected.cup.name == "Grand Cup"
    assert collected.cup.token == "cup-token"


def test_stage_segment_id_keeps_only_the_first_token() -> None:
    tab = mw.StageTab(StageConfig(segments=[SegmentConfig("41792375")]))
    tab.segments.rows[0].segment_id.setText("41792182 stray tokens")
    ids = [s.segment_id for s in tab.to_config().segments]
    assert ids == ["41792182"]


def test_stage_add_and_remove_segment_rows() -> None:
    tab = mw.StageTab(StageConfig(segments=[SegmentConfig("111")]))
    tab.segments.add_segment(SegmentConfig("222"))
    assert [s.segment_id for s in tab.to_config().segments] == ["111", "222"]
    tab.segments.rows[0].remove.click()
    assert [s.segment_id for s in tab.to_config().segments] == ["222"]
    # The last remaining row is never removed.
    tab.segments.rows[0].remove.click()
    assert len(tab.segments.rows) == 1


def test_stage_freeze_checkbox_round_trips() -> None:
    tab = mw.StageTab(StageConfig(freeze_strava_data=True))
    assert tab.freeze_strava_data.isChecked()
    assert tab.to_config().freeze_strava_data is True


def test_segment_filters_round_trip() -> None:
    from app.config import DateRange, FilterType, Gender

    segment = SegmentConfig(
        "5",
        date_range=DateRange.THIS_MONTH,
        gender=Gender.WOMEN,
        filter_type=FilterType.MY_RESULTS,
    )
    tab = mw.StageTab(StageConfig(segments=[segment]))
    row = tab.segments.rows[0]
    assert row.date_range.currentText() == "this_month"
    assert row.gender.currentText() == "F"
    assert row.filter_type.currentText() == "my_results"
    collected = tab.to_config().segments[0]
    assert collected.date_range is DateRange.THIS_MONTH
    assert collected.gender is Gender.WOMEN
    assert collected.filter_type is FilterType.MY_RESULTS


def test_segment_default_date_range_round_trips() -> None:
    from app.config import DateRange

    segment = SegmentConfig("5", date_range=DateRange.DEFAULT)
    tab = mw.StageTab(StageConfig(segments=[segment]))
    row = tab.segments.rows[0]
    assert row.date_range.currentText() == "default"
    assert tab.to_config().segments[0].date_range is DateRange.DEFAULT


def test_stage_unregistered_group_round_trips() -> None:
    tab = mw.StageTab(
        StageConfig(unregistered_group_name="Stage guests", show_unregistered=False)
    )
    assert tab.unregistered_group_name.text() == "Stage guests"
    assert tab.show_unregistered.isChecked() is False
    config = tab.to_config()
    assert config.unregistered_group_name == "Stage guests"
    assert config.show_unregistered is False


def test_cup_unregistered_group_round_trips() -> None:
    panel = mw.CupPanel(
        CupConfig(unregistered_group_name="Cup guests", show_unregistered=False)
    )
    assert panel.unregistered_group_name.text() == "Cup guests"
    assert panel.show_unregistered.isChecked() is False
    config = panel.to_config()
    assert config.unregistered_group_name == "Cup guests"
    assert config.show_unregistered is False


def test_stage_registration_columns_round_trip() -> None:
    tab = mw.StageTab(
        StageConfig(
            show_year=False,
            year_label="YOB",
            show_team=False,
            team_label="Club",
            show_city=False,
            city_label="Town",
        )
    )
    config = tab.to_config()
    assert (config.show_year, config.year_label) == (False, "YOB")
    assert (config.show_team, config.team_label) == (False, "Club")
    assert (config.show_city, config.city_label) == (False, "Town")


def test_cup_registration_columns_round_trip() -> None:
    panel = mw.CupPanel(
        CupConfig(show_year=False, show_team=False, show_city=False, team_label="Club")
    )
    config = panel.to_config()
    assert config.show_year is False
    assert config.show_team is False
    assert config.team_label == "Club"
    assert config.show_city is False


def test_stage_group_label_round_trips() -> None:
    tab = mw.StageTab(StageConfig(group_label="Group", show_group=False))
    assert tab.group_label.text() == "Group"
    assert tab.show_group.isChecked() is False
    config = tab.to_config()
    assert config.group_label == "Group"
    assert config.show_group is False


def test_cup_group_label_round_trips() -> None:
    panel = mw.CupPanel(CupConfig(group_label="Cat", show_group=False))
    assert panel.group_label.text() == "Cat"
    assert panel.show_group.isChecked() is False
    config = panel.to_config()
    assert config.group_label == "Cat"
    assert config.show_group is False


def test_stage_disable_dnf_round_trips() -> None:
    tab = mw.StageTab(StageConfig(disable_dnf=True))
    assert tab.disable_dnf.isChecked() is True
    assert tab.to_config().disable_dnf is True


def test_cup_disable_dnf_round_trips() -> None:
    panel = mw.CupPanel(CupConfig(disable_dnf=True))
    assert panel.disable_dnf.isChecked() is True
    assert panel.to_config().disable_dnf is True


def test_stage_gap_round_trips() -> None:
    tab = mw.StageTab(StageConfig(show_gap=False, gap_label="(diff)"))
    assert tab.show_gap.isChecked() is False
    assert tab.gap_label.text() == "(diff)"
    config = tab.to_config()
    assert config.show_gap is False
    assert config.gap_label == "(diff)"


def test_cup_gaps_round_trip() -> None:
    panel = mw.CupPanel(
        CupConfig(
            show_gap=False,
            gap_label="(tot)",
            show_stage_gap=False,
            stage_gap_label="(st)",
        )
    )
    config = panel.to_config()
    assert config.show_gap is False
    assert config.gap_label == "(tot)"
    assert config.show_stage_gap is False
    assert config.stage_gap_label == "(st)"


def test_cup_stage_count_round_trips() -> None:
    panel = mw.CupPanel(CupConfig(show_stage_count=False, stage_count_label="(done)"))
    assert panel.show_stage_count.isChecked() is False
    assert panel.stage_count_label.text() == "(done)"
    config = panel.to_config()
    assert config.show_stage_count is False
    assert config.stage_count_label == "(done)"


def test_stage_race_info_round_trips() -> None:
    from app.models import RaceInfo

    info = RaceInfo(referee="Stage referee", weather="Sunny")
    tab = mw.StageTab(StageConfig(race_info=info))
    assert tab.race_info.referee.text() == "Stage referee"
    collected = tab.to_config().race_info
    assert collected.referee == "Stage referee"
    assert collected.weather == "Sunny"


def test_cup_race_info_round_trips() -> None:
    from app.models import RaceInfo

    info = RaceInfo(referee="Cup referee", organizer="UBT", sponsor="<b>ad</b>")
    panel = mw.CupPanel(CupConfig(race_info=info))
    assert panel.race_info.organizer.text() == "UBT"
    collected = panel.to_config().race_info
    assert collected.referee == "Cup referee"
    assert collected.sponsor == "<b>ad</b>"


def test_stage_file_fields_are_file_pickers() -> None:
    tab = mw.StageTab(StageConfig())
    assert isinstance(tab.absolute_file, mw.FilePicker)
    assert isinstance(tab.group_file, mw.FilePicker)


def test_cup_file_fields_are_file_pickers() -> None:
    panel = mw.CupPanel(CupConfig())
    assert isinstance(panel.absolute_file, mw.FilePicker)
    assert isinstance(panel.group_file, mw.FilePicker)


def test_a_section_from_a_hand_edited_file_opens_as_the_first() -> None:
    stage = StageConfig.from_dict({"section": 2**40})
    assert mw.StageTab(stage).to_config().section == 1


def test_cup_fields_survive_combined_rows() -> None:
    cup = CupConfig(
        name="Grand Cup",
        token="cup-tok",
        is_live=False,
        stage_label="GC",
        section=2,
        place_label="Pos",
        name_label="Rider",
        total_label="Sum",
        show_place=False,
        show_name=False,
    )
    result = mw.CupPanel(cup).to_config()
    assert result.name == "Grand Cup"
    assert result.token == "cup-tok"
    assert result.is_live is False
    assert result.stage_label == "GC"
    assert result.section == 2
    assert result.place_label == "Pos"
    assert result.name_label == "Rider"
    assert result.total_label == "Sum"
    assert result.show_place is False
    assert result.show_name is False


def test_file_picker_browse_sets_chosen_path(monkeypatch: pytest.MonkeyPatch) -> None:
    picker = mw.FilePicker()
    monkeypatch.setattr(
        mw.QFileDialog, "getSaveFileName", lambda *a, **k: ("chosen/out.html", "*.html")
    )
    picker._browse()
    assert picker.text() == "chosen/out.html"


def test_file_picker_browse_cancel_keeps_value(monkeypatch: pytest.MonkeyPatch) -> None:
    picker = mw.FilePicker("keep.html")
    monkeypatch.setattr(mw.QFileDialog, "getSaveFileName", lambda *a, **k: ("", ""))
    picker._browse()
    assert picker.text() == "keep.html"


def test_files_picked_inside_the_folder_go_along_with_its_copy(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The dialog answers with a whole path: kept so, the copy of the folder made for
    the next event would write over this event's protocols."""
    monkeypatch.chdir(tmp_path)
    outside = str(tmp_path.parent / "gr.html")
    kept = {
        str(tmp_path / "output/race/gr.html"): ("output/race/gr.html", "race/gr.html"),
        str(tmp_path / "gr.html"): ("gr.html", "../gr.html"),
        outside: (outside, outside),
    }
    window = mw.MainWindow()
    window.apply_config(AppConfig(output_dir="output", cup=CupConfig()))
    for picked, (template, protocol) in kept.items():
        for dialog in ("getSaveFileName", "getOpenFileName"):
            monkeypatch.setattr(mw.QFileDialog, dialog, lambda *a, p=picked: (p, ""))
        for picker in window.findChildren(mw.FilePicker):
            picker._browse()
        config = window.collect_config()
        assert config.template_file == template
        owners: list[StageConfig | CupConfig] = [*config.stages, config.cup]
        for owner in owners:
            assert (owner.absolute_file, owner.group_file) == (protocol, protocol)
        for written in (*_stage_paths(config, config.stages[0]), *_cup_paths(config)):
            assert Path(written).resolve() == Path(picked).resolve()


def test_the_file_dialog_opens_at_the_file_that_is_written(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    opened: list[Path] = []

    def cancelled(_parent: object, _title: str, start: str, _filter: str) -> tuple:
        opened.append(Path(start))
        return "", ""

    monkeypatch.setattr(mw.QFileDialog, "getSaveFileName", cancelled)
    window = mw.MainWindow()
    window.apply_config(AppConfig(output_dir="site", cup=CupConfig()))
    picker = window._cup.absolute_file
    picker._browse()
    picker.setText("gr.html")
    picker._browse()
    assert opened == [tmp_path, tmp_path / "site/gr.html"]


def test_log_to_file_checkbox_round_trips() -> None:
    window = mw.MainWindow()
    window.apply_config(AppConfig(log_to_file=True, cup=CupConfig()))
    assert window._log_to_file.isChecked()
    assert window.collect_config().log_to_file is True


def test_log_to_file_writes_only_when_checked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(mw, "LOG_DIR", str(tmp_path))
    window = mw.MainWindow()

    window._log_to_file.setChecked(False)
    window._append_log("hidden")
    assert list(tmp_path.glob("session_*.log")) == []

    window._log_to_file.setChecked(True)
    window._append_log("captured")
    logs = list(tmp_path.glob("session_*.log"))
    assert len(logs) == 1
    written = logs[0].read_text(encoding="utf-8")
    assert "captured" in written
    assert "hidden" not in written
    # both messages always reach the on-screen log, regardless of the checkbox
    assert "hidden" in window._log.toPlainText()
    assert "captured" in window._log.toPlainText()


def test_single_generate_button_replaces_the_pair() -> None:
    window = mw.MainWindow()
    labels = [b.text() for b in window.findChildren(QPushButton)]
    assert "Generate" in labels
    assert "Generate and publish" not in labels
    assert "Generate locally" not in labels


def test_main_window_has_main_cup_stages_tabs() -> None:
    window = mw.MainWindow()
    labels = [window._main_tabs.tabText(i) for i in range(window._main_tabs.count())]
    assert labels == ["Main", "Cup", "Stages"]


def test_login_to_strava_button_present() -> None:
    window = mw.MainWindow()
    labels = [b.text() for b in window.findChildren(QPushButton)]
    assert "Login to Strava" in labels


def test_manual_login_stores_and_persists_cookies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    window = mw.MainWindow()
    saved: list[tuple] = []
    monkeypatch.setattr(mw, "save_config", lambda *a, **k: saved.append(a))
    cookies = [{"name": "strava_remember_token", "value": "tok"}]
    window._on_login_done(cookies)
    assert window._strava_cookies == cookies
    assert window.collect_config().strava_cookies == cookies  # carried into the config
    assert saved  # persisted to disk
    assert "Logged in to Strava" in window._log.toPlainText()


def test_auto_refresh_toggle_starts_and_stops_timer() -> None:
    window = mw.MainWindow()
    window._auto_refresh.setChecked(False)  # known state (config may restore it on)
    window._interval.setValue(5)
    window._auto_refresh.setChecked(True)
    assert window._timer is not None
    assert window._timer.isActive()
    assert window._timer.interval() == 5000
    window._auto_refresh.setChecked(False)
    assert not window._timer.isActive()


def test_roster_token_field_has_clear_label() -> None:
    window = mw.MainWindow()
    field = window._globals["roster_token"]
    label = window._globals_layout.labelForField(field).text()
    assert label == "Registration list token"


def test_strava_links_checkbox_round_trips() -> None:
    window = mw.MainWindow()
    window.apply_config(AppConfig(show_strava_links=True, cup=CupConfig()))
    assert window._show_strava_links.isChecked()
    assert window.collect_config().show_strava_links is True


def test_template_field_is_an_open_file_picker() -> None:
    window = mw.MainWindow()
    assert isinstance(window._template_file, mw.FilePicker)
    assert window._template_file._existing is True


def test_open_file_picker_browse_reads_existing_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    picker = mw.FilePicker(existing=True)
    monkeypatch.setattr(
        mw.QFileDialog, "getOpenFileName", lambda *a, **k: ("tpl.html", "*.html")
    )
    monkeypatch.setattr(
        mw.QFileDialog, "getSaveFileName", lambda *a, **k: ("WRONG", "*.html")
    )
    picker._browse()
    assert picker.text() == "tpl.html"


def test_stage_file_paths_round_trip_through_config() -> None:
    tab = mw.StageTab(StageConfig(absolute_file="a.html", group_file="g.html"))
    config = tab.to_config()
    assert config.absolute_file == "a.html"
    assert config.group_file == "g.html"


def test_close_confirmed_saves_and_accepts(monkeypatch: pytest.MonkeyPatch) -> None:
    window = mw.MainWindow()
    monkeypatch.setattr(
        mw.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    saved: list[tuple] = []
    monkeypatch.setattr(mw, "save_config", lambda *a, **k: saved.append(a))
    event = QCloseEvent()
    event.ignore()
    window.closeEvent(event)
    assert saved
    assert event.isAccepted()


def test_close_declined_ignores_and_does_not_save(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    window = mw.MainWindow()
    monkeypatch.setattr(
        mw.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No
    )
    saved: list[tuple] = []
    monkeypatch.setattr(mw, "save_config", lambda *a, **k: saved.append(a))
    event = QCloseEvent()
    window.closeEvent(event)
    assert not saved
    assert not event.isAccepted()


def test_strava_statistics_controls_roundtrip() -> None:
    window = mw.MainWindow()
    window.apply_config(
        AppConfig(
            show_strava_statistics=True,
            strava_statistics_language="kk",
            stages=[StageConfig(name="A")],
            cup=CupConfig(),
        )
    )
    assert window._show_strava_statistics.isChecked() is True
    assert window._strava_stats_language.currentData() == "kk"
    collected = window.collect_config()
    assert collected.show_strava_statistics is True
    assert collected.strava_statistics_language == "kk"


def test_main_window_title_is_the_display_name() -> None:
    window = mw.MainWindow()
    assert window.windowTitle() == mw.APP_DISPLAY_NAME


def test_configure_app_identity_names_the_app_for_the_shell() -> None:
    from app.main import configure_app_identity

    before = (
        _app.applicationName(),
        _app.applicationDisplayName(),
        _app.desktopFileName(),
    )
    try:
        configure_app_identity(_app)
        assert _app.applicationName() == mw.APP_DISPLAY_NAME
        assert _app.applicationDisplayName() == mw.APP_DISPLAY_NAME
        assert _app.desktopFileName() == mw.APP_DESKTOP_NAME
    finally:
        _app.setApplicationName(before[0])
        _app.setApplicationDisplayName(before[1])
        _app.setDesktopFileName(before[2])


def test_display_name_is_not_the_artifact_name() -> None:
    # The regression this guards: the shell name fell back to the packaged
    # file name, so the dock read "StravaProtocolGenerator".
    assert mw.APP_DISPLAY_NAME != mw.APP_DESKTOP_NAME
    assert " " in mw.APP_DISPLAY_NAME


@pytest.mark.parametrize("fmt", list(ProtocolFormat))
def test_protocol_format_round_trips_through_the_window(fmt) -> None:
    window = mw.MainWindow()
    window.apply_config(AppConfig(protocol_format=fmt))
    assert window._protocol_format.currentText() == fmt.value
    collected = window.collect_config()
    assert collected.protocol_format is fmt
    assert (
        collected.to_dict()["protocol_format"] == fmt.value
    )  # Generate saves this first


def test_an_old_config_without_a_format_still_saves_from_the_window(tmp_path) -> None:
    # The Generate button saves the window's config before running; a format read back
    # from the combo as a plain str made that save raise, so the button did nothing.
    window = mw.MainWindow()
    window.apply_config(AppConfig.from_dict({"site_url": "https://s.test"}))
    collected = window.collect_config()
    assert collected.protocol_format is ProtocolFormat.BOTH
    mw.save_config(collected, str(tmp_path), str(tmp_path / "history"))


@pytest.mark.parametrize("fmt", list(ProtocolFormat))
def test_a_chosen_protocol_format_survives_closing_and_reopening(tmp_path, fmt) -> None:
    # Closing saves the window's config; the next launch loads it from disk.
    window = mw.MainWindow()
    window._protocol_format.setCurrentText(fmt.value)
    current, _ = mw.save_config(
        window.collect_config(), str(tmp_path), str(tmp_path / "h")
    )
    reopened = mw.MainWindow()
    reopened.apply_config(mw.load_config(current))
    assert reopened._protocol_format.currentText() == fmt.value
    assert reopened.collect_config().protocol_format is fmt
