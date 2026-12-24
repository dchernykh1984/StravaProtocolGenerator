"""Tie the pieces together: roster -> scrape -> match -> score -> render -> publish.

Everything external is injected (browser, site client, file writer), so a whole
generation runs under test without a network or a disk. ``generate`` scrapes live and
archives the raw rows; ``generate_from_snapshot`` replays an archived snapshot so a
protocol can be rebuilt after Strava stops serving that day's efforts. Both share the
build/render/publish core, so live and replayed runs produce identical protocols.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Protocol

from app.applink import find_app_link
from app.config import (
    FIRST_SECTION,
    AppConfig,
    CupConfig,
    FilterType,
    Gender,
    HttpAction,
    ProtocolFormat,
    SegmentConfig,
    StageConfig,
)
from app.html_render import (
    CupColumns,
    HtmlStyles,
    StageColumns,
    load_template,
    render_cup_protocol,
    render_stage_protocol,
    stat_labels,
    stat_units,
)
from app.matching import duplicate_strava_id_warnings, match_rows_to_participants
from app.models import LeaderboardRow, Participant
from app.paths import app_path
from app.protocol_document import build_cup_document, build_stage_document
from app.scoring import (
    CupEntry,
    Ranked,
    StageEntry,
    build_cup_entries,
    build_stage_entries,
    group_key,
    rank_entries,
)
from app.scraper import Leaderboard, scrape_windows
from app.site_api import ParticipantsResponse, SiteApiError
from app.store import SegmentStore
from app.windows import presets_for_segment

Writer = Callable[[str, str], None]


class SiteClient(Protocol):
    """The subset of ``SiteApiClient`` the pipeline uses (lets tests pass a fake)."""

    def fetch_participants(self, token: str) -> ParticipantsResponse: ...

    def upload_protocol(
        self,
        token: str,
        protocol_type: str,
        html_path: str,
        is_live: bool = ...,
        stage_label: str = ...,
        document: dict[str, Any] | None = ...,
        send_html: bool = ...,
        section: int = ...,
    ) -> str: ...

    def delete_protocol(
        self, token: str, protocol_type: str, section: int = ...
    ) -> None: ...


class SegmentStorage(Protocol):
    """Persists each segment's accumulating store (the filesystem impl is in backup)."""

    def load(self, segment_id: str) -> SegmentStore: ...

    def commit(
        self, segment_id: str, store: SegmentStore, scraped: list[LeaderboardRow]
    ) -> None: ...


class LinkResolver(Protocol):
    """Resolves a Strava app.link to an athlete id (the caching impl is in applink)."""

    def athlete_id(self, link: str, reload: bool) -> str | None: ...


class _MemoryStorage:
    """A non-persistent storage, used when ``generate`` is called without one."""

    def __init__(self) -> None:
        self._stores: dict[str, SegmentStore] = {}

    def load(self, segment_id: str) -> SegmentStore:
        return self._stores.get(segment_id) or SegmentStore()

    def commit(
        self, segment_id: str, store: SegmentStore, scraped: list[LeaderboardRow]
    ) -> None:
        self._stores[segment_id] = store


