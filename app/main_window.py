"""PySide6 desktop UI: edit the config, add/remove stage tabs, generate, and publish.

Coverage-omitted -- it wires the tested core (config/backup/pipeline/site_api/selenium)
to widgets and a background worker, and cannot run without a display or a browser. The
window loads the saved config on start and saves it (plus a versioned backup) on every
explicit save and on close; each generation archives the raw scraped data for replay.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QDate, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCalendarWidget,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.applink import AppLinkResolver, CachingLinkResolver
from app.backup import (
    CONFIG_NAME,
    FileSegmentStorage,
    load_config,
    load_link_cache,
    save_config,
    save_link_cache,
    save_raw_data,
)
from app.config import (
    FIRST_SECTION,
    LAST_SECTION,
    AppConfig,
    CupConfig,
    DateRange,
    FilterType,
    Gender,
    HttpAction,
    ProtocolFormat,
    SegmentConfig,
    StageConfig,
)
from app.leaderboard_api import StravaAuthError, StravaLeaderboard
from app.models import RaceInfo
from app.paths import app_path, base_dir, portable_path
from app.pipeline import GenerationResult, generate
from app.scoring import CupRule, StageRule
from app.selenium_driver import SeleniumBrowser
from app.site_api import SiteApiClient

DATA_DIR = str(app_path("data"))
HISTORY_DIR = str(app_path("temp"))
LOG_DIR = str(app_path("logs"))
ICON_PATH = str(Path(__file__).parent / "app.ico")
# How the app calls itself to the user and to the OS shell. The macOS dock and
# task switcher read this from the frozen bundle's Info.plist (see the build
# workflow), never from the window title - the two are kept in step by hand.
APP_DISPLAY_NAME = "Strava Protocol Generator"
# Basename of the freedesktop .desktop entry; on Linux it becomes the window's
# WM_CLASS, which is what the taskbar labels the window with.
APP_DESKTOP_NAME = "strava-protocol-generator"
_CONFIG_PATH = str(app_path("data", CONFIG_NAME))
_ACTIONS = [a.value for a in HttpAction]
_STAGE_RULES = [r.value for r in StageRule]
_CUP_RULES = [r.value for r in CupRule]
_DATE_RANGES = [d.value for d in DateRange]
_GENDERS = [g.value for g in Gender]
_FILTER_TYPES = [f.value for f in FilterType]


def _section_box(number: int) -> QSpinBox:
    """The number of the event's protocol section on the site to publish into."""
    box = QSpinBox()
    box.setRange(FIRST_SECTION, LAST_SECTION)
    box.setValue(number)
    box.setToolTip(
        "The protocol section on the event's page on the site: 1 is the event's own;"
        " the organizer adds the others there and shows their numbers"
    )
    return box


def _combo(values: list[str], current: str) -> QComboBox:
    box = QComboBox()
    box.addItems(values)
    box.setCurrentText(current)
    return box


def _form_layout(
    parent: QWidget | None = None, *, compact: bool = False
) -> QFormLayout:
    """A form whose fields grow to fill the width, so values are not cramped.

    ``compact`` tightens the row spacing and margins so a long stage form takes up
    less vertical space (the stages tab is what drives the window height).
    """
    form = QFormLayout(parent) if parent is not None else QFormLayout()
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    if compact:
        form.setContentsMargins(0, 0, 0, 0)
        form.setVerticalSpacing(3)
    return form


def _field_with_checkbox(field: QWidget, *checkboxes: QCheckBox) -> QHBoxLayout:
    """Pack a field and one or more trailing checkboxes onto one form row."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(field, stretch=1)
    for checkbox in checkboxes:
        row.addWidget(checkbox)
    return row


def _checkbox_row(*checkboxes: QCheckBox) -> QHBoxLayout:
    """Put several checkboxes on one left-aligned form row."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    for checkbox in checkboxes:
        row.addWidget(checkbox)
    row.addStretch(1)
    return row


def _label_and_value(label_field: QWidget, value_field: QWidget) -> QHBoxLayout:
    """A caption editor and its value editor side by side on one form row."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(label_field, stretch=1)
    row.addWidget(value_field, stretch=2)
    return row


def _html_field(text: str) -> QPlainTextEdit:
    """A one-line-tall editor for an inline HTML snippet (sponsor / bottom text)."""
    edit = QPlainTextEdit(text)
    edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    edit.setFixedHeight(edit.fontMetrics().height() + 14)
    return edit


_SEGMENT_HEADERS = ("id", "date range", "gender", "filter")


class SegmentRow:
    """Holds one segment's editor widgets and builds its config (not a widget itself).

    The widgets are laid out by ``SegmentList`` in a shared grid so the column headers
    line up with them; this class only owns the controls and reads them back.
    """

    def __init__(self, segment: SegmentConfig) -> None:
        self.segment_id = QLineEdit(segment.segment_id)
        self.segment_id.setPlaceholderText("segment id")
        self.date_range = _combo(_DATE_RANGES, segment.date_range.value)
        self.gender = _combo(_GENDERS, segment.gender.value)
        self.filter_type = _combo(_FILTER_TYPES, segment.filter_type.value)
        self.remove = QToolButton()
        self.remove.setText("x")

    def cells(self) -> list[QWidget]:
        """The row's widgets in column order (id, date_range, gender, filter, x)."""
        return [
            self.segment_id,
            self.date_range,
            self.gender,
            self.filter_type,
            self.remove,
        ]

    def to_config(self) -> SegmentConfig:
        return SegmentConfig(
            segment_id=self.segment_id.text().split()[0]
            if self.segment_id.text().split()
            else "",
            date_range=DateRange(self.date_range.currentText()),
            gender=Gender(self.gender.currentText()),
            filter_type=FilterType(self.filter_type.currentText()),
        )


