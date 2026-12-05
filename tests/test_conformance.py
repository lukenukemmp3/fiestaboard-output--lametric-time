"""FiestaBoard core's output-plugin conformance suite, run against this plugin."""

from __future__ import annotations

from plugins.lametric_time import LaMetricTime

from src.outputs.conformance import OutputConformanceSuite

from .conftest import PLUGIN_DIR


def make_plugin(board_id, config, transport):
    # The suite routes self.http to its fake device itself.
    return LaMetricTime(board_id, config)


def test_the_plugin_is_conformant():
    report = OutputConformanceSuite(
        plugin_dir=PLUGIN_DIR,
        factory=make_plugin,
        config={"host": "192.0.2.10", "api_key": "s3cret-api-key", "app_push_url": "abc123"},
    ).assert_conformant()
    assert all(rule.startswith("sequence") for rule in report.skipped), report.skipped


def test_the_plugin_is_conformant_when_locked():
    report = OutputConformanceSuite(
        plugin_dir=PLUGIN_DIR,
        factory=make_plugin,
        config={"host": "192.0.2.10", "api_key": "s3cret-api-key", "app_push_url": "abc123", "lock_to_app": True},
    ).assert_conformant()
    assert all(rule.startswith("sequence") for rule in report.skipped), report.skipped
