"""Read-back: what the clock shows, as the board's 1 x 9 grid."""

from __future__ import annotations

import time

from plugins.lametric_time import app_label

from src.plugins import CancelToken, text_to_board_array

from .mock_lametric import APP_PACKAGE, APP_WIDGET
from .test_writes import codes


def grid(text: str) -> list[list[int]]:
    return text_to_board_array(text, rows=1, cols=9)


def test_the_clock_app_reads_as_the_time(make_plugin, clock):
    assert make_plugin().read_current() == grid(time.strftime("%H:%M").center(9))


def test_another_app_reads_as_its_name(make_plugin, clock):
    clock.visible = ("com.lametric.weather", "w1")
    assert make_plugin().read_current() == grid("WEATHER".center(9))


def test_app_labels():
    assert app_label("com.lametric.radio") == "RADIO"
    assert app_label("com.lametric.9c9ce9addfcecb125312d6117") == "APP"
    assert app_label(APP_PACKAGE) == "MY DATA"


def test_our_notification_reads_as_the_frame_core_sent(make_plugin, clock):
    plugin = make_plugin()
    frame = [codes("HALLO    ")]
    plugin.write(frame, native=None, cancel=CancelToken())
    assert plugin.read_current() == frame


def test_rich_cells_read_back_as_codes(make_plugin, clock):
    from src.plugins import cells_from_codes

    plugin = make_plugin()
    plugin.write_cells(cells_from_codes([[8, 9, 63, 0, 0, 0, 0, 0, 0]]), native=None, cancel=CancelToken())
    assert plugin.read_current() == [[8, 9, 63, 0, 0, 0, 0, 0, 0]]


def test_once_our_notification_is_gone_the_app_shows(make_plugin, clock):
    plugin = make_plugin()
    plugin.write([codes("HALLO")], native=None, cancel=CancelToken())
    clock.notifications.clear()
    clock.visible = ("com.lametric.radio", "r1")
    assert plugin.read_current() == grid("RADIO".center(9))


def test_another_notification_reads_as_its_text(make_plugin, clock):
    clock.notifications["99"] = {"model": {"frames": [{"text": "Post  da"}]}}
    assert make_plugin().read_current() == grid("POST DA".center(9))


def test_our_app_reads_as_the_frame_core_sent(make_plugin, clock):
    plugin = make_plugin(target="app", app_push_url=APP_WIDGET, show_on_change=True)
    frame = [codes("TOR")]
    plugin.write(frame, native=None, cancel=CancelToken())
    assert clock.visible == (APP_PACKAGE, APP_WIDGET)
    assert plugin.read_current() == frame


def test_nothing_visible_or_no_answer_reads_nothing(make_plugin, clock):
    clock.visible = None
    assert make_plugin().read_current() is None
    assert make_plugin(api_key="wrong").read_current() is None