class SegmentList(QWidget):
    """A stage's segments as a growable grid of ``SegmentRow`` editors under headers."""

    def __init__(self, segments: list[SegmentConfig]) -> None:
        super().__init__()
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(0, 1)  # the id column takes the spare width
        self._headers = [QLabel(name) for name in _SEGMENT_HEADERS]
        self._add_button = QPushButton("Add segment")
        self._add_button.clicked.connect(lambda: self.add_segment())
        self.rows: list[SegmentRow] = []
        for segment in segments or [SegmentConfig()]:
            self.rows.append(self._connect(SegmentRow(segment)))
        self._rebuild()

    def _connect(self, row: SegmentRow) -> SegmentRow:
        row.remove.clicked.connect(lambda: self._remove(row))
        return row

    def add_segment(self, segment: SegmentConfig | None = None) -> SegmentRow:
        row = self._connect(SegmentRow(segment or SegmentConfig()))
        self.rows.append(row)
        self._rebuild()
        return row

    def _remove(self, row: SegmentRow) -> None:
        if len(self.rows) <= 1:
            return  # always keep at least one segment row
        self.rows.remove(row)
        self._rebuild()

    def _rebuild(self) -> None:
        """Re-lay the header and every row in one grid so the columns line up."""
        while (item := self._grid.takeAt(0)) is not None:
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
        for col, label in enumerate(self._headers):
            self._grid.addWidget(label, 0, col)
        for r, row in enumerate(self.rows, start=1):
            for col, cell in enumerate(row.cells()):
                self._grid.addWidget(cell, r, col)
        self._grid.addWidget(
            self._add_button, len(self.rows) + 1, 0, 1, len(_SEGMENT_HEADERS) + 1
        )

    def to_config(self) -> list[SegmentConfig]:
        segments = [r.to_config() for r in self.rows]
        return segments or [SegmentConfig()]


class DateField(QWidget):
    """An ISO date entry: a free-text field with a calendar popup for convenience.

    Typing is primary, so any string is kept verbatim -- an empty open bound, a partial
    date, or a full ``YYYY-MM-DD`` all survive losing focus (a plain ``QDateEdit`` reset
    text it could not parse section-by-section). The calendar button just fills the
    field with a chosen date.
    """

    _ISO = "yyyy-MM-dd"

    def __init__(self, iso: str = "") -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit(iso)
        self.edit.setPlaceholderText("YYYY-MM-DD")
        button = QToolButton()
        button.setArrowType(Qt.ArrowType.DownArrow)
        button.clicked.connect(self._open_calendar)
        row.addWidget(self.edit, stretch=1)
        row.addWidget(button)

    def set_iso(self, iso: str) -> None:
        self.edit.setText(iso)

    def iso(self) -> str:
        return self.edit.text().strip()

    def _open_calendar(self) -> None:
        calendar = QCalendarWidget()
        calendar.setWindowFlags(Qt.WindowType.Popup)
        current = QDate.fromString(self.iso(), self._ISO)
        if current.isValid():
            calendar.setSelectedDate(current)
        calendar.clicked.connect(self._apply_date)
        calendar.clicked.connect(calendar.close)
        calendar.move(self.edit.mapToGlobal(self.edit.rect().bottomLeft()))
        calendar.show()
        self._calendar = calendar

    def _apply_date(self, chosen: QDate) -> None:
        self.edit.setText(chosen.toString(self._ISO))


class FilePicker(QWidget):
    """A line edit paired with a Browse button that opens a file chooser.

    Exposes ``text``/``setText`` so it drops in wherever a ``QLineEdit`` held a path.
    ``existing`` chooses an existing file to read (e.g. a template) rather than a save
    target; ``folder`` is where a relative path is looked for.
    """

    def __init__(
        self,
        value: str = "",
        *,
        existing: bool = False,
        folder: Callable[[], Path] = base_dir,
    ) -> None:
        super().__init__()
        self._existing = existing
        self._folder = folder
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit(value)
        button = QPushButton("Browse")
        button.clicked.connect(self._browse)
        row.addWidget(self.edit, stretch=1)
        row.addWidget(button)

    def text(self) -> str:
        return self.edit.text()

    def setText(self, value: str) -> None:  # noqa: N802 - mirrors QLineEdit
        self.edit.setText(value)

    def _browse(self) -> None:
        dialog = (
            QFileDialog.getOpenFileName
            if self._existing
            else QFileDialog.getSaveFileName
        )
        folder, kept = self._folder(), self.edit.text()
        start = folder / kept if kept else base_dir()
        path, _ = dialog(self, "Pick file", str(start), "*.html")
        if path:
            self.edit.setText(portable_path(path, folder))


