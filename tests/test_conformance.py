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
        config={"host": "192.0.2.10", "api_key": "s3cret-api-key"},
    ).assert_conformant()
    assert all(rule.startswith("sequence") for rule in report.skipped), report.skipped


def test_the_app_target_is_conformant():
    report = OutputConformanceSuite(
        plugin_dir=PLUGIN_DIR,
        factory=make_plugin,
        config={
            "host": "192.0.2.10",
            "api_key": "s3cret-api-key",
            "target": "app",
            "app_push_url": "https://192.0.2.10:4343/api/v1/dev/widget/update/com.lametric.abc123/1",
            "app_access_token": "s3cret-app-token",
            "show_on_change": True,
        },
    ).assert_conformant()
    assert all(rule.startswith("sequence") for rule in report.skipped), report.skipped
