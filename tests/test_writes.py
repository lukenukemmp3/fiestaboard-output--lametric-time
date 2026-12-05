"""Pages are pushed to the My Data DIY app; the clock is switched or locked to it."""

from __future__ import annotations

from plugins.lametric_time import LaMetricTime, frame_texts, parse_push_url

from src.plugins import BoardToken, CancelToken, cells_from_codes

from .conftest import build
from .mock_lametric import APP_PACKAGE, APP_WIDGET

PUSH_URL = f"http://192.168.1.60:8080/api/v2/widget/update/{APP_PACKAGE}/{APP_WIDGET}"


def codes(text: str) -> list[int]:
    alphabet = " ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890"
    return [alphabet.index(ch) for ch in text]


def write(plugin, text: str):
    return plugin.write([codes(text)], native=None, cancel=CancelToken())


def test_rows_become_trimmed_text_frames_and_tiles_spaces():
    assert frame_texts([codes("  HALLO  ")]) == ["HALLO"]
    assert frame_texts([[1, 63, 2]]) == ["A B"]
    assert frame_texts([codes("         "), codes("ZWEI")]) == ["ZWEI"]
    rich = [[BoardToken("char", value="h"), BoardToken("color", code="64"), BoardToken("char", value="i")]]
    assert frame_texts(rich) == ["h i"]


def test_the_push_url_is_read_as_package_and_widget():
    assert parse_push_url(PUSH_URL) == (APP_PACKAGE, APP_WIDGET)
    assert parse_push_url(f" {PUSH_URL}/ ") == (APP_PACKAGE, APP_WIDGET)
    assert parse_push_url(APP_WIDGET) == (APP_PACKAGE, APP_WIDGET)
    assert parse_push_url("https://example.com/x y") is None
    assert parse_push_url(None) is None


def test_a_page_is_pushed_to_the_app_and_shown(make_plugin, clock):
    result = write(make_plugin(app_push_url=PUSH_URL), "TOR 2 1")
    assert result.success and result.was_sent
    assert clock.app_frames[APP_WIDGET] == {"frames": [{"text": "TOR 2 1", "index": 0}]}
    assert clock.activated == [APP_WIDGET] and clock.mode == "auto"


def test_rich_cells_take_the_same_path(make_plugin, clock):
    result = make_plugin().write_cells(cells_from_codes([codes("HI")]), native=None, cancel=CancelToken())
    assert result.success and clock.app_frames[APP_WIDGET]["frames"][0]["text"] == "HI"


def test_a_blank_page_is_a_blank_frame(make_plugin, clock):
    make_plugin().write([[0] * 9], native=None, cancel=CancelToken())
    assert clock.app_frames[APP_WIDGET] == {"frames": [{"text": " ", "index": 0}]}


def test_the_display_time_goes_on_each_frame(make_plugin, clock):
    write(make_plugin(duration_s=4), "HI")
    assert clock.app_frames[APP_WIDGET]["frames"][0]["duration"] == 4000


def test_show_on_change_off_leaves_the_rotation_alone(make_plugin, clock):
    write(make_plugin(show_on_change=False), "HI")
    assert clock.activated == [] and clock.mode == "auto"


def test_lock_switches_and_locks_once(make_plugin, clock):
    plugin = make_plugin(lock_to_app=True)
    write(plugin, "EINS")
    write(plugin, "ZWEI")
    assert clock.activated == [APP_WIDGET] and clock.mode == "kiosk"


def test_lock_again_after_the_clock_left_the_app(make_plugin, clock):
    plugin = make_plugin(lock_to_app=True)
    write(plugin, "EINS")
    clock.visible = ("com.lametric.clock", "clock1")
    plugin.read_current()
    write(plugin, "ZWEI")
    assert clock.activated == [APP_WIDGET, APP_WIDGET]


def test_a_failed_lock_is_tried_again_and_never_fails_the_write(make_plugin, clock, monkeypatch):
    original = clock.route
    monkeypatch.setattr(clock, "route", lambda m, p, b: (500, None) if p == "/api/v2/device" and m == "PUT" else original(m, p, b))
    plugin = make_plugin(lock_to_app=True)
    assert write(plugin, "EINS").success
    assert write(plugin, "ZWEI").success
    assert clock.activated == [APP_WIDGET, APP_WIDGET]


def test_a_failed_switch_does_not_fail_the_push(make_plugin, clock, monkeypatch):
    original = clock.route
    monkeypatch.setattr(clock, "route", lambda m, p, b: (500, None) if p.endswith("/activate") else original(m, p, b))
    result = write(make_plugin(), "EINS")
    assert result.success and result.was_sent and clock.activated == []


def test_bad_settings_fall_back_to_the_defaults():
    plugin = LaMetricTime("b", {"host": " http://192.0.2.5/ ", "api_key": "k", "app_push_url": "w1", "duration_s": 99})
    assert plugin.host == "192.0.2.5" and plugin.duration_ms is None
    assert plugin.show_on_change is True and plugin.lock_to_app is False
    assert plugin.device_key() == "lametric_time:192.0.2.5"
    assert plugin._url("/x") == "https://192.0.2.5:4343/x"


def test_wrong_key_widget_or_url_fails_the_write(make_plugin, clock):
    assert not write(make_plugin(api_key="wrong"), "HI").success
    assert not write(make_plugin(app_push_url="zzz"), "HI").success
    assert not write(make_plugin(app_push_url="not a url"), "HI").success


def test_a_missing_clock_fails_the_write():
    plugin = build({"host": "127.0.0.1", "api_key": "k", "app_push_url": "w1"}, port=9)
    result = write(plugin, "HI")
    assert not result.success and not result.was_sent


def test_identify_shows_fiestaboard(make_plugin, clock):
    make_plugin().identify()
    assert clock.posted()[0]["model"]["frames"] == [{"text": "FiestaBoard"}]