class _LoginWorker(QThread):
    """Opens a real browser and waits for the user to sign in to Strava by hand."""

    done = Signal(object)  # captured cookies
    failed = Signal(str)

    def run(self) -> None:
        browser = None
        try:
            browser = SeleniumBrowser(diagnostics_dir=LOG_DIR)
            self.done.emit(browser.wait_for_manual_login())
        except Exception as exc:  # report any failure back to the UI log
            self.failed.emit(str(exc))
        finally:
            if browser is not None:
                browser.quit()


class _GenerateWorker(QThread):
    """Runs one generation off the UI thread so scraping does not freeze the window."""

    done = Signal(object)
    failed = Signal(str)
    request_logged = Signal(str)

    def __init__(self, config: AppConfig, reload_links: bool = False) -> None:
        super().__init__()
        self._config = config
        self._storage = FileSegmentStorage(DATA_DIR, HISTORY_DIR)
        self._reload_links = reload_links
        self._links = CachingLinkResolver(
            AppLinkResolver(on_request=self._log_request), load_link_cache(DATA_DIR)
        )

    def _log_request(self, url: str) -> None:
        self.request_logged.emit(f"GET {url}")

    def run(self) -> None:
        try:
            client = SiteApiClient(self._config.site_url)
            result = self._generate_authenticated(client)
            save_raw_data(result.raw_snapshot, DATA_DIR, HISTORY_DIR)
            save_link_cache(DATA_DIR, self._links.cache)
            self.done.emit(result)
        except Exception as exc:  # report any failure back to the UI log
            self.failed.emit(str(exc))

    def _generate_authenticated(self, client: SiteApiClient) -> GenerationResult:
        """Read the leaderboards over the saved session; frozen stages skip Strava.

        Each protocol's own action (Nothing/Upload/Delete) decides what reaches the
        site, so generation always runs the publish path. A stage that needs scraping
        without a valid session fails with a clear "log in" message rather than trying
        to automate the (reCAPTCHA-guarded) sign-in.
        """
        leaderboard = StravaLeaderboard(
            self._config.strava_cookies, on_request=self._log_request
        )
        try:
            return generate(
                self._config,
                leaderboard,
                client,
                publish=True,
                storage=self._storage,
                link_resolver=self._links,
                reload_links=self._reload_links,
            )
        except StravaAuthError as exc:
            raise RuntimeError(
                "Strava session is missing or expired -- click 'Login to Strava'."
            ) from exc


