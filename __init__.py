"""LaMetric TIME output plugin for FiestaBoard.

Drives one LaMetric TIME over its local device API (``/api/v2``, HTTPS on
port 4343, HTTP Basic with the user ``dev`` and the device API key).

What the LaMetric documentation settles, and what follows from it:

- **The matrix is 37 x 8, but the API draws no pixels.** A page reaches the
  clock as a *notification* made of text frames, which the clock draws in its
  own font, in white, and scrolls when the text is wider than the screen.
  So this plugin sends text, not bitmaps: color tiles become spaces.
- **The board is one row of 9 characters.** The device model is the real
  37 x 8 matrix with FiestaBoard's 3x5 face, so core fits every page to
  1 x 9 before the plugin sees it. Each non-empty row becomes one frame.
- **Two targets.** *Notification* (default): one page, one notification.
  Before a new page is sent, the previous notification this board sent is
  dismissed (``DELETE``), so pages do not pile up in the clock's queue; a
  blank page only dismisses. *App*: the page is pushed to the user's own
  indicator app (created on developer.lametric.com) through its local push
  URL (``POST /api/v1/dev/widget/update/<package>/<version>`` with the app's
  ``X-Access-Token``), so it lives in the clock's rotation. With
  ``show_on_change`` the clock switches to the app after each push
  (``PUT /api/v2/device/apps/<package>/widgets/<id>/activate``).
- **The clock is told apart by ``GET /api/v2/device``.** ``model`` is
  ``"LM 37X8"`` (TIME before 2022) or ``"sa8"`` (TIME from 2022);
  ``"sa5"`` is a LaMetric SKY, which this plugin does not drive.

Sources:

- https://lametric-documentation.readthedocs.io/en/latest/reference-docs/device-notifications.html
- https://lametric-documentation.readthedocs.io/en/latest/reference-docs/device-state.html
- https://lametric-documentation.readthedocs.io/en/latest/reference-docs/device-authorization.html

All device traffic goes through ``self.http`` (core's fence, timeouts and
cancel token). Device failures come back as a failed :class:`WriteResult`,
never as an exception.
"""

from __future__ import annotations

import logging
import re
import warnings
from collections.abc import Sequence
from typing import Any

import requests

from src.plugins import (
    BoardToken,
    CancelToken,
    CellFrame,
    ConnectionCheck,
    OutputHostBlocked,
    OutputPluginBase,
    RichCellFrame,
    WriteResult,
    cells_from_codes,
)

logger = logging.getLogger(__name__)

__all__ = ["LaMetricError", "LaMetricTime", "frame_texts"]

# --- device facts ---------------------------------------------------------------------------

#: The local API: HTTPS with the clock's self-signed certificate.
SCHEME = "https"
PORT = 4343

#: HTTP Basic user name; the password is the device API key.
API_USER = "dev"

DEVICE_PATH = "/api/v2/device"
NOTIFICATIONS_PATH = "/api/v2/device/notifications"
APPS_PATH = "/api/v2/device/apps"
PUSH_PATH = "/api/v1/dev/widget/update"

TARGETS = ("notification", "app")
DEFAULT_TARGET = "notification"

#: The package and version in an indicator app's local push URL (or a bare package).
_PUSH_URL = re.compile(r"(?:/api/v1/dev/widget/update/)?(com\.lametric\.[A-Za-z0-9]+)(?:/(\d+))?/?\s*$")

#: ``model`` values of a LaMetric TIME, and of a SKY (not supported).
TIME_MODELS = frozenset({"LM 37X8", "sa8"})
SKY_MODELS = frozenset({"sa5"})

PRIORITIES = ("info", "warning", "critical")
DEFAULT_PRIORITY = "info"
DEFAULT_CYCLES = 1
MAX_CYCLES = 100

CONNECT_TIMEOUT_S = 3.0
READ_TIMEOUT_S = 5.0


class LaMetricError(OSError):
    """The clock answered, but not with success."""


class LaMetricStatusError(LaMetricError):
    """A non-2xx answer."""

    def __init__(self, status: int, detail: str = "") -> None:
        super().__init__(f"HTTP {status}" + (f": {detail}" if detail else ""))
        self.status = status


class _NoSetting(requests.exceptions.InvalidURL):
    """No address or no API key configured."""


def normalise_host(raw: Any) -> str:
    """The address as typed, without scheme, path or spaces."""
    host = str(raw or "").strip()
    for prefix in ("https://", "http://"):
        if host.lower().startswith(prefix):
            host = host[len(prefix):]
    return host.split("/", 1)[0].strip()