def _default_writer(path: str, content: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


@dataclass
class ProtocolOutput:
    """One rendered protocol: where it was written and whether it was published."""

    kind: str  # "stage" or "cup"
    scope: str  # "absolute" or "group"
    label: str
    path: str
    published: bool = False
    error: str = ""
    # Why the site did not take the protocol data (it then shows the HTML).
    warning: str = ""


@dataclass
class GenerationResult:
    """The outcome of a run: written protocols, the raw snapshot, and any errors."""

    outputs: list[ProtocolOutput] = field(default_factory=list)
    raw_snapshot: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


def _parse_iso_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def _safe_filename(name: str) -> str:
    keep = [c if c.isalnum() or c in "-_" else "_" for c in name.strip()]
    return "".join(keep) or "protocol"


def _kept(
    entries: list[StageEntry | CupEntry], show_unregistered: bool
) -> list[StageEntry | CupEntry]:
    """Entries for a protocol: unregistered riders are dropped when hidden."""
    return [e for e in entries if e.competitor.is_registered or show_unregistered]


def _group_and_rank(
    entries: list[StageEntry | CupEntry],
    categories: list[str],
    unregistered_name: str,
    show_unregistered: bool,
) -> list[tuple[str, list[Ranked]]]:
    """Split entries into groups (categories, then the named unregistered group), rank.

    Unregistered riders are placed under ``unregistered_name`` (or dropped when
    ``show_unregistered`` is off); groups follow ``categories`` order, with the
    unregistered group last.
    """
    groups: dict[str, list[StageEntry | CupEntry]] = {}
    seen: list[str] = []
    for entry in _kept(entries, show_unregistered):
        name = group_key(entry.competitor, unregistered_name)
        if name not in groups:
            groups[name] = []
            seen.append(name)
        groups[name].append(entry)
    order = [*categories, unregistered_name]
    ordered = [g for g in order if g in groups]
    ordered += [g for g in seen if g not in order]
    return [(name, rank_entries(groups[name])) for name in ordered]


def _by_group_then_input(
    entries: list[StageEntry | CupEntry],
) -> list[StageEntry | CupEntry]:
    """Order entries by each group's first appearance, keeping registration order in it.

    A stable sort, so in the absolute protocol riders with equal results (or none yet)
    cluster by group -- in registration order -- instead of being interleaved. Groups
    follow the order they first appear in the roster.
    """
    first_seen: dict[str, int] = {}
    for entry in entries:
        first_seen.setdefault(entry.competitor.group_name, len(first_seen))
    return sorted(entries, key=lambda e: first_seen[e.competitor.group_name])


def _rank_all(
    entries: list[StageEntry | CupEntry], show_unregistered: bool
) -> list[tuple[str, list[Ranked]]]:
    kept = _by_group_then_input(_kept(entries, show_unregistered))
    return [("", rank_entries(kept))]


def _resolve_links(
    participants: list[Participant],
    resolver: LinkResolver | None,
    reload_all: bool,
) -> None:
    """Turn any ``app.link`` in a registration into a canonical athlete URL, in place.

    Matching only understands ``athletes/<id>``, so a "share from app" link is resolved
    (once, then cached by the resolver) and spliced into ``additional_info``. A link
    that cannot be resolved is left as-is, so matching falls back to the rider's name.
    """
    if resolver is None:
        return
    for participant in participants:
        link = find_app_link(participant.additional_info)
        if link is None:
            continue
        athlete_id = resolver.athlete_id(link, reload_all)
        if athlete_id:
            participant.additional_info = participant.additional_info.replace(
                link, f"https://www.strava.com/athletes/{athlete_id}"
            )


def _styles(config: AppConfig) -> HtmlStyles:
    if config.template_file:
        loaded = load_template(str(app_path(config.template_file)))
        if loaded is not None:
            return loaded
    return HtmlStyles()


def _stage_paths(config: AppConfig, stage: StageConfig) -> tuple[str, str]:
    base = app_path(config.output_dir)
    abs_file = stage.absolute_file or f"{_safe_filename(stage.name)}_absolute.html"
    grp_file = stage.group_file or f"{_safe_filename(stage.name)}_group.html"
    return str(base / abs_file), str(base / grp_file)


def _cup_paths(config: AppConfig) -> tuple[str, str]:
    base = app_path(config.output_dir)
    cup = config.cup
    abs_file = cup.absolute_file or f"{_safe_filename(cup.name)}_absolute.html"
    grp_file = cup.group_file or f"{_safe_filename(cup.name)}_group.html"
    return str(base / abs_file), str(base / grp_file)


def _publish(
    client: SiteClient,
    token: str,
    protocol_type: str,
    path: str,
    action: HttpAction,
    is_live: bool,
    stage_label: str,
    output: ProtocolOutput,
    document: dict[str, Any] | None = None,
    protocol_format: ProtocolFormat = ProtocolFormat.BOTH,
    section: int = FIRST_SECTION,
) -> None:
    """Apply a protocol's action in ``section``; a failure goes on ``output``."""
    if action is HttpAction.NOTHING or not token:
        return
    send = document if protocol_format is not ProtocolFormat.HTML else None
    # Data only, but the data could not be built: the HTML still goes out.
    send_html = protocol_format is not ProtocolFormat.DATA or send is None
    try:
        if action is HttpAction.UPLOAD:
            try:
                refused = client.upload_protocol(
                    token,
                    protocol_type,
                    path,
                    is_live,
                    stage_label,
                    document=send,
                    send_html=send_html,
                    section=section,
                )
            except SiteApiError as exc:
                if exc.status != 400 or send_html:
                    raise
                # Data only, refused: publish the HTML rather than show nothing.
                client.upload_protocol(
                    token,
                    protocol_type,
                    path,
                    is_live,
                    stage_label,
                    send_html=True,
                    section=section,
                )
                refused = f"{exc}; the HTML was published instead"
            if refused:
                output.warning = f"the site did not accept the protocol data: {refused}"
        else:
            client.delete_protocol(token, protocol_type, section)
        output.published = action is HttpAction.UPLOAD
    except SiteApiError as exc:
        output.error = str(exc)


def _emit(
    writer: Writer,
    kind: str,
    scope: str,
    label: str,
    path: str,
    html: str,
    client: SiteClient | None,
    token: str,
    action: HttpAction,
    is_live: bool,
    stage_label: str,
    document: Callable[[], dict[str, Any]] | None = None,
    protocol_format: ProtocolFormat = ProtocolFormat.BOTH,
    section: int = FIRST_SECTION,
) -> ProtocolOutput:
    """Write one protocol locally and, when publishing, push it to the site.

    ``document`` builds the structured protocol; it runs only when the protocol is
    uploaded with data, and a failure there costs the data, never the HTML.
    """
    protocol_type = "absolute" if scope == "absolute" else "group"
    writer(path, html)
    output = ProtocolOutput(kind=kind, scope=scope, label=label, path=path)
    if client is not None:
        built = None
        wanted = (
            action is HttpAction.UPLOAD and protocol_format is not ProtocolFormat.HTML
        )
        if document is not None and wanted and token:
            try:
                built = document()
            except Exception as exc:
                output.warning = f"protocol data not built: {exc}"
        _publish(
            client,
            token,
            protocol_type,
            path,
            action,
            is_live,
            stage_label,
            output,
            built,
            protocol_format,
            section,
        )
    return output


def _render_stage_outputs(
    config: AppConfig,
    stage: StageConfig,
    entries: list[StageEntry],
    categories: list[str],
    styles: HtmlStyles,
    writer: Writer,
    client: SiteClient | None,
) -> list[ProtocolOutput]:
    speed_label, hr_label, power_label = stat_labels(config.strava_statistics_language)
    speed_unit, hr_unit, power_unit = stat_units(config.strava_statistics_language)
    columns = StageColumns(
        place_label=stage.place_label,
        name_label=stage.name_label,
        result_label=stage.result_label,
        show_place=stage.show_place,
        show_name=stage.show_name,
        disable_dnf=stage.disable_dnf,
        group_label=stage.group_label,
        show_year=stage.show_year,
        year_label=stage.year_label,
        show_team=stage.show_team,
        team_label=stage.team_label,
        show_city=stage.show_city,
        city_label=stage.city_label,
        show_gap=stage.show_gap,
        gap_label=stage.gap_label,
        show_links=config.show_strava_links,
        speed_label=speed_label,
        hr_label=hr_label,
        power_label=power_label,
        speed_unit=speed_unit,
        hr_unit=hr_unit,
        power_unit=power_unit,
        show_stats=config.show_strava_statistics,
    )
    generic: list[StageEntry | CupEntry] = list(entries)
    abs_groups = _rank_all(generic, stage.show_unregistered)
    grp_groups = _group_and_rank(
        generic, categories, stage.unregistered_group_name, stage.show_unregistered
    )
    abs_html = render_stage_protocol(
        stage.name,
        abs_groups,
        styles,
        columns,
        config.decimals,
        stage.race_info,
        show_group_column=stage.show_group,
    )

    def stage_document(groups, show_group_column):
        return lambda: build_stage_document(
            stage.name,
            groups,
            columns,
            config.decimals,
            stage.race_info,
            show_group_column,
            categories,
            stage.unregistered_group_name,
            config.strava_statistics_language,
        )

    # Both stage protocols show the same per-effort results, so both carry the stats.
    # The cup does not: its totals combine several efforts (and ``CupColumns`` has no
    # stat fields at all).
    grp_html = render_stage_protocol(
        stage.name,
        grp_groups,
        styles,
        columns,
        config.decimals,
        stage.race_info,
    )
    abs_path, grp_path = _stage_paths(config, stage)
    return [
        _emit(
            writer,
            "stage",
            "absolute",
            stage.name,
            abs_path,
            abs_html,
            client,
            stage.token,
            stage.absolute_action,
            stage.is_live,
            stage.stage_label,
            stage_document(abs_groups, stage.show_group),
            config.protocol_format,
            stage.section,
        ),
        _emit(
            writer,
            "stage",
            "group",
            stage.name,
            grp_path,
            grp_html,
            client,
            stage.token,
            stage.group_action,
            stage.is_live,
            stage.stage_label,
            stage_document(grp_groups, False),
            config.protocol_format,
            stage.section,
        ),
    ]


def _render_cup_outputs(
    config: AppConfig,
    cup_entries: list[CupEntry],
    stage_labels: list[str],
    categories: list[str],
    styles: HtmlStyles,
    writer: Writer,
    client: SiteClient | None,
) -> list[ProtocolOutput]:
    cup: CupConfig = config.cup
    columns = CupColumns(
        place_label=cup.place_label,
        name_label=cup.name_label,
        total_label=cup.total_label,
        show_place=cup.show_place,
        show_name=cup.show_name,
        disable_dnf=cup.disable_dnf,
        group_label=cup.group_label,
        show_year=cup.show_year,
        year_label=cup.year_label,
        show_team=cup.show_team,
        team_label=cup.team_label,
        show_city=cup.show_city,
        city_label=cup.city_label,
        show_gap=cup.show_gap,
        gap_label=cup.gap_label,
        show_stage_gap=cup.show_stage_gap,
        stage_gap_label=cup.stage_gap_label,
        show_stage_count=cup.show_stage_count,
        stage_count_label=cup.stage_count_label,
        show_links=config.show_strava_links,
    )
    generic: list[StageEntry | CupEntry] = list(cup_entries)
    abs_groups = _rank_all(generic, cup.show_unregistered)
    grp_groups = _group_and_rank(
        generic, categories, cup.unregistered_group_name, cup.show_unregistered
    )

    def cup_document(groups, show_group_column):
        return lambda: build_cup_document(
            cup.name,
            groups,
            stage_labels,
            columns,
            config.decimals,
            cup.race_info,
            show_group_column,
            categories,
            cup.unregistered_group_name,
            config.strava_statistics_language,
        )

    abs_html = render_cup_protocol(
        cup.name,
        abs_groups,
        stage_labels,
        styles,
        columns,
        config.decimals,
        cup.race_info,
        show_group_column=cup.show_group,
    )
    grp_html = render_cup_protocol(
        cup.name,
        grp_groups,
        stage_labels,
        styles,
        columns,
        config.decimals,
        cup.race_info,
    )
    abs_path, grp_path = _cup_paths(config)
    return [
        _emit(
            writer,
            "cup",
            "absolute",
            cup.name,
            abs_path,
            abs_html,
            client,
            cup.token,
            cup.absolute_action,
            cup.is_live,
            cup.stage_label,
            cup_document(abs_groups, cup.show_group),
            config.protocol_format,
            cup.section,
        ),
        _emit(
            writer,
            "cup",
            "group",
            cup.name,
            grp_path,
            grp_html,
            client,
            cup.token,
            cup.group_action,
            cup.is_live,
            cup.stage_label,
            cup_document(grp_groups, False),
            config.protocol_format,
            cup.section,
        ),
    ]


def _build_entries(
    config: AppConfig,
    participants: list[Participant],
    stages_rows: list[list[list[LeaderboardRow]]],
) -> tuple[list[list[StageEntry]], list[CupEntry]]:
    """Match and score already-fetched rows into per-stage entries and the cup."""
    per_stage: list[list[StageEntry]] = []
    for seg_rows in stages_rows:
        matches = [match_rows_to_participants(rows, participants) for rows in seg_rows]
        per_stage.append(build_stage_entries(matches, participants))
    cup = build_cup_entries(
        per_stage, [s.rule for s in config.stages], config.cup.cup_rule
    )
    return per_stage, cup


def _render_all(
    config: AppConfig,
    participants: list[Participant],
    categories: list[str],
    stages_rows: list[list[list[LeaderboardRow]]],
    writer: Writer,
    client: SiteClient | None,
) -> list[ProtocolOutput]:
    styles = _styles(config)
    per_stage, cup_entries = _build_entries(config, participants, stages_rows)
    outputs: list[ProtocolOutput] = []
    for stage, entries in zip(config.stages, per_stage, strict=False):
        outputs.extend(
            _render_stage_outputs(
                config, stage, entries, categories, styles, writer, client
            )
        )
    stage_labels = [s.column_label() for s in config.stages]
    outputs.extend(
        _render_cup_outputs(
            config, cup_entries, stage_labels, categories, styles, writer, client
        )
    )
    return outputs


def _snapshot(
    participants: list[Participant],
    categories: list[str],
    stages_rows: list[list[list[LeaderboardRow]]],
) -> dict[str, Any]:
    return {
        "participants": [p.__dict__ for p in participants],
        "categories": categories,
        "stages": [
            [[row.to_dict() for row in seg] for seg in stage] for stage in stages_rows
        ],
    }


def _store_key(segment: SegmentConfig) -> str:
    """The storage key for a segment: its id, suffixed by any non-default cohort.

    A different Strava cohort (gender/filter) returns different riders, so it must not
    share a store with the overall board -- otherwise a men-only stage would inherit the
    women scraped for another stage on the same segment id. The common overall/all case
    keeps the bare id, so existing stores and file names are unchanged.
    """
    if segment.gender is Gender.OVERALL and segment.filter_type is FilterType.ALL:
        return segment.segment_id
    return f"{segment.segment_id}_{segment.gender.value}_{segment.filter_type.value}"


def _segment_rows(
    segment: SegmentConfig,
    stage: StageConfig,
    leaderboard: Leaderboard,
    storage: SegmentStorage,
    today: date,
) -> list[LeaderboardRow]:
    """Scrape a segment's due windows into its store, then read the best in the range.

    A frozen stage does not scrape at all -- it just reads whatever the store already
    holds -- so a later day's run cannot overwrite captured results. Otherwise the
    windows chosen by ``app.windows`` are scraped, merged into the store (deduplicated),
    archived, and the store then yields each athlete's fastest effort within the window.
    """
    date_from = _parse_iso_date(stage.date_from)
    date_to = _parse_iso_date(stage.date_to)
    key = _store_key(segment)
    store = storage.load(key)
    if not stage.freeze_strava_data:
        presets = presets_for_segment(segment, date_from, date_to, today)
        scraped = scrape_windows(leaderboard, segment, presets) if presets else []
        if scraped:  # nothing to persist (or archive) when the board was empty
            store.merge(scraped)
            storage.commit(key, store, scraped)
    return store.best_in_range(date_from, date_to, today)


def _stage_rows(
    stage: StageConfig,
    leaderboard: Leaderboard,
    storage: SegmentStorage,
    today: date,
) -> list[list[LeaderboardRow]]:
    """The best-in-range rows for each of a stage's segments."""
    return [
        _segment_rows(segment, stage, leaderboard, storage, today)
        for segment in stage.segments
    ]


def generate(
    config: AppConfig,
    leaderboard: Leaderboard,
    client: SiteClient,
    writer: Writer = _default_writer,
    publish: bool = True,
    storage: SegmentStorage | None = None,
    today: date | None = None,
    link_resolver: LinkResolver | None = None,
    reload_links: bool = False,
) -> GenerationResult:
    """Run a live generation: roster, scrape stages, render, publish, and snapshot.

    The roster is always fetched fresh, so late registrations (and riders who never
    registered but rode) still surface; a run that could not get it publishes nothing,
    or everyone would stand as not registered over the good protocols the site has.
    Each segment's efforts accumulate in ``storage``
    (see ``app.store``), so results captured earlier survive Strava collapsing its
    leaderboard; without a ``storage`` the run is stateless (nothing persists).
    ``link_resolver`` turns any Strava "share from app" link in a registration into an
    athlete id (``reload_links`` re-resolves every link, not just the ones not cached).
    """
    result = GenerationResult()
    participants: list[Participant] = []
    categories: list[str] = []
    try:
        roster = client.fetch_participants(config.roster_token_effective())
        participants = roster.participants
        categories = [c.name for c in roster.categories]
    except SiteApiError as exc:
        result.errors.append(f"roster fetch failed, nothing is published: {exc}")
        publish = False

    _resolve_links(participants, link_resolver, reload_links)
    result.errors.extend(duplicate_strava_id_warnings(participants))
    storage = storage or _MemoryStorage()
    when = today or date.today()
    stages_rows: list[list[list[LeaderboardRow]]] = [
        _stage_rows(stage, leaderboard, storage, when) for stage in config.stages
    ]

    result.outputs = _render_all(
        config,
        participants,
        categories,
        stages_rows,
        writer,
        client if publish else None,
    )
    result.raw_snapshot = _snapshot(participants, categories, stages_rows)
    return result


def generate_from_snapshot(
    config: AppConfig,
    snapshot: dict[str, Any],
    client: SiteClient | None = None,
    writer: Writer = _default_writer,
    publish: bool = False,
) -> GenerationResult:
    """Rebuild protocols from an archived snapshot -- no scraping or roster fetch."""
    participants = [Participant.from_api(p) for p in snapshot.get("participants", [])]
    categories = list(snapshot.get("categories", []))
    stages_rows = [
        [[LeaderboardRow.from_dict(r) for r in seg] for seg in stage]
        for stage in snapshot.get("stages", [])
    ]
    result = GenerationResult(raw_snapshot=snapshot)
    result.outputs = _render_all(
        config,
        participants,
        categories,
        stages_rows,
        writer,
        client if publish else None,
    )
    return result