class StageTab(QWidget):
    """Editor for one stage's segments, rule, window, columns, and publishing."""

    def __init__(
        self, stage: StageConfig, folder: Callable[[], Path] = base_dir
    ) -> None:
        super().__init__()
        self.name = QLineEdit(stage.name)
        self.segments = SegmentList(stage.segments)
        self.rule = _combo(_STAGE_RULES, stage.rule.value)
        self.date_from = DateField(stage.date_from)
        self.date_to = DateField(stage.date_to)
        self.token = QLineEdit(stage.token)
        self.is_live = QCheckBox("Live broadcast")
        self.is_live.setChecked(stage.is_live)
        self.freeze_strava_data = QCheckBox("Freeze Strava data")
        self.freeze_strava_data.setChecked(stage.freeze_strava_data)
        self.stage_label = QLineEdit(stage.stage_label)
        self.section = _section_box(stage.section)
        self.absolute_action = _combo(_ACTIONS, stage.absolute_action.value)
        self.group_action = _combo(_ACTIONS, stage.group_action.value)
        self.absolute_file = FilePicker(stage.absolute_file, folder=folder)
        self.group_file = FilePicker(stage.group_file, folder=folder)
        self.race_date = QLineEdit(stage.race_info.date)
        self.race_place = QLineEdit(stage.race_info.place)
        self.weather_label = QLineEdit(stage.race_info.weather_label)
        self.weather = QLineEdit(stage.race_info.weather)
        self.cup_column_label = QLineEdit(stage.cup_column_label)
        self.group_label = QLineEdit(stage.group_label)
        self.show_group = QCheckBox("Show in absolute")
        self.show_group.setChecked(stage.show_group)
        self.place_label = QLineEdit(stage.place_label)
        self.name_label = QLineEdit(stage.name_label)
        self.result_label = QLineEdit(stage.result_label)
        self.show_place = QCheckBox("Show place")
        self.show_place.setChecked(stage.show_place)
        self.disable_dnf = QCheckBox("Disable DNF")
        self.disable_dnf.setChecked(stage.disable_dnf)
        self.show_name = QCheckBox("Show name")
        self.show_name.setChecked(stage.show_name)
        self.year_label = QLineEdit(stage.year_label)
        self.show_year = QCheckBox("Show")
        self.show_year.setChecked(stage.show_year)
        self.team_label = QLineEdit(stage.team_label)
        self.show_team = QCheckBox("Show")
        self.show_team.setChecked(stage.show_team)
        self.city_label = QLineEdit(stage.city_label)
        self.show_city = QCheckBox("Show")
        self.show_city.setChecked(stage.show_city)
        self.gap_label = QLineEdit(stage.gap_label)
        self.show_gap = QCheckBox("Show")
        self.show_gap.setChecked(stage.show_gap)
        self.unregistered_group_name = QLineEdit(stage.unregistered_group_name)
        self.show_unregistered = QCheckBox("Show")
        self.show_unregistered.setChecked(stage.show_unregistered)

        # One column, so the wide fields (segments, files) have the full width.
        # Tight spacing keeps the (long) stage form from stretching the window.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        outer.setSpacing(3)
        self._form = _form_layout(compact=True)
        outer.addLayout(self._form)
        self.race_info = RaceInfoPanel(stage.race_info)
        outer.addWidget(self.race_info)
        outer.addStretch(1)

        self._form.addRow("Stage name", self.name)
        self._form.addRow("Segments", self.segments)
        self._form.addRow("Feed to cup", self.rule)
        self._form.addRow("Date from (including)", self.date_from)
        self._form.addRow("Date to (including)", self.date_to)
        self._form.addRow("Broadcast token (to Site URL)", self.token)
        self._form.addRow("", _checkbox_row(self.is_live, self.freeze_strava_data))
        self._form.addRow("Stage label", self.stage_label)
        self._form.addRow("Protocol section", self.section)
        self._form.addRow("Absolute protocol", self.absolute_action)
        self._form.addRow("Group protocol", self.group_action)
        self._form.addRow("Absolute file", self.absolute_file)
        self._form.addRow("Group file", self.group_file)
        self._form.addRow("Date", self.race_date)
        self._form.addRow("Place", self.race_place)
        self._form.addRow("Weather", _label_and_value(self.weather_label, self.weather))
        self._form.addRow("Cup column label", self.cup_column_label)
        self._form.addRow(
            "Group label", _field_with_checkbox(self.group_label, self.show_group)
        )
        self._form.addRow(
            "Place label",
            _field_with_checkbox(self.place_label, self.show_place, self.disable_dnf),
        )
        self._form.addRow(
            "Name label", _field_with_checkbox(self.name_label, self.show_name)
        )
        self._form.addRow(
            "Year label", _field_with_checkbox(self.year_label, self.show_year)
        )
        self._form.addRow(
            "Team label", _field_with_checkbox(self.team_label, self.show_team)
        )
        self._form.addRow(
            "City label", _field_with_checkbox(self.city_label, self.show_city)
        )
        self._form.addRow("Result label", self.result_label)
        self._form.addRow(
            "Gap label", _field_with_checkbox(self.gap_label, self.show_gap)
        )
        self._form.addRow(
            "Unregistered group",
            _field_with_checkbox(self.unregistered_group_name, self.show_unregistered),
        )

    def field_label(self, widget: QWidget) -> str:
        """Return the text of the form label paired with ``widget`` (for tests/UX)."""
        label = self._form.labelForField(widget)
        return label.text() if label is not None else ""

    def to_config(self) -> StageConfig:
        return StageConfig(
            name=self.name.text(),
            segments=self.segments.to_config(),
            rule=StageRule(self.rule.currentText()),
            date_from=self.date_from.iso(),
            date_to=self.date_to.iso(),
            freeze_strava_data=self.freeze_strava_data.isChecked(),
            token=self.token.text().strip(),
            is_live=self.is_live.isChecked(),
            stage_label=self.stage_label.text(),
            section=self.section.value(),
            absolute_action=HttpAction(self.absolute_action.currentText()),
            group_action=HttpAction(self.group_action.currentText()),
            absolute_file=self.absolute_file.text().strip(),
            group_file=self.group_file.text().strip(),
            cup_column_label=self.cup_column_label.text(),
            group_label=self.group_label.text(),
            show_group=self.show_group.isChecked(),
            place_label=self.place_label.text(),
            name_label=self.name_label.text(),
            result_label=self.result_label.text(),
            show_year=self.show_year.isChecked(),
            year_label=self.year_label.text(),
            show_team=self.show_team.isChecked(),
            team_label=self.team_label.text(),
            show_city=self.show_city.isChecked(),
            city_label=self.city_label.text(),
            show_gap=self.show_gap.isChecked(),
            gap_label=self.gap_label.text(),
            show_place=self.show_place.isChecked(),
            show_name=self.show_name.isChecked(),
            disable_dnf=self.disable_dnf.isChecked(),
            unregistered_group_name=self.unregistered_group_name.text(),
            show_unregistered=self.show_unregistered.isChecked(),
            race_info=self.race_info.apply(
                RaceInfo(
                    date=self.race_date.text(),
                    place=self.race_place.text(),
                    weather_label=self.weather_label.text(),
                    weather=self.weather.text(),
                )
            ),
        )


