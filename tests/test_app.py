"""The App target: pages pushed to the user's indicator app."""

from __future__ import annotations

import pytest
from plugins.lametric_time import parse_push_url

from src.plugins import CancelToken

from .mock_lametric import APP_PACKAGE, APP_TOKEN
from .test_writes import codes

PUSH_URL = f"https://192.168.1.60:4343/api/v1/dev/widget/update/{APP_PACKAGE}/1"


@pytest.fixture
def app_plugin(make_plugin):
    def factory(**config):
        config.setdefault("target", "app")
        config.setdefault("app_push_url", PUSH_URL)
        config.setdefault("app_access_token", APP_TOKEN)
        return make_plugin(**config)

    return factory


def test_the_push_url_is_read_as_package_and_version():
    assert parse_push_url(PUSH_URL) == (APP_PACKAGE, "1")
    assert parse_push_url(f"{PUSH_URL[:-1]}3/ ") == (APP_PACKAGE, "3")
    assert parse_push_url(APP_PACKAGE) == (APP_PACKAGE, "1")
    assert parse_push_url("https://example.com/") is None
    assert parse_push_url(None) is None


def test_a_page_is_pushed_to_the_app(app_plugin, clock):
    result = app_plugin().write([codes("TOR 2 1")], native=None, cancel=CancelToken())
    assert result.success and result.was_sent
    assert clock.app_frames[APP_PACKAGE] == {"frames": [{"text": "TOR 2 1", "index": 0}]}
    assert clock.posted() == []  # no notification
    assert clock.activated == []


def test_a_blank_page_is_a_blank_frame(app_plugin, clock):
    app_plugin().write([[0] * 9], native=None, cancel=CancelToken())
    assert clock.app_frames[APP_PACKAGE] == {"frames": [{"text": " ", "index": 0}]}


def test_show_on_change_switches_to_the_app(app_plugin, clock):
    plugin = app_plugin(show_on_change=True)
    plugin.write([codes("EINS")], native=None, cancel=CancelToken())
    plugin.write([codes("ZWEI")], native=None, cancel=CancelToken())
    assert clock.activated == ["a1b2c3", "a1b2c3"]


def test_a_failed_switch_does_not_fail_the_push(app_plugin, clock):
    clock.apps[APP_PACKAGE] = []  # no widget
    result = app_plugin(show_on_change=True).write([codes("EINS")], native=None, cancel=CancelToken())
    assert result.success and result.was_sent and clock.activated == []


def test_a_wrong_token_fails_the_write(app_plugin, clock):
    result = app_plugin(app_access_token="wrong").write([codes("HI")], native=None, cancel=CancelToken())
    assert not result.success and not result.was_sent


def test_missing_app_settings_fail_the_write(app_plugin, clock):
    assert not app_plugin(app_push_url="nonsense").write([codes("HI")], native=None, cancel=CancelToken()).success
    assert not app_plugin(app_access_token="").write([codes("HI")], native=None, cancel=CancelToken()).success
    assert clock.requests == []


def test_the_connection_check_finds_the_app(app_plugin, clock):
    check = app_plugin().check_connection()
    assert check.success and APP_PACKAGE in check.message


def test_the_connection_check_names_a_missing_app(app_plugin, clock):
    clock.apps.clear()
    check = app_plugin().check_connection()
    assert not check.success and "not installed" in check.message


def test_the_connection_check_names_an_app_without_widget(app_plugin, clock):
    clock.apps[APP_PACKAGE] = []
    check = app_plugin().check_connection()
    assert not check.success and "no widget" in check.message


def test_the_connection_check_names_missing_app_settings(app_plugin):
    assert "push URL" in app_plugin(app_push_url="").check_connection().message
    assert app_plugin(app_access_token="").check_connection().failure == "auth"


def test_the_connection_check_reports_other_app_errors(app_plugin, clock, monkeypatch):
    original = clock.route

    def route(method, path, body):
        if path.startswith("/api/v2/device/apps/"):
            return 500, {"errors": [{"message": "boom"}]}
        return original(method, path, body)

    monkeypatch.setattr(clock, "route", route)
    check = app_plugin().check_connection()
    assert not check.success and check.failure == "server_error"
