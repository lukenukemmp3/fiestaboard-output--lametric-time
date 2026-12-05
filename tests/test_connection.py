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
    check = make_plugin(app_widget="other").check_connection()
    assert not check.success and "app other" in check.message


def test_the_connection_check_names_a_missing_push_url(make_plugin):
    assert "No app" in make_plugin(app_widget="").check_connection().message


def test_the_connection_check_reports_other_app_errors(make_plugin, clock, monkeypatch):
    original = clock.route
    monkeypatch.setattr(clock, "route", lambda m, p, b: (500, None) if p.startswith("/api/v2/device/apps/") else original(m, p, b))
    check = make_plugin().check_connection()
    assert not check.success and check.failure == "server_error"


def test_find_my_apps_lists_the_diy_apps(make_plugin, clock):
    from .mock_lametric import APP_WIDGET

    clock.apps["com.lametric.diy.devwidget"].append("ffff0000")
    outcome = make_plugin().action_find_apps({})
    assert outcome.status == "ok" and outcome.message == "Found 2 My Data DIY apps."
    assert [d["app_widget"] for d in outcome.devices] == [APP_WIDGET, "ffff0000"]
    assert outcome.devices[0]["label"].startswith("My Data DIY 1 · ")


def test_find_my_apps_without_a_diy_app(make_plugin, clock):
    clock.apps.clear()
    outcome = make_plugin().action_find_apps({})
    assert outcome.status == "error" and "no My Data DIY app" in outcome.message
    clock.apps["com.lametric.diy.devwidget"] = []
    assert make_plugin().action_find_apps({}).status == "error"


def test_find_my_apps_explains_a_wrong_key(make_plugin):
    outcome = make_plugin(api_key="wrong").action_find_apps({})
    assert outcome.status == "error" and "API key" in outcome.message


def test_find_my_apps_explains_an_unreachable_clock():
    outcome = build({"host": "127.0.0.1", "api_key": "k"}, port=9).action_find_apps({})
    assert outcome.status == "error" and "connect" in outcome.message


def test_the_old_push_url_setting_still_works():
    from plugins.lametric_time import LaMetricTime

    assert LaMetricTime("b", {"app_push_url": "w1"}).app == ("com.lametric.diy.devwidget", "w1")


def test_the_check_names_the_device_api(make_plugin, clock):
    check = make_plugin().check_connection()
    assert "Device API 2.3.1." in check.message and check.details["api_version"] == "2.3.1"


def test_an_old_api_warns_when_locking(make_plugin, clock):
    clock.api_version = "2.2.0"
    assert "needs device API 2.3.1" in make_plugin(lock_to_app=True).check_connection().message
    assert "needs" not in make_plugin().check_connection().message


def test_api_versions_parse():
    from plugins.lametric_time import api_version

    assert api_version("2.3.1") == (2, 3, 1) and api_version("x") is None and api_version(None) is None