class CupPanel(QWidget):
    """Editor for the overall cup: rule, token, columns, files, and publishing."""

    def __init__(self, cup: CupConfig, folder: Callable[[], Path] = base_dir) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        form = _form_layout()
        outer.addLayout(form)
        self.name = QLineEdit(cup.name)
        self.rule = _combo(_CUP_RULES, cup.cup_rule.value)
        self.token = QLineEdit(cup.token)
        self.is_live = QCheckBox("Live broadcast")
        self.is_live.setChecked(cup.is_live)
        self.stage_label = QLineEdit(cup.stage_label)
        self.section = _section_box(cup.section)
        self.absolute_action = _combo(_ACTIONS, cup.absolute_action.value)
        self.group_action = _combo(_ACTIONS, cup.group_action.value)
        self.absolute_file = FilePicker(cup.absolute_file, folder=folder)
        self.group_file = FilePicker(cup.group_file, folder=folder)
        self.race_date = QLineEdit(cup.race_info.date)
        self.race_place = QLineEdit(cup.race_info.place)
        self.weather_label = QLineEdit(cup.race_info.weather_label)
        self.weather = QLineEdit(cup.race_info.weather)
        self.group_label = QLineEdit(cup.group_label)
        self.show_group = QCheckBox("Show in absolute")
        self.show_group.setChecked(cup.show_group)
        self.place_label = QLineEdit(cup.place_label)
        self.name_label = QLineEdit(cup.name_label)
        self.total_label = QLineEdit(cup.total_label)
        self.show_place = QCheckBox("Show place")
        self.show_place.setChecked(cup.show_place)
        self.disable_dnf = QCheckBox("Disable DNF")
        self.disable_dnf.setChecked(cup.disable_dnf)
        self.show_name = QCheckBox("Show name")
        self.show_name.setChecked(cup.show_name)
        self.year_label = QLineEdit(cup.year_label)
        self.show_year = QCheckBox("Show")
        self.show_year.setChecked(cup.show_year)
        self.team_label = QLineEdit(cup.team_label)
        self.show_team = QCheckBox("Show")
        self.show_team.setChecked(cup.show_team)
        self.city_label = QLineEdit(cup.city_label)
        self.show_city = QCheckBox("Show")
        self.show_city.setChecked(cup.show_city)
        self.gap_label = QLineEdit(cup.gap_label)
        self.show_gap = QCheckBox("Show")
        self.show_gap.setChecked(cup.show_gap)
        self.stage_gap_label = QLineEdit(cup.stage_gap_label)
        self.show_stage_gap = QCheckBox("Show")
        self.show_stage_gap.setChecked(cup.show_stage_gap)
        self.stage_count_label = QLineEdit(cup.stage_count_label)
        self.show_stage_count = QCheckBox("Show")
        self.show_stage_count.setChecked(cup.show_stage_count)
        self.unregistered_group_name = QLineEdit(cup.unregistered_group_name)
        self.show_unregistered = QCheckBox("Show")
        self.show_unregistered.setChecked(cup.show_unregistered)

        form.addRow("Cup name", self.name)
        form.addRow("Combine rule", self.rule)
        form.addRow("Overall token", _field_with_checkbox(self.token, self.is_live))
        form.addRow("Stage label", self.stage_label)
        form.addRow("Protocol section", self.section)
        form.addRow("Absolute protocol", self.absolute_action)
        form.addRow("Group protocol", self.group_action)
        form.addRow("Absolute file", self.absolute_file)
        form.addRow("Group file", self.group_file)
        form.addRow("Date", self.race_date)
        form.addRow("Place", self.race_place)
        form.addRow("Weather", _label_and_value(self.weather_label, self.weather))
        form.addRow(
            "Group label", _field_with_checkbox(self.group_label, self.show_group)
        )
        form.addRow(
            "Place label",
            _field_with_checkbox(self.place_label, self.show_place, self.disable_dnf),
        )
        form.addRow("Name label", _field_with_checkbox(self.name_label, self.show_name))
        form.addRow("Year label", _field_with_checkbox(self.year_label, self.show_year))
        form.addRow("Team label", _field_with_checkbox(self.team_label, self.show_team))
        form.addRow("City label", _field_with_checkbox(self.city_label, self.show_city))
        form.addRow("Total label", self.total_label)
        form.addRow(
            "Total gap label", _field_with_checkbox(self.gap_label, self.show_gap)
        )
        form.addRow(
            "Stage gap label",
            _field_with_checkbox(self.stage_gap_label, self.show_stage_gap),
        )
        form.addRow(
            "Stage count label",
            _field_with_checkbox(self.stage_count_label, self.show_stage_count),
        )
        form.addRow(
            "Unregistered group",
            _field_with_checkbox(self.unregistered_group_name, self.show_unregistered),
        )
        self.race_info = RaceInfoPanel(cup.race_info)
        outer.addWidget(self.race_info)

    def to_config(self) -> CupConfig:
        return CupConfig(
            name=self.name.text(),
            cup_rule=CupRule(self.rule.currentText()),
            token=self.token.text().strip(),
            is_live=self.is_live.isChecked(),
            stage_label=self.stage_label.text(),
            section=self.section.value(),
            absolute_action=HttpAction(self.absolute_action.currentText()),
            group_action=HttpAction(self.group_action.currentText()),
            absolute_file=self.absolute_file.text().strip(),
            group_file=self.group_file.text().strip(),
            group_label=self.group_label.text(),
            show_group=self.show_group.isChecked(),
            place_label=self.place_label.text(),
            name_label=self.name_label.text(),
            total_label=self.total_label.text(),
            show_place=self.show_place.isChecked(),
            show_name=self.show_name.isChecked(),
            disable_dnf=self.disable_dnf.isChecked(),
            show_year=self.show_year.isChecked(),
            year_label=self.year_label.text(),
            show_team=self.show_team.isChecked(),
            team_label=self.team_label.text(),
            show_city=self.show_city.isChecked(),
            city_label=self.city_label.text(),
            show_gap=self.show_gap.isChecked(),
            gap_label=self.gap_label.text(),
            show_stage_gap=self.show_stage_gap.isChecked(),
            stage_gap_label=self.stage_gap_label.text(),
            show_stage_count=self.show_stage_count.isChecked(),
            stage_count_label=self.stage_count_label.text(),
            unregistered_group_name=self.unregistered_group_name.text(),
            show_unregistered=self.show_unregistered.isChecked(),
            race_info=self.race_info.apply(
                RaceInfo(
                    date=self.race_date.text(),
                    place=self.race_place.text(),
                    weather_label=self.weather_label.text(),
                    weather=self.weather.text(),
                )
            ),
        )


