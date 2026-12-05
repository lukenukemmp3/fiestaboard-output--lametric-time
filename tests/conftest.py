"""Shared fixtures: a mock LaMetric TIME on loopback and plugins pointed at it.

The network fence (pytest-socket, ``--allow-hosts=127.0.0.1``) refuses
anything else, so no test can reach a real clock.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from plugins.lametric_time import LaMetricTime

from src.plugins.manifest import load_manifest

from .mock_lametric import API_KEY, APP_WIDGET, MockLaMetric

PLUGIN_DIR = Path(__file__).resolve().parent.parent
MANIFEST, _ERRORS = load_manifest(PLUGIN_DIR / "manifest.json")

#: The board's grid: 1 row x 9 columns of the 3x5 face on the 37 x 8 model.
ROWS, COLS = 1, 9


def build(config: dict, *, port: int | None = None) -> LaMetricTime:
    plugin = LaMetricTime("board-test", config)
    if MANIFEST is not None and MANIFEST.output is not None:
        plugin.bind_manifest(MANIFEST.output)
    plugin.CONNECT_TIMEOUT_S = 0.5
    plugin.READ_TIMEOUT_S = 0.5
    if port is not None:
        plugin.SCHEME = "http"
        plugin.PORT = port
    plugin.open()
    return plugin


@pytest.fixture
def clock():
    device = MockLaMetric().start()
    yield device
    device.stop()


@pytest.fixture
def make_plugin(clock):
    built: list[LaMetricTime] = []

    def factory(**config) -> LaMetricTime:
        config.setdefault("host", "127.0.0.1")
        config.setdefault("api_key", API_KEY)
        config.setdefault("app_push_url", APP_WIDGET)
        plugin = build(config, port=clock.port)
        built.append(plugin)
        return plugin

    yield factory
    for plugin in built:
        plugin.close()
