"""Icons: the Preset Manager's preset icon for its page, else the default icon."""

from __future__ import annotations

import json

import pytest
from plugins.lametric_time import lametric_icon

from src.plugins import CancelToken

from .mock_lametric import APP_WIDGET
from .test_writes import codes


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("FIESTABOARD_DATA_DIR", str(tmp_path))
    return tmp_path


def preset_state(data_dir, **state):
    folder = data_dir / "preset_manager"
    folder.mkdir(parents=True, exist_ok=True)
    base = {"type": "preset", "key": "tor", "device": "lametric_time", "lines": ["   TOR   "], "icon": "i2867"}
    (folder / "state.json").write_text(json.dumps({**base, **state}), encoding="utf-8")


def frames(clock):
    return clock.app_frames[APP_WIDGET]["frames"]


def test_icons_parse():
    assert lametric_icon("2867") == "i2867" and lametric_icon(" A12 ") == "a12"
    assert lametric_icon("x1") is None and lametric_icon("") is None and lametric_icon(None) is None


def test_the_preset_icon_goes_with_its_page(make_plugin, clock, data_dir):
    preset_state(data_dir)
    make_plugin(default_icon="a99").write([codes("   TOR   ")], native=None, cancel=CancelToken())
    assert frames(clock) == [{"text": "TOR", "index": 0, "icon": "i2867"}]


def test_markup_in_preset_lines_is_ignored(make_plugin, clock, data_dir):
    preset_state(data_dir, lines=["{63} TOR {red}"])
    make_plugin().write([[63, 0, 20, 15, 18, 0, 63, 0, 0]], native=None, cancel=CancelToken())
    assert frames(clock)[0]["icon"] == "i2867"


def test_another_page_gets_the_default_icon(make_plugin, clock, data_dir):
    preset_state(data_dir)
    make_plugin(default_icon="a99").write([codes("WETTER")], native=None, cancel=CancelToken())
    assert frames(clock)[0]["icon"] == "a99"


def test_a_vestaboard_preset_or_no_icon_falls_back(make_plugin, clock, data_dir):
    preset_state(data_dir, device="vestaboard_flagship")
    make_plugin(default_icon="5").write([codes("TOR")], native=None, cancel=CancelToken())
    assert frames(clock)[0]["icon"] == "i5"
    preset_state(data_dir, icon="")
    make_plugin().write([codes("TOR")], native=None, cancel=CancelToken())
    assert "icon" not in frames(clock)[0]


def test_no_preset_manager_data_means_no_icon(make_plugin, clock, data_dir):
    make_plugin().write([codes("TOR")], native=None, cancel=CancelToken())
    assert "icon" not in frames(clock)[0]
    (data_dir / "preset_manager").mkdir()
    (data_dir / "preset_manager" / "state.json").write_text("{broken", encoding="utf-8")
    make_plugin().write([codes("TOR")], native=None, cancel=CancelToken())
    assert "icon" not in frames(clock)[0]


def test_a_blank_page_has_no_preset_icon(make_plugin, clock, data_dir):
    preset_state(data_dir)
    make_plugin().write([[0] * 9], native=None, cancel=CancelToken())
    assert "icon" not in frames(clock)[0]
