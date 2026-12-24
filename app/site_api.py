"""HTTP client for the cycling-site API: roster download and protocol publishing.

Uses only the standard library (``urllib``), like the FinishProtocolGenerator client.
The network opener is injectable so the client is unit-testable without a server: the
default is ``urllib.request.urlopen``; tests pass a fake that returns canned responses.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import FIRST_SECTION
from app.models import Category, Participant

Opener = Callable[..., Any]


class SiteApiError(Exception):
    """Any failure talking to the site (HTTP status, transport, or bad JSON).

    ``status`` is the HTTP status when the site answered with one.
    """

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class ParticipantsResponse:
    """The roster and its groups for one competition, from ``/participants/``."""

    competition_id: int = 0
    competition_title: str = ""
    categories: list[Category] = field(default_factory=list)
    participants: list[Participant] = field(default_factory=list)


class SiteApiClient:
    """Thin wrapper over the site's token-authenticated JSON/multipart endpoints."""

    def __init__(
        self,
        base_url: str,
        opener: Opener = urllib.request.urlopen,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._opener = opener
        self.timeout = timeout

    def _read_json(self, request: urllib.request.Request | str) -> dict[str, Any]:
        try:
            with self._opener(request, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise SiteApiError(f"HTTP {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise SiteApiError(f"Connection error: {exc.reason}") from exc
        except (json.JSONDecodeError, ValueError) as exc:
            raise SiteApiError(f"Invalid response: {exc}") from exc
        except (OSError, http.client.HTTPException) as exc:
            # A timeout, a dropped or a cut answer: urllib leaves them unwrapped.
            raise SiteApiError(f"Connection error: {exc!r}") from exc

    def _post_for_answer(self, url: str, data: bytes, content_type: str) -> bytes:
        """POST like ``_post`` and return the response body."""
        request = urllib.request.Request(  # noqa: S310
            url, data=data, headers={"Content-Type": content_type}, method="POST"
        )
        try:
            with self._opener(request, timeout=self.timeout) as resp:
                status = int(getattr(resp, "status", 0))
                if not 200 <= status < 300:
                    raise SiteApiError(f"HTTP {status} from {url}")
                return resp.read()
        except urllib.error.HTTPError as exc:
            raise SiteApiError(
                f"HTTP {exc.code}: {_detail(exc)}", status=exc.code
            ) from exc
        except urllib.error.URLError as exc:
            raise SiteApiError(f"Connection error: {exc.reason}") from exc
        except (OSError, http.client.HTTPException) as exc:
            # A timeout, a dropped or a cut answer: urllib leaves them unwrapped.
            raise SiteApiError(f"Connection error: {exc!r}") from exc

    def _post(self, url: str, data: bytes, content_type: str) -> int:
        request = urllib.request.Request(  # noqa: S310
            url, data=data, headers={"Content-Type": content_type}, method="POST"
        )
        try:
            with self._opener(request, timeout=self.timeout) as resp:
                status = int(getattr(resp, "status", 0))
                if not 200 <= status < 300:
                    raise SiteApiError(f"HTTP {status} from {url}")
                return status
        except urllib.error.HTTPError as exc:
            raise SiteApiError(
                f"HTTP {exc.code}: {_detail(exc)}", status=exc.code
            ) from exc
        except urllib.error.URLError as exc:
            raise SiteApiError(f"Connection error: {exc.reason}") from exc
        except (OSError, http.client.HTTPException) as exc:
            # A timeout, a dropped or a cut answer: urllib leaves them unwrapped.
            raise SiteApiError(f"Connection error: {exc!r}") from exc

    def fetch_participants(self, token: str) -> ParticipantsResponse:
        """Download the registered roster and categories for a competition token."""
        url = (
            self.base_url
            + "/api/v1/participants/?"
            + urllib.parse.urlencode({"competition_token": token})
        )
        data = self._read_json(url)
        # Without the list nobody would stand as registered in what is published.
        if not isinstance(data, dict) or "participants" not in data:
            raise SiteApiError("Invalid response: no list of participants")
        return ParticipantsResponse(
            competition_id=int(data.get("competition_id", 0)),
            competition_title=data.get("competition_title", ""),
            categories=[Category.from_api(c) for c in data.get("categories", [])],
            participants=[
                Participant.from_api(p) for p in data.get("participants", [])
            ],
        )

    def upload_protocol(
        self,
        token: str,
        protocol_type: str,
        html_path: str,
        is_live: bool = True,
        stage_label: str = "",
        document: dict[str, Any] | None = None,
        send_html: bool = True,
        section: int = FIRST_SECTION,
    ) -> str:
        """Publish a protocol as ``absolute`` or ``group`` into the site's ``section``.

        Sends the HTML file (unless ``send_html`` is off) and, when given, the
        structured ``document`` in one request; the site then shows the document and
        keeps the HTML as the original. Returns the site's reason for not accepting the
        document (it then shows the HTML), or ``""``.
        """
        files: list[tuple[str, str, str, bytes]] = []
        if send_html:
            path = Path(html_path)
            if not path.exists():
                raise SiteApiError(f"File not found: {html_path}")
            files.append(("html_file", path.name, "text/html", path.read_bytes()))
        if document is not None:
            payload = json.dumps(document, ensure_ascii=False).encode("utf-8")
            files.append(("document", "protocol.json", "application/json", payload))
        if not files:
            raise SiteApiError("Nothing to upload: no HTML and no protocol data")
        body, content_type = _multipart(
            fields={
                "competition_token": token,
                "protocol_type": protocol_type,
                "is_live": "true" if is_live else "false",
                "stage_label": stage_label,
                "section": str(section),
            },
            files=files,
        )
        answer = self._post_for_answer(
            self.base_url + "/api/v1/protocols/upload/", body, content_type
        )
        try:
            return str(json.loads(answer.decode("utf-8")).get("document_error") or "")
        except ValueError, AttributeError, TypeError:
            return ""  # an older site, or an answer without JSON: the upload succeeded

    def delete_protocol(
        self, token: str, protocol_type: str, section: int = FIRST_SECTION
    ) -> None:
        """Remove a published protocol of ``section`` so its link disappears."""
        body = urllib.parse.urlencode(
            {
                "competition_token": token,
                "protocol_type": protocol_type,
                "section": str(section),
            }
        ).encode()
        self._post(
            self.base_url + "/api/v1/protocols/delete/",
            body,
            "application/x-www-form-urlencoded",
        )

    def upload_live_stats(self, token: str, stats: dict[str, dict[str, str]]) -> int:
        """Push the per-competitor live-standings snapshot; returns the stored count."""
        body = json.dumps({"competition_token": token, "stats": stats}).encode("utf-8")
        request = urllib.request.Request(  # noqa: S310
            self.base_url + "/api/v1/live-stats/",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        data = self._read_json(request)
        return int(data.get("count", len(stats)))


def _detail(exc: urllib.error.HTTPError) -> str:
    """The site's own reason for a refusal, when it gave one."""
    try:
        return str(json.loads(exc.read().decode("utf-8")).get("detail") or exc.reason)
    except ValueError, AttributeError, TypeError, OSError, http.client.HTTPException:
        return str(exc.reason)


def _multipart(
    fields: dict[str, str],
    files: list[tuple[str, str, str, bytes]],
) -> tuple[bytes, str]:
    """Encode text fields and files ``(field, filename, type, content)`` as
    multipart/form-data; return (body, type)."""
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n"
            ).encode()
        )
    for file_field, filename, file_type, file_content in files:
        parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{file_field}";'
                f' filename="{filename}"\r\n'
                f"Content-Type: {file_type}\r\n\r\n"
            ).encode()
            + file_content
            + b"\r\n"
        )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
