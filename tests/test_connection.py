"""Test connection tells a LaMetric TIME apart and explains failures."""

from __future__ import annotations

from .conftest import build


def test_a_time_connects(make_plugin, clock):
    check = make_plugin().check_connection()
    assert check.success and "app is installed" in check.message
    assert "Living room" in check.message and "3.1.4" in check.message
    assert check.details["model"] == "sa8"


def test_an_older_time_connects(make_plugin, clock):
    clock.model = "LM 37X8"
    assert make_plugin().check_connection().success


def test_a_sky_is_refused(make_plugin, clock):
    clock.model = "sa5"
    check = make_plugin().check_connection()
    assert not check.success and "SKY" in check.message


def test_an_unknown_device_is_refused(make_plugin, clock):
    clock.model = "toaster"
    check = make_plugin().check_connection()
    assert not check.success and check.failure == "bad_response"


def test_a_wrong_key_is_an_auth_failure(make_plugin):
    check = make_plugin(api_key="wrong").check_connection()
    assert not check.success and check.failure == "auth"


def test_a_server_error_is_reported(make_plugin, clock):
    clock.fail_status = 500
    check = make_plugin().check_connection()
    assert not check.success and check.failure == "server_error"


def test_missing_settings_are_named():
    assert build({"api_key": "k"}).check_connection().message == "No clock address is set."
    check = build({"host": "192.0.2.5"}).check_connection()
    assert check.failure == "auth" and check.message == "No API key is set."


def test_an_unreachable_clock_is_reported():
    check = build({"host": "127.0.0.1", "api_key": "k"}, port=9).check_connection()
    assert not check.success and check.failure == "unreachable"


def test_the_connection_check_names_a_missing_app(make_plugin, clock):
    clock.apps.clear()
    check = make_plugin().check_connection()
    assert not check.success and "not installed" in check.message


def test_the_connection_check_names_an_unknown_widget(make_plugin, clock):
    check = make_plugin(app_push_url="other").check_connection()
    assert not check.success and "ending in other" in check.message


def test_the_connection_check_names_a_missing_push_url(make_plugin):
    assert "push URL" in make_plugin(app_push_url="").check_connection().message


def test_the_connection_check_reports_other_app_errors(make_plugin, clock, monkeypatch):
    original = clock.route
    monkeypatch.setattr(clock, "route", lambda m, p, b: (500, None) if p.startswith("/api/v2/device/apps/") else original(m, p, b))
    check = make_plugin().check_connection()
    assert not check.success and check.failure == "server_error"