def _error_detail(response: requests.Response) -> str:
    """The clock's own error message, if it gave one (``{"errors": [{"message": ...}]}``)."""
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict):
        errors = body.get("errors")
        if isinstance(errors, list) and errors and isinstance(errors[0], dict):
            return str(errors[0].get("message") or "")
    return ""


def parse_push_url(raw: Any) -> tuple[str, str] | None:
    """``(package, version)`` from an app's local push URL, or ``None``.

    Takes the URL as developer.lametric.com shows it, or just the package
    (``com.lametric.<id>``, version 1).
    """
    match = _PUSH_URL.search(str(raw or "").strip())
    if match is None:
        return None
    return match.group(1), match.group(2) or "1"


def _token(cell: Any) -> BoardToken:
    """One cell as a board token: a rich cell as is, a 0-71 code projected."""
    return cell if isinstance(cell, BoardToken) else cells_from_codes([[int(cell)]])[0][0]


def _cell_text(cell: Any) -> str:
    """What the clock can draw for one cell: its character; a color tile is a space."""
    token = _token(cell)
    if token.type == "char":
        return token.value or " "
    return " "


def frame_texts(frame: Sequence[Sequence[Any]]) -> list[str]:
    """The page as the clock's text frames: one per non-empty row, trimmed."""
    texts = []
    for row in frame:
        text = "".join(_cell_text(cell) for cell in row).strip()
        if text:
            texts.append(text)
    return texts


