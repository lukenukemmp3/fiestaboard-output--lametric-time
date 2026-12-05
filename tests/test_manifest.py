"""The manifest and the device data agree with what the plugin does."""

from __future__ import annotations

from src.outputs.geometry import model_cell_grid

from .conftest import _ERRORS, COLS, MANIFEST, ROWS


def test_the_manifest_loads_as_an_output_plugin():
    assert _ERRORS == []
    assert MANIFEST.id == "lametric_time"
    assert MANIFEST.plugin_type == "output"


def test_the_capabilities():
    caps = MANIFEST.output.capabilities
    assert caps.technology == "led_matrix"
    assert caps.delivery == "push"
    assert caps.animation == "none"
    assert caps.device_models == ("lametric_time",)
    assert caps.read_back.supported is True


def test_the_model_is_the_37_by_8_matrix_with_one_row_of_nine():
    model = MANIFEST.output.model(0)
    assert model["geometry"] == {"kind": "pixels", "width": 37, "height": 8}
    assert model_cell_grid(model) == (ROWS, COLS) == (1, 9)


def test_the_api_key_is_a_secret():
    props = MANIFEST.output.settings_schema["properties"]
    assert props["api_key"]["secret"] is True
    assert MANIFEST.output.settings_schema["required"] == ["host", "api_key", "app_push_url"]
