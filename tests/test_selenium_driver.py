"""Tests for the Selenium login flow, driven by a fake WebDriver (no real browser).

``selenium_driver`` is coverage-omitted (it normally needs Chrome), but Strava's
multi-step, cookie-gated login is fiddly enough to be worth guarding, so a fake driver
records the calls the flow makes at each step.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By

from app import selenium_driver
from app.leaderboard_api import StravaScrapeError
from app.selenium_driver import SeleniumBrowser

_DIALOG = (By.ID, "CybotCookiebotDialog")
_ACCEPT = (By.ID, "CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll")
_EMAIL = (By.CSS_SELECTOR, "input[name='email'][type='email']")
_EMAIL_SUBMIT = (By.CSS_SELECTOR, "[data-cy='login-button']")
_USE_PASSWORD = (By.CSS_SELECTOR, "[data-testid='use-password-cta'] button")
_PASSWORD = (By.CSS_SELECTOR, "input[name='password'][type='password']")
_PASSWORD_SUBMIT = (By.XPATH, "//button[normalize-space()='Log in']")


class _FakeElement:
    def __init__(
        self, displayed: bool = True, on_click: Callable[[], None] | None = None
    ) -> None:
        self.cleared = False
        self.sent: str | None = None
        self.clicked = False
        self.displayed: bool | Exception = displayed
        self._on_click = on_click

    def clear(self) -> None:
        self.cleared = True

    def send_keys(self, text: str) -> None:
        self.sent = text

    def click(self) -> None:
        self.clicked = True
        if self._on_click is not None:
            self._on_click()

    def is_enabled(self) -> bool:
        return True

    def is_displayed(self) -> bool:
        if isinstance(self.displayed, Exception):
            raise self.displayed
        return self.displayed


class _FakeDriver:
    def __init__(self, elements: dict[tuple[Any, str], list[_FakeElement]]) -> None:
        self._elements = elements
        self.visited: list[str] = []
        self.page_source = "<html>FAKE PAGE</html>"

    def get(self, url: str) -> None:
        self.visited.append(url)

    def find_elements(self, by: Any, selector: str) -> list[_FakeElement]:
        return self._elements.get((by, selector), [])

    def execute_script(self, script: str, *args: Any) -> None:
        return None

    def save_screenshot(self, path: str) -> bool:
        Path(path).write_bytes(b"PNG")
        return True


def test_login_walks_the_multi_step_form_and_dismisses_the_banner() -> None:
    dialog = _FakeElement()
    accept = _FakeElement(on_click=lambda: setattr(dialog, "displayed", False))
    # Strava ships a hidden mobile copy of the email field beside the visible desktop
    # one; the flow must fill the visible copy, not the hidden first match.
    hidden_email = _FakeElement(displayed=False)
    email, esub, usepw = _FakeElement(), _FakeElement(), _FakeElement()
    pw, psub = _FakeElement(), _FakeElement()
    driver = _FakeDriver(
        {
            _DIALOG: [dialog],
            _ACCEPT: [accept],
            _EMAIL: [hidden_email, email],
            _EMAIL_SUBMIT: [esub],
            _USE_PASSWORD: [usepw],
            _PASSWORD: [pw],
            _PASSWORD_SUBMIT: [psub],
        }
    )
    browser = SeleniumBrowser(driver=driver, wait_seconds=1)
    browser.login("me@example.com", "secret")
    assert accept.clicked  # cookie banner accepted...
    assert dialog.displayed is False  # ...and gone before the form is touched
    assert hidden_email.sent is None  # the hidden mobile copy is skipped
    assert email.sent == "me@example.com"  # the visible copy is filled
    assert esub.clicked
    assert usepw.clicked  # one-time-code promo declined for the password
    assert pw.sent == "secret"
    assert psub.clicked


def test_login_skips_promo_when_password_shown_directly() -> None:
    usepw = _FakeElement()
    pw, psub = _FakeElement(), _FakeElement()
    driver = _FakeDriver(
        {
            # no dialog and no use-password: no banner, straight to the password screen
            _EMAIL: [_FakeElement()],
            _EMAIL_SUBMIT: [_FakeElement()],
            _PASSWORD: [pw],
            _PASSWORD_SUBMIT: [psub],
        }
    )
    browser = SeleniumBrowser(driver=driver, wait_seconds=1)
    browser.login("a@b.c", "pw123")
    assert not usepw.clicked
    assert pw.sent == "pw123"
    assert psub.clicked


def test_login_failure_saves_page_source_and_screenshot(tmp_path) -> None:
    driver = _FakeDriver({})  # nothing to find -> the email step times out
    browser = SeleniumBrowser(
        driver=driver, wait_seconds=1, diagnostics_dir=str(tmp_path)
    )
    with pytest.raises(WebDriverException):
        browser.login("a@b.c", "pw")
    htmls = list(tmp_path.glob("login_failure_*.html"))
    pngs = list(tmp_path.glob("login_failure_*.png"))
    assert htmls and pngs
    assert "FAKE PAGE" in htmls[0].read_text(encoding="utf-8")


_LOGIN = "https://www.strava.com/login"
_DASHBOARD = "https://www.strava.com/dashboard"
_OUT = {"name": "_strava4_session", "value": "out", "domain": ".strava.com"}
_IN = {"name": "_strava4_session", "value": "in", "domain": ".strava.com"}
_REMEMBER = {"name": "strava_remember_token", "value": "t", "domain": ".strava.com"}
_GOOGLE = {"name": "SID", "value": "g", "domain": ".google.com"}


class _LoginPollDriver:
    """Fake driver that shows one (page, cookies) after another, then stays."""

    def __init__(self, *looks: tuple[str, Any]) -> None:
        self._looks = list(looks)
        self._looked_at = False
        self.late_banner: dict[tuple[Any, str], list[_FakeElement]] = {}

    def get(self, url: str) -> None:
        pass

    def find_elements(self, by: Any, selector: str) -> list[_FakeElement]:
        return self.late_banner.get((by, selector), []) if self._looked_at else []

    def execute_script(self, script: str, *args: Any) -> None:
        return None

    @property
    def current_url(self) -> str:
        return self._looks[0][0]

    def get_cookies(self) -> list[dict[str, str]]:
        self._looked_at = True
        jar = (self._looks.pop(0) if len(self._looks) > 1 else self._looks[0])[1]
        if isinstance(jar, Exception):
            raise jar
        return jar


class _FakeStrava:
    """Takes the session "in" for signed in, after ``silent`` unanswered requests."""

    def __init__(self) -> None:
        self.asked: list[list[str]] = []
        self.silent = 0

    def __call__(self, cookies: list[dict[str, Any]]) -> _FakeStrava:
        self._cookies = cookies
        return self

    def signed_in(self) -> bool:
        self.asked.append([c["value"] for c in self._cookies])
        if len(self.asked) <= self.silent:
            raise StravaScrapeError("Connection error: down")
        return _IN in self._cookies


@pytest.fixture
def strava(monkeypatch: pytest.MonkeyPatch) -> _FakeStrava:
    fake = _FakeStrava()
    monkeypatch.setattr(selenium_driver, "StravaLeaderboard", fake)
    return fake


def _sign_in(*looks: tuple[str, Any], timeout: float = 5) -> list[dict[str, Any]]:
    browser = SeleniumBrowser(driver=_LoginPollDriver(*looks))
    return browser.wait_for_manual_login(timeout=timeout, poll=0.001)


# Strava gave no "remember me" cookie on 2027-01-02, though its box was ticked:
# waiting for one left the window open, signed in, until the timeout.
@pytest.mark.parametrize("remember", [[], [_REMEMBER]])
def test_manual_login_ends_once_strava_takes_the_session(
    strava: _FakeStrava, remember: list[dict[str, str]]
) -> None:
    jar = [_IN, *remember]
    assert _sign_in((_LOGIN, [_OUT]), (_LOGIN, [_OUT]), (_DASHBOARD, jar)) == jar
    assert [asked[0] for asked in strava.asked] == ["out", "in"]  # once for each


def test_manual_login_times_out_without_a_signed_in_session(
    strava: _FakeStrava,
) -> None:
    with pytest.raises(TimeoutError, match=r"manual Strava login$"):
        _sign_in((_LOGIN, [_OUT]), timeout=0.05)
    assert strava.asked == [["out"]]


def test_manual_login_asks_again_when_strava_does_not_answer(
    strava: _FakeStrava,
) -> None:
    strava.silent = 2
    assert _sign_in((_DASHBOARD, [_IN])) == [_IN]


def test_manual_login_says_so_when_strava_never_answered(strava: _FakeStrava) -> None:
    strava.silent = 10**6
    with pytest.raises(TimeoutError, match="no answer from Strava: Connection error"):
        _sign_in((_DASHBOARD, [_IN]), timeout=0.05)


def test_manual_login_keeps_another_sites_cookies_from_strava(
    strava: _FakeStrava,
) -> None:
    google = ("https://accounts.google.com/signin", [_GOOGLE])
    assert _sign_in(google, google, (_DASHBOARD, [_IN, _GOOGLE])) == [_IN]
    assert strava.asked == [["in"]]


# A banner on its way out can also go between being found and being looked at.
@pytest.mark.parametrize("gone", [False, WebDriverException("stale element")])
def test_manual_login_accepts_a_banner_that_comes_after_the_page(
    strava: _FakeStrava, gone: bool | Exception
) -> None:
    driver = _LoginPollDriver((_LOGIN, [_OUT]), (_LOGIN, [_OUT]), (_DASHBOARD, [_IN]))
    dialog = _FakeElement()
    accept = _FakeElement(on_click=lambda: setattr(dialog, "displayed", gone))
    driver.late_banner = {_DIALOG: [dialog], _ACCEPT: [accept]}
    browser = SeleniumBrowser(driver=driver)
    assert browser.wait_for_manual_login(timeout=5, poll=0.001) == [_IN]
    assert accept.clicked


def test_manual_login_ends_when_the_window_is_closed(strava: _FakeStrava) -> None:
    with pytest.raises(TimeoutError):
        _sign_in((_LOGIN, [_OUT]), (_LOGIN, WebDriverException("no such window")))
