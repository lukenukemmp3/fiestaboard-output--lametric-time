"""Pages become notifications on the clock."""

from __future__ import annotations

from plugins.lametric_time import LaMetricTime, frame_texts

from src.plugins import BoardToken, CancelToken, cells_from_codes

from .conftest import build


def codes(text: str) -> list[int]:
    alphabet = " ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890"
    return [alphabet.index(ch) for ch in text]


def test_rows_become_trimmed_text_frames_and_tiles_spaces():
    assert frame_texts([codes("  HALLO  ")]) == ["HALLO"]
    assert frame_texts([[1, 63, 2]]) == ["A B"]
    assert frame_texts([codes("         "), codes("ZWEI")]) == ["ZWEI"]
    rich = [[BoardToken("char", value="h"), BoardToken("color", code="64"), BoardToken("char", value="i")]]
    assert frame_texts(rich) == ["h i"]


def test_a_page_is_one_notification(make_plugin, clock):
    plugin = make_plugin()
    result = plugin.write([codes("TOR 2 1")], native=None, cancel=CancelToken())
    assert result.success and result.was_sent
    assert clock.posted() == [
        {"priority": "info", "icon_type": "none", "model": {"frames": [{"text": "TOR 2 1"}], "cycles": 1}}
    ]


def test_rich_cells_take_the_same_path(make_plugin, clock):
    plugin = make_plugin()
    result = plugin.write_cells(cells_from_codes([codes("HI")]), native=None, cancel=CancelToken())
    assert result.success and result.was_sent
    assert clock.posted()[0]["model"]["frames"] == [{"text": "HI"}]


def test_the_next_page_dismisses_the_previous_notification(make_plugin, clock):
    plugin = make_plugin()
    plugin.write([codes("EINS")], native=None, cancel=CancelToken())
    plugin.write([codes("ZWEI")], native=None, cancel=CancelToken())
    assert clock.deleted() == ["1"]
    assert list(clock.notifications) == ["2"]


def test_a_dismiss_the_clock_refuses_does_not_fail_the_write(make_plugin, clock):
    plugin = make_plugin()
    plugin.write([codes("EINS")], native=None, cancel=CancelToken())
    clock.notifications.clear()  # dismissed on the clock itself
    result = plugin.write([codes("ZWEI")], native=None, cancel=CancelToken())
    assert result.success and result.was_sent
    assert len(clock.posted()) == 2


def test_a_blank_page_only_dismisses(make_plugin, clock):
    plugin = make_plugin()
    plugin.write([codes("EINS")], native=None, cancel=CancelToken())
    result = plugin.write([[0] * 9], native=None, cancel=CancelToken())
    assert result.success and result.was_sent
    assert len(clock.posted()) == 1 and clock.notifications == {}
    again = plugin.write([[0] * 9], native=None, cancel=CancelToken())
    assert again.success and not again.was_sent


def test_priority_and_repeats_come_from_the_settings(make_plugin, clock):
    plugin = make_plugin(priority="critical", cycles=0)
    plugin.write([codes("ALARM")], native=None, cancel=CancelToken())
    posted = clock.posted()[0]
    assert posted["priority"] == "critical" and posted["model"]["cycles"] == 0


def test_bad_settings_fall_back_to_the_defaults():
    plugin = LaMetricTime("b", {"host": " http://192.0.2.5/ ", "api_key": "k", "priority": "loud", "cycles": 999})
    assert plugin.host == "192.0.2.5"
    assert plugin.priority == "info" and plugin.cycles == 1
    assert plugin.device_key() == "lametric_time:192.0.2.5"
    assert plugin._url("/x") == "https://192.0.2.5:4343/x"


def test_a_wrong_api_key_fails_the_write(make_plugin, clock):
    plugin = make_plugin(api_key="wrong")
    result = plugin.write([codes("HI")], native=None, cancel=CancelToken())
    assert not result.success and not result.was_sent


def test_a_missing_clock_fails_the_write():
    plugin = build({"host": "127.0.0.1", "api_key": "k"}, port=9)
    result = plugin.write([codes("HI")], native=None, cancel=CancelToken())
    assert not result.success and not result.was_sent


def test_identify_shows_fiestaboard(make_plugin, clock):
    make_plugin().identify()
    assert clock.posted()[0]["model"]["frames"] == [{"text": "FiestaBoard"}]