class RaceInfoPanel(QWidget):
    """Editor for the race footer/track info (date/place/weather live in the tab form).

    ``apply`` writes the panel's fields onto a ``RaceInfo`` so the enclosing tab can
    merge them with the date/place/weather it hosts in its own form.
    """

    def __init__(self, info: RaceInfo) -> None:
        super().__init__()
        form = _form_layout(self, compact=True)
        self.track_label = QLineEdit(info.track_label)
        self.track_conditions = QLineEdit(info.track_conditions)
        self.referee_label = QLineEdit(info.referee_label)
        self.referee = QLineEdit(info.referee)
        self.secretary_label = QLineEdit(info.secretary_label)
        self.secretary = QLineEdit(info.secretary)
        self.organizer_label = QLineEdit(info.organizer_label)
        self.organizer = QLineEdit(info.organizer)
        self.sponsor = _html_field(info.sponsor)
        self.bottom_text = _html_field(info.bottom_text)

        # Each caption editor sits on one row next to its value; an empty value simply
        # does not appear in the protocol (app.html_render), so a blank field is fine.
        form.addRow("Track", _label_and_value(self.track_label, self.track_conditions))
        form.addRow("Referee", _label_and_value(self.referee_label, self.referee))
        form.addRow("Secretary", _label_and_value(self.secretary_label, self.secretary))
        form.addRow("Organizer", _label_and_value(self.organizer_label, self.organizer))
        form.addRow("Sponsor (HTML)", self.sponsor)
        form.addRow("Bottom text (HTML)", self.bottom_text)

    def apply(self, info: RaceInfo) -> RaceInfo:
        """Copy the panel's fields onto ``info`` (keeping its date/place/weather)."""
        info.track_label = self.track_label.text()
        info.track_conditions = self.track_conditions.text()
        info.referee_label = self.referee_label.text()
        info.referee = self.referee.text()
        info.secretary_label = self.secretary_label.text()
        info.secretary = self.secretary.text()
        info.organizer_label = self.organizer_label.text()
        info.organizer = self.organizer.text()
        info.sponsor = self.sponsor.toPlainText()
        info.bottom_text = self.bottom_text.toPlainText()
        return info