class LaMetricTime(OutputPluginBase):
    """One LaMetric TIME on the local network."""

    plugin_id = "lametric_time"

    # Instance-overridable (tests talk plain HTTP to a loopback mock).
    SCHEME = SCHEME
    PORT = PORT
    CONNECT_TIMEOUT_S = CONNECT_TIMEOUT_S
    READ_TIMEOUT_S = READ_TIMEOUT_S

    def __init__(self, board_id: str | None, config: dict[str, Any]) -> None:
        super().__init__(board_id, config)
        self.host = normalise_host(self.config.get("host"))
        self.api_key = str(self.config.get("api_key") or "").strip()
        priority = self.config.get("priority")
        self.priority = priority if priority in PRIORITIES else DEFAULT_PRIORITY
        cycles = self.config.get("cycles")
        valid = isinstance(cycles, int) and not isinstance(cycles, bool) and 0 <= cycles <= MAX_CYCLES
        self.cycles = cycles if valid else DEFAULT_CYCLES
        target = self.config.get("target")
        self.target = target if target in TARGETS else DEFAULT_TARGET
        self.app = parse_push_url(self.config.get("app_push_url"))
        self.app_token = str(self.config.get("app_access_token") or "").strip()
        self.show_on_change = self.config.get("show_on_change") is True
        #: The app's widget id on this clock, for show on change.
        self._widget_id: str | None = None
        #: The id of the notification this board showed last, to dismiss it.
        self._shown_id: str | None = None

    # --- identity ----------------------------------------------------------------------------

    def device_key(self) -> str:
        return f"lametric_time:{self.host}" if self.host else super().device_key()

    def _url(self, path: str) -> str:
        return f"{self.SCHEME}://{self.host}:{self.PORT}{path}"

    # --- the device seam -----------------------------------------------------------------------

    def _request(
        self, method: str, path: str, *, json: Any = None, setup: bool = False, cancel: Any = None, token: str | None = None
    ) -> Any:
        """One request through ``self.http``; the clock's JSON answer (``None`` for none).

        Raises:
            requests.RequestException: no answer, no address or key, a fenced
                host (``OutputHostBlocked``) or a cancelled run.
            LaMetricStatusError: an answer that is not success.
        """
        if not self.host:
            raise _NoSetting("No clock address configured")
        extra: dict[str, Any] = {}
        if token is not None:
            # An indicator app's push: its own access token, no device key.
            extra["headers"] = {"X-Access-Token": token, "Accept": "application/json", "Cache-Control": "no-cache"}
        elif not self.api_key:
            raise _NoSetting("No API key configured")
        else:
            extra["auth"] = (API_USER, self.api_key)
        if json is not None:
            extra["json"] = json
        if cancel is not None:
            extra["cancel"] = cancel
        if self.SCHEME == "https":
            # The clock's certificate is self-signed.
            extra["verify"] = False
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            response = self.http.request(
                method, self._url(path), setup=setup, timeout=(self.CONNECT_TIMEOUT_S, self.READ_TIMEOUT_S), **extra
            )
        if not 200 <= response.status_code < 300:
            raise LaMetricStatusError(response.status_code, _error_detail(response))
        if not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            return None

    def notification_payload(self, texts: list[str]) -> dict[str, Any]:
        """A notification of *texts*, one frame each, with the board's priority and repeats."""
        return {
            "priority": self.priority,
            "icon_type": "none",
            "model": {
                "frames": [{"text": text} for text in texts],
                "cycles": self.cycles,
            },
        }

    def _dismiss(self, cancel: CancelToken | None) -> bool:
        """Dismiss this board's last notification; True when the clock took the request.

        A setup request: losing it never fails the write (the clock may
        already have dropped the notification on its own).
        """
        shown, self._shown_id = self._shown_id, None
        if shown is None:
            return False
        try:
            self._request("DELETE", f"{NOTIFICATIONS_PATH}/{shown}", setup=True, cancel=cancel)
        except Exception as exc:
            logger.debug("LaMetric %s: could not dismiss notification %s: %s", self.host, shown, exc)
            return False
        return True

    def app_payload(self, texts: list[str]) -> dict[str, Any]:
        """The app's frames for *texts*; a blank page is one blank frame."""
        return {"frames": [{"text": text, "index": i} for i, text in enumerate(texts or [" "])]}

    def _push(self, frame: Sequence[Sequence[Any]], cancel: CancelToken) -> WriteResult:
        if self.app is None:
            logger.warning("LaMetric %s: no valid app push URL configured", self.host or "(no address)")
            return WriteResult(False, False)
        if not self.app_token:
            logger.warning("LaMetric %s: no app access token configured", self.host or "(no address)")
            return WriteResult(False, False)
        package, version = self.app
        try:
            self._request(
                "POST", f"{PUSH_PATH}/{package}/{version}", json=self.app_payload(frame_texts(frame)),
                cancel=cancel, token=self.app_token,
            )
        except Exception as exc:
            logger.warning("LaMetric %s: app push failed: %s", self.host or "(no address)", exc)
            return WriteResult(False, False)
        if self.show_on_change:
            self._activate(cancel)
        return WriteResult(True, True)

    def _app_widget(self, cancel: CancelToken | None = None) -> str | None:
        """The id of the app's widget on this clock (``None``: not installed or no widget)."""
        if self._widget_id is None and self.app is not None:
            body = self._request("GET", f"{APPS_PATH}/{self.app[0]}", setup=True, cancel=cancel)
            widgets = body.get("widgets") if isinstance(body, dict) else None
            if isinstance(widgets, dict) and widgets:
                self._widget_id = str(next(iter(widgets)))
        return self._widget_id

    def _activate(self, cancel: CancelToken) -> None:
        """Switch the clock to the app (a setup request: losing it never fails the write)."""
        try:
            widget = self._app_widget(cancel)
            if widget is not None:
                self._request("PUT", f"{APPS_PATH}/{self.app[0]}/widgets/{widget}/activate", setup=True, cancel=cancel)
        except Exception as exc:
            self._widget_id = None
            logger.debug("LaMetric %s: could not switch to the app: %s", self.host, exc)

    def _show(self, frame: Sequence[Sequence[Any]], cancel: CancelToken) -> WriteResult:
        if self.target == "app":
            return self._push(frame, cancel)
        texts = frame_texts(frame)
        try:
            dismissed = self._dismiss(cancel)
            if not texts:
                return WriteResult(True, dismissed)
            body = self._request("POST", NOTIFICATIONS_PATH, json=self.notification_payload(texts), cancel=cancel)
        except Exception as exc:
            logger.warning("LaMetric %s: write failed: %s", self.host or "(no address)", exc)
            return WriteResult(False, False)
        success = body.get("success") if isinstance(body, dict) else None
        if isinstance(success, dict) and success.get("id") is not None:
            self._shown_id = str(success["id"])
        return WriteResult(True, True)

    # --- writes ---------------------------------------------------------------------------------

    def write(self, frame: CellFrame, *, native: Any, cancel: CancelToken) -> WriteResult:
        return self._show(frame, cancel)

    def write_cells(self, cells: RichCellFrame, *, native: Any, cancel: CancelToken) -> WriteResult:
        return self._show(cells, cancel)

    # --- probes ---------------------------------------------------------------------------------

    def identify(self) -> None:
        """Show "FiestaBoard" once on the clock."""
        payload = {"priority": "warning", "icon_type": "info", "model": {"frames": [{"text": "FiestaBoard"}], "cycles": 1}}
        self._request("POST", NOTIFICATIONS_PATH, json=payload, setup=True)

    def check_connection(self) -> ConnectionCheck:
        where = self.host or "the clock"
        try:
            body = self._request("GET", DEVICE_PATH, setup=True)
        except Exception as exc:
            return self._classify(exc)
        if not isinstance(body, dict):
            return self._failed(
                "bad_response", f"{where} answered, but not like a LaMetric.", "the device state is not a JSON object",
                "Check that this address is your LaMetric TIME.",
            )
        model = body.get("model")
        if model in SKY_MODELS:
            return self._failed(
                "bad_response", f"{where} is a LaMetric SKY, not a TIME.", f"model {model!r}",
                "This display is only for the LaMetric TIME.",
            )
        if model not in TIME_MODELS:
            return self._failed(
                "bad_response", f"{where} answered, but not like a LaMetric TIME.",
                f"model {model!r}" if model is not None else "no model",
                "Check that this address is your LaMetric TIME.",
            )
        details = {key: body[key] for key in ("name", "model", "os_version", "mode") if key in body}
        name = f" “{body['name']}”" if body.get("name") else ""
        version = f" (firmware {body['os_version']})" if body.get("os_version") else ""
        message = f"Connected to the LaMetric TIME{name} at {where}{version}."
        if self.target == "app":
            app = self._check_app()
            if app is not None:
                return app
            details["app"] = self.app[0]
            message += f" The app {self.app[0]} is installed."
        return ConnectionCheck(success=True, message=message, details=details)

    def _check_app(self) -> ConnectionCheck | None:
        """The failed check for the App target's settings, or ``None`` when the app is there."""
        if self.app is None:
            return self._failed(
                "bad_response", "The app push URL is missing or not a LaMetric push URL.", "no package in the push URL",
                "Copy the local push URL of your indicator app from developer.lametric.com.",
            )
        if not self.app_token:
            return self._failed(
                "auth", "No app access token is set.", "no access token",
                "Copy the access token of your indicator app from developer.lametric.com.",
            )
        self._widget_id = None
        try:
            widget = self._app_widget()
        except LaMetricStatusError as exc:
            if exc.status == 404:
                return self._failed(
                    "bad_response", f"The app {self.app[0]} is not installed on the clock.", str(exc),
                    "Install your indicator app on the clock with the LaMetric app.",
                )
            return self._classify(exc)
        except Exception as exc:
            return self._classify(exc)
        if widget is None:
            return self._failed(
                "bad_response", f"The app {self.app[0]} has no widget on the clock.", "no widgets",
                "Add the app to the clock in the LaMetric app.",
            )
        return None

    def _classify(self, exc: Exception) -> ConnectionCheck:
        where = self.host or "the clock"
        if isinstance(exc, OutputHostBlocked):
            return ConnectionCheck.blocked(self.host)
        if isinstance(exc, _NoSetting):
            if not self.host:
                return self._failed("unreachable", "No clock address is set.", str(exc), "Enter the clock's IP address.")
            return self._failed("auth", "No API key is set.", str(exc), "Enter the device API key from the LaMetric app.")
        if isinstance(exc, (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError)):
            return self._failed(
                "unreachable", f"Could not connect to {where}.", str(exc),
                "Check the address: the LaMetric app shows it under the device's Wi-Fi settings.",
                "Make sure the clock is on and on the same network as FiestaBoard.",
            )
        if isinstance(exc, requests.exceptions.Timeout):
            return self._failed("timeout", f"{where} accepted the connection but did not answer.", str(exc), "Restart the clock and try again.")
        if isinstance(exc, LaMetricStatusError):
            if exc.status in (401, 403):
                return self._failed(
                    "auth", f"{where} refused the API key.", str(exc),
                    "Copy the key again from the LaMetric app: Device → Settings → Device API Key.",
                )
            failure = "server_error" if exc.status >= 500 else "unexpected_status"
            return self._failed(failure, f"{where} answered with {exc}.", str(exc), "Check that this address is your LaMetric TIME.")
        return self._failed("unreachable", f"Could not reach {where}.", str(exc), "Check the address.")

    @staticmethod
    def _failed(failure: Any, message: str, error: str, *steps: str) -> ConnectionCheck:
        return ConnectionCheck(success=False, message=message, failure=failure, error=error, troubleshooting=steps)