class MainWindow(QMainWindow):
    """Main window: global settings, a tab per stage, the cup panel, and actions."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.setWindowIcon(QIcon(ICON_PATH))
        self._worker: _GenerateWorker | None = None
        self._login_worker: _LoginWorker | None = None
        self._timer: QTimer | None = None
        self._strava_cookies: list[dict[str, Any]] = []
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        self._main_tabs = QTabWidget()
        root.addWidget(self._main_tabs)

        # Main tab: global settings, the shared action buttons, and the log.
        main_tab = QWidget()
        main_layout = QVBoxLayout(main_tab)
        self._globals = self._build_globals()
        main_layout.addLayout(self._globals_layout)
        main_layout.addLayout(self._build_action_buttons())
        self._log_to_file = QCheckBox("Log to file")
        main_layout.addWidget(self._log_to_file)
        self._log_file: Path | None = None
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        main_layout.addWidget(self._log, stretch=1)
        self._main_tabs.addTab(main_tab, "Main")

        # Cup tab: the overall-cup protocol settings.
        cup_tab = QWidget()
        self._cup_layout = QVBoxLayout(cup_tab)
        self._cup = CupPanel(CupConfig(), self._output_folder)
        self._cup_layout.addWidget(self._cup)
        self._cup_layout.addStretch(1)
        self._main_tabs.addTab(cup_tab, "Cup")

        # Stages tab: a sub-tab per stage plus the add/delete controls.
        stages_tab = QWidget()
        stages_layout = QVBoxLayout(stages_tab)
        self._tabs = QTabWidget()
        stages_layout.addWidget(self._tabs, stretch=1)
        stages_layout.addLayout(self._build_stage_buttons())
        self._main_tabs.addTab(stages_tab, "Stages")

        self.apply_config(load_config(_CONFIG_PATH))

    # -- construction helpers ------------------------------------------------

    def _build_globals(self) -> dict[str, QLineEdit]:
        self._globals_layout = _form_layout()
        widgets: dict[str, QLineEdit] = {
            "site_url": QLineEdit(),
            "roster_token": QLineEdit(),
            "output_dir": QLineEdit(),
        }
        self._template_file = FilePicker(existing=True)
        self._decimals = QSpinBox()
        self._decimals.setRange(0, 4)
        self._show_strava_links = QCheckBox("Add Strava links")
        self._show_strava_statistics = QCheckBox("Add Strava statistics")
        self._strava_stats_language = QComboBox()
        for label, code in (("Russian", "ru"), ("Kazakh", "kk"), ("English", "en")):
            self._strava_stats_language.addItem(label, code)
        strava_row = QHBoxLayout()
        strava_row.addWidget(self._show_strava_links)
        strava_row.addWidget(self._show_strava_statistics)
        strava_row.addWidget(QLabel("Statistics language"))
        strava_row.addWidget(self._strava_stats_language)
        strava_row.addStretch(1)
        self._protocol_format = QComboBox()
        # Read back by its text, like the action combos: Qt hands item data back as a
        # plain str, which is not a ProtocolFormat.
        self._protocol_format.addItems([fmt.value for fmt in ProtocolFormat])
        self._globals_layout.addRow("Site URL", widgets["site_url"])
        self._globals_layout.addRow("Registration list token", widgets["roster_token"])
        self._globals_layout.addRow("Decimals", self._decimals)
        self._globals_layout.addRow("", strava_row)
        self._globals_layout.addRow(
            "Send protocols to the site as", self._protocol_format
        )
        self._globals_layout.addRow("Template file", self._template_file)
        self._globals_layout.addRow("Output dir", widgets["output_dir"])
        return widgets

    def _build_stage_buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        add_left = QPushButton("Add stage left")
        add_left.clicked.connect(lambda: self._add_stage_copy(0))
        add_right = QPushButton("Add stage right")
        add_right.clicked.connect(lambda: self._add_stage_copy(1))
        remove = QPushButton("Delete stage")
        remove.clicked.connect(self._on_delete_stage)
        row.addWidget(add_left)
        row.addWidget(add_right)
        row.addWidget(remove)
        row.addStretch(1)
        return row

    def _build_action_buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        generate_btn = QPushButton("Generate")
        generate_btn.clicked.connect(lambda: self._on_generate())
        self._auto_refresh = QCheckBox("Auto-refresh")
        self._auto_refresh.toggled.connect(self._on_refresh_toggled)
        self._interval = QSpinBox()
        self._interval.setRange(1, 3600)
        self._interval.setValue(30)
        save_btn = QPushButton("Save config")
        save_btn.clicked.connect(self._on_save)
        login_btn = QPushButton("Login to Strava")
        login_btn.clicked.connect(self._on_login)
        reload_btn = QPushButton("Reload athletes ids")
        reload_btn.clicked.connect(lambda: self._on_generate(reload_links=True))
        # Order: generate, auto-refresh, save, login, reload athlete ids.
        row.addWidget(generate_btn)
        row.addWidget(self._auto_refresh)
        row.addWidget(QLabel("Interval (sec):"))
        row.addWidget(self._interval)
        row.addWidget(save_btn)
        row.addWidget(login_btn)
        row.addWidget(reload_btn)
        row.addStretch(1)
        return row

    # -- config <-> widgets --------------------------------------------------

    def collect_config(self) -> AppConfig:
        stages = [self._tabs.widget(i).to_config() for i in range(self._tabs.count())]
        return AppConfig(
            site_url=self._globals["site_url"].text().strip(),
            strava_cookies=self._strava_cookies,
            roster_token=self._globals["roster_token"].text().strip(),
            decimals=self._decimals.value(),
            show_strava_links=self._show_strava_links.isChecked(),
            show_strava_statistics=self._show_strava_statistics.isChecked(),
            strava_statistics_language=self._strava_stats_language.currentData()
            or "ru",
            log_to_file=self._log_to_file.isChecked(),
            auto_refresh=self._auto_refresh.isChecked(),
            refresh_interval=self._interval.value(),
            template_file=self._template_file.text().strip(),
            output_dir=self._globals["output_dir"].text().strip() or "output",
            protocol_format=ProtocolFormat(self._protocol_format.currentText()),
            stages=stages or [StageConfig()],
            cup=self._cup.to_config(),
        )

    def _output_folder(self) -> Path:
        """Where a protocol file named by a relative path is written."""
        return app_path(self.collect_config().output_dir)

    def apply_config(self, config: AppConfig) -> None:
        self._strava_cookies = config.strava_cookies
        self._globals["site_url"].setText(config.site_url)
        self._globals["roster_token"].setText(config.roster_token)
        self._decimals.setValue(config.decimals)
        self._show_strava_links.setChecked(config.show_strava_links)
        self._show_strava_statistics.setChecked(config.show_strava_statistics)
        self._protocol_format.setCurrentText(
            ProtocolFormat(config.protocol_format).value
        )
        lang_index = self._strava_stats_language.findData(
            config.strava_statistics_language
        )
        self._strava_stats_language.setCurrentIndex(
            lang_index if lang_index >= 0 else 0
        )
        self._log_to_file.setChecked(config.log_to_file)
        self._interval.setValue(config.refresh_interval)
        self._auto_refresh.setChecked(config.auto_refresh)
        self._template_file.setText(config.template_file)
        self._globals["output_dir"].setText(config.output_dir)
        self._tabs.clear()
        for stage in config.stages:
            self._add_stage_tab(stage)
        self._cup = self._replace_cup(config.cup)

    def _replace_cup(self, cup: CupConfig) -> CupPanel:
        new_panel = CupPanel(cup, self._output_folder)
        self._cup_layout.replaceWidget(self._cup, new_panel)
        self._cup.deleteLater()
        return new_panel

    def _add_stage_tab(self, stage: StageConfig, index: int | None = None) -> None:
        tab = StageTab(stage, self._output_folder)
        at = self._tabs.count() if index is None else index
        self._tabs.insertTab(at, tab, stage.name or f"Stage {at + 1}")
        tab.name.textChanged.connect(
            lambda text, t=tab: self._update_tab_title(t, text)
        )
        self._tabs.setCurrentIndex(at)

    def _update_tab_title(self, tab: StageTab, text: str) -> None:
        """Keep a stage's tab label in sync with its edited name."""
        index = self._tabs.indexOf(tab)
        if index >= 0:
            self._tabs.setTabText(index, text or f"Stage {index + 1}")

    # -- actions -------------------------------------------------------------

    def _add_stage_copy(self, offset: int) -> None:
        """Insert a copy of the current stage beside it (offset 0 left, 1 right)."""
        current = self._tabs.currentWidget()
        template = current.to_config() if current is not None else StageConfig()
        self._add_stage_tab(template, index=self._tabs.currentIndex() + offset)

    def _append_log(self, message: str) -> None:
        """Append a line to the on-screen log, mirroring it to a file when enabled."""
        self._log.appendPlainText(message)
        if self._log_to_file.isChecked():
            self._write_log_line(message)

    def _write_log_line(self, message: str) -> None:
        if self._log_file is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            self._log_file = Path(LOG_DIR) / f"session_{ts}.log"
            self._log_file.parent.mkdir(parents=True, exist_ok=True)
        with self._log_file.open("a", encoding="utf-8") as handle:
            handle.write(message + "\n")

    def _on_delete_stage(self) -> None:
        if self._tabs.count() <= 1:
            self._append_log("At least one stage is required.")
            return
        self._tabs.removeTab(self._tabs.currentIndex())

    def _on_save(self) -> None:
        save_config(self.collect_config(), DATA_DIR, HISTORY_DIR)
        self._append_log("Config saved.")

    def _on_generate(self, reload_links: bool = False) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._append_log("A generation is already running.")
            return
        config = self.collect_config()
        save_config(config, DATA_DIR, HISTORY_DIR)
        if reload_links:
            self._append_log("Reloading all Strava athlete ids...")
        self._append_log("Generating...")
        self._worker = _GenerateWorker(config, reload_links=reload_links)
        self._worker.done.connect(self._on_generation_done)
        self._worker.failed.connect(self._on_generation_failed)
        self._worker.request_logged.connect(self._append_log)
        self._worker.start()

    def _on_login(self) -> None:
        if self._login_worker is not None and self._login_worker.isRunning():
            self._append_log("A Strava login is already in progress.")
            return
        self._append_log("Opening Strava in a browser -- sign in there by hand...")
        self._login_worker = _LoginWorker()
        self._login_worker.done.connect(self._on_login_done)
        self._login_worker.failed.connect(self._on_login_failed)
        self._login_worker.start()

    def _on_login_done(self, cookies: Any) -> None:
        """Persist the manually captured Strava session so runs reuse it for weeks."""
        self._strava_cookies = cookies
        save_config(self.collect_config(), DATA_DIR, HISTORY_DIR)
        self._append_log("Logged in to Strava; the session was saved.")

    def _on_login_failed(self, message: str) -> None:
        self._append_log(f"Strava login failed: {message}")

    def _on_refresh_toggled(self, checked: bool) -> None:
        """Start or stop periodic regeneration at the configured interval."""
        if checked:
            if self._timer is None:
                self._timer = QTimer(self)
                self._timer.timeout.connect(self._on_generate)
            self._timer.start(self._interval.value() * 1000)
        elif self._timer is not None:
            self._timer.stop()

    def _on_generation_done(self, result: Any) -> None:
        generation: GenerationResult = result
        for error in generation.errors:
            self._append_log(f"! {error}")
        for output in generation.outputs:
            status = "published" if output.published else "local"
            if output.error:
                status = f"publish failed: {output.error}"
            elif output.warning:
                status += f"; warning: {output.warning}"
            self._append_log(
                f"{output.kind}/{output.scope} {output.label}: {output.path} ({status})"
            )
        self._append_log("Done.")

    def _on_generation_failed(self, message: str) -> None:
        self._append_log(f"Generation failed: {message}")

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        reply = QMessageBox.question(
            self,
            "Exit",
            "Are you sure you want to exit?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            event.ignore()
            return
        save_config(self.collect_config(), DATA_DIR, HISTORY_DIR)
        super().closeEvent(event)
