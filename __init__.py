"""LaMetric TIME output plugin for FiestaBoard.

Drives one LaMetric TIME over its local device API (``/api/v2``, HTTPS on
port 4343, HTTP Basic with the user ``dev`` and the device API key).

What the LaMetric documentation settles, and what follows from it:

- **The matrix is 37 x 8, but the API draws no pixels.** A page reaches the
  clock as text frames, which the clock draws in its own font, in white,
  centred, and scrolls when the text is wider than the screen. So this plugin
  sends text, not bitmaps: color tiles become spaces.
- **The board is one row of 9 characters.** The device model is the real
  37 x 8 matrix with FiestaBoard's 3x5 face, so core fits every page to
  1 x 9 before the plugin sees it. Each non-empty row becomes one frame.
- **The board is a "My Data DIY" app.** The user adds the app on the clock
  and sets it to HTTP Push in the LaMetric app; each page is pushed to it
  (``POST /api/v2/widget/update/com.lametric.diy.devwidget/<widget>``, the
  device API key, LaMetric's frames JSON), so FiestaBoard's schedule decides
  what the app shows.
- **Lock or switch.** Kiosk mode (``PUT /api/v2/device`` ``{"mode": "kiosk"}``,
  API 2.3.1) locks the clock to the app *on screen* and refuses other
  notifications (HTTP 400; tried on a TIME sa8, firmware 3.2.8). So with
  ``lock_to_app`` the plugin unlocks (``mode: auto``), switches to the app
  (``PUT /api/v2/device/apps/<package>/widgets/<widget>/activate``) and locks
  again, and its device poll (about every 30 s) locks again whenever the
  clock is not in kiosk mode on the app. With the option off, a clock found
  locked on the app is set back to ``auto`` once. Without the lock,
  ``show_on_change`` only switches to the app after each push.
- **Icons.** A frame carries an icon (``"icon": "i2867"``): the preset's
  LaMetric icon, when the page is the Preset Manager's current LaMetric
  preset (its ``<data>/preset_manager/state.json``: ``device``
  ``lametric_time``, same text), else the display's default icon, else none.
- **Read-back shows what the clock shows.** ``read_current`` asks the clock
  for a notification on screen (``GET /api/v2/device/notifications/current``)
  and, when there is none, for the visible app (``GET /api/v2/device/apps``,
  ``widgets.*.visible``, API 2.3.0). The board's own app reads back as exactly
  the frame core sent (so it never looks like an outside write); a
  notification as its text; the clock app as the time; any other app as its
  name, centred like the clock centres.
- **The clock is told apart by ``GET /api/v2/device``.** ``model`` is
  ``"LM 37X8"`` (TIME before 2022) or ``"sa8"`` (TIME from 2022);
  ``"sa5"`` is a LaMetric SKY, which this plugin does not drive.

Sources:

- https://help.lametric.com/support/solutions/articles/6000225467-my-data-diy (frames JSON)
- https://lametric-documentation.readthedocs.io/en/latest/reference-docs/device-apps.html
- https://lametric-documentation.readthedocs.io/en/latest/reference-docs/device-state.html
- https://lametric-documentation.readthedocs.io/en/latest/reference-docs/device-authorization.html

All device traffic goes through ``self.http`` (core's fence, timeouts and
cancel token). Device failures come back as a failed :class:`WriteResult`,
never as an exception.
"""

from __future__ import annotations

import json
import logging
import re
import time
import warnings
from collections.abc import Sequence
from typing import Any

import requests

from src.plugins import (
    ActionOutcome,
    BoardToken,
    CancelToken,
    CellFrame,
    ConnectionCheck,
    OutputHostBlocked,
    OutputPluginBase,
    RichCellFrame,
    WriteResult,
    cells_from_codes,
    text_to_board_array,
)

try:
    from src.plugins import DevicePoll  # noqa: F401  (a core without poll_device never polls)
except ImportError:  # pragma: no cover
    DevicePoll = None  # type: ignore[assignment,misc]

try:
    from src.paths import get_data_dir
except ImportError:  # pragma: no cover - a core without it has no Preset Manager data to read
    get_data_dir = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

__all__ = ["LaMetricError", "LaMetricTime", "app_label", "frame_texts", "parse_push_url"]

# --- device facts ---------------------------------------------------------------------------

#: The local API: HTTPS with the clock's self-signed certificate.
SCHEME = "https"
PORT = 4343

#: HTTP Basic user name; the password is the device API key.
API_USER = "dev"

API_PATH = "/api/v2"
DEVICE_PATH = "/api/v2/device"
#: Kiosk mode (``PUT /api/v2/device`` ``mode``) needs this API version.
KIOSK_API = (2, 3, 1)
NOTIFICATIONS_PATH = "/api/v2/device/notifications"
CURRENT_NOTIFICATION_PATH = "/api/v2/device/notifications/current"
APPS_PATH = "/api/v2/device/apps"
PUSH_PATH = "/api/v2/widget/update"
DIY_PACKAGE = "com.lametric.diy.devwidget"
CLOCK_PACKAGE = "com.lametric.clock"
KIOSK = "kiosk"
AUTO = "auto"

#: The package and widget in a My Data DIY app's push URL, or a bare widget id.
_PUSH_URL = re.compile(r"/widget/update/([A-Za-z0-9._-]+)/([A-Za-z0-9_-]+)/?(?:[?#].*)?$")
_WIDGET_ID = re.compile(r"^[A-Za-z0-9_-]+$")

#: ``model`` values of a LaMetric TIME, and of a SKY (not supported).
TIME_MODELS = frozenset({"LM 37X8", "sa8"})
SKY_MODELS = frozenset({"sa5"})

#: A frame's ``duration`` (ms) is at most 10 s, and only for text that does not scroll.
MAX_DURATION_S = 10

#: A LaMetric icon: i<id> (static), a<id> (animated) or the bare id (static).
_ICON = re.compile(r"^\s*([ia]?)(\d+)\s*$", re.IGNORECASE)
#: Colour and character markers in the Preset Manager's rendered lines.
_MARKUP = re.compile(r"\{[a-z0-9]+\}", re.IGNORECASE)
PRESET_MANAGER = "preset_manager"

#: Names for apps whose package does not read well.
APP_NAMES = {DIY_PACKAGE: "MY DATA"}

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
    """``(package, widget)`` from the push URL a My Data DIY app shows, or ``None``.

    Takes the whole URL (``http://<ip>:8080/api/v2/widget/update/com.lametric.diy.devwidget/<widget>``)
    or just the widget id (its last part).
    """
    text = str(raw or "").strip()
    match = _PUSH_URL.search(text)
    if match is not None:
        return match.group(1), match.group(2)
    if _WIDGET_ID.match(text):
        return DIY_PACKAGE, text
    return None


def api_version(raw: Any) -> tuple[int, ...] | None:
    """``"2.3.1"`` as ``(2, 3, 1)``; ``None`` for anything else."""
    parts = str(raw or "").strip().split(".")
    if not parts or not all(p.isdigit() for p in parts):
        return None
    return tuple(int(p) for p in parts)


def app_label(package: str) -> str:
    """A short name for an app on the clock: its package's last part, else "APP"."""
    if package in APP_NAMES:
        return APP_NAMES[package]
    last = package.rsplit(".", 1)[-1]
    if not last.isalpha() or len(last) > 9:
        return "APP"
    return last.upper()


def lametric_icon(raw: Any) -> str | None:
    """``"2867"`` / ``"i2867"`` / ``"A12"`` as ``"i2867"`` / ``"i2867"`` / ``"a12"``; anything else ``None``."""
    match = _ICON.match(str(raw or ""))
    return f"{(match.group(1) or 'i').lower()}{match.group(2)}" if match else None


def _plain(text: str) -> str:
    return " ".join(text.upper().split())


def preset_icon(texts: list[str]) -> str | None:
    """The icon of the Preset Manager's current LaMetric preset, when *texts* is its page."""
    if get_data_dir is None:
        return None
    try:
        state = json.loads((get_data_dir() / PRESET_MANAGER / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(state, dict) or state.get("device") != "lametric_time" or not state.get("icon"):
        return None
    lines = [_plain(_MARKUP.sub(" ", str(line))) for line in state.get("lines") or []]
    if [line for line in lines if line] != [_plain(t) for t in texts]:
        return None
    return lametric_icon(state["icon"])


def widget_title(info: Any) -> str:
    """The name the user gave a widget in the LaMetric app (``settings._title``), or ""."""
    settings = info.get("settings") if isinstance(info, dict) else None
    title = settings.get("_title") if isinstance(settings, dict) else None
    return " ".join(str(title).split()) if title else ""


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
    """One LaMetric TIME on the local network, showing one My Data DIY app."""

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
        self.app = parse_push_url(self.config.get("app_widget") or self.config.get("app_push_url"))
        self.lock_to_app = self.config.get("lock_to_app") is True
        self.show_on_change = self.config.get("show_on_change", True) is not False
        duration = self.config.get("duration_s")
        valid = isinstance(duration, int) and not isinstance(duration, bool) and 1 <= duration <= MAX_DURATION_S
        self.duration_ms = duration * 1000 if valid else None
        self.default_icon = lametric_icon(self.config.get("default_icon"))
        #: The clock was switched to the app and locked since the last sign it left.
        self._locked = False
        #: With the lock off: the poll has looked once for a lock to undo.
        self._unlock_checked = False
        #: The last frame core sent, as 0-71 codes (what read-back reports
        #: while the clock shows the app).
        self._sent: list[list[int]] | None = None

    # --- identity ----------------------------------------------------------------------------

    def device_key(self) -> str:
        return f"lametric_time:{self.host}" if self.host else super().device_key()

    def _url(self, path: str) -> str:
        return f"{self.SCHEME}://{self.host}:{self.PORT}{path}"

    # --- the device seam -----------------------------------------------------------------------

    def _request(self, method: str, path: str, *, json: Any = None, setup: bool = False, cancel: Any = None) -> Any:
        """One request through ``self.http``; the clock's JSON answer (``None`` for none).

        Raises:
            requests.RequestException: no answer, no address or key, a fenced
                host (``OutputHostBlocked``) or a cancelled run.
            LaMetricStatusError: an answer that is not success.
        """
        if not self.host:
            raise _NoSetting("No clock address configured")
        if not self.api_key:
            raise _NoSetting("No API key configured")
        extra: dict[str, Any] = {"auth": (API_USER, self.api_key)}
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

    # --- writes ---------------------------------------------------------------------------------

    def app_payload(self, texts: list[str]) -> dict[str, Any]:
        """The app's frames for *texts* (a blank page is one blank frame), with the icon."""
        icon = (preset_icon(texts) if texts else None) or self.default_icon
        frames = []
        for i, text in enumerate(texts or [" "]):
            frame: dict[str, Any] = {"text": text, "index": i}
            if icon is not None:
                frame["icon"] = icon
            if self.duration_ms is not None:
                frame["duration"] = self.duration_ms
            frames.append(frame)
        return {"frames": frames}

    def _show(self, frame: Sequence[Sequence[Any]], cancel: CancelToken) -> WriteResult:
        if self.app is None:
            logger.warning("LaMetric %s: no app configured", self.host or "(no address)")
            return WriteResult(False, False)
        package, widget = self.app
        try:
            self._request("POST", f"{PUSH_PATH}/{package}/{widget}", json=self.app_payload(frame_texts(frame)), cancel=cancel)
        except Exception as exc:
            logger.warning("LaMetric %s: app push failed: %s", self.host or "(no address)", exc)
            return WriteResult(False, False)
        self._sent = [[int(_token(cell).flap_code) for cell in row] for row in frame]
        if self.lock_to_app:
            if not self._locked:
                self._lock(cancel)
        elif self.show_on_change:
            self._activate(cancel)
        return WriteResult(True, True)

    def _activate(self, cancel: CancelToken | None) -> bool:
        """Switch the clock to the app (a setup request: losing it never fails the write)."""
        package, widget = self.app
        try:
            self._request("PUT", f"{APPS_PATH}/{package}/widgets/{widget}/activate", setup=True, cancel=cancel)
        except Exception as exc:
            logger.debug("LaMetric %s: could not switch to the app: %s", self.host, exc)
            return False
        return True

    def _set_mode(self, mode: str, cancel: CancelToken | None) -> bool:
        """``PUT /api/v2/device`` ``{"mode": mode}`` (a setup request)."""
        try:
            self._request("PUT", DEVICE_PATH, json={"mode": mode}, setup=True, cancel=cancel)
        except Exception as exc:
            logger.warning("LaMetric %s: could not set mode %s: %s", self.host, mode, exc)
            return False
        return True

    def _lock(self, cancel: CancelToken | None) -> bool:
        """Unlock, switch to the app, lock: kiosk mode locks whatever is on screen."""
        self._locked = self._set_mode(AUTO, cancel) and self._activate(cancel) and self._set_mode(KIOSK, cancel)
        return self._locked

    def _visible(self, apps: Any) -> tuple[str, str, Any] | None:
        """``(package, widget, info)`` of the widget on screen in a ``GET /api/v2/device/apps`` answer."""
        visible = None
        for package, app in apps.items() if isinstance(apps, dict) else ():
            widgets = app.get("widgets") if isinstance(app, dict) else None
            for widget, info in widgets.items() if isinstance(widgets, dict) else ():
                if isinstance(info, dict) and info.get("visible") is True:
                    visible = (package, str(widget), info)
        return visible

    def poll_device(self) -> Any:
        """Core's between-writes look at the clock: keep the lock (or undo ours).

        With ``lock_to_app``: lock again when the clock is not in kiosk mode
        on the app. Without it: a clock locked on the app was locked by this
        plugin, so set it back to ``auto`` (once). Never raises; reports
        nothing to core (the read-back poll says what the clock shows).
        """
        if self.app is None or not self.host or (not self.lock_to_app and self._unlock_checked):
            return None
        try:
            mode = (self._request("GET", DEVICE_PATH, setup=True) or {}).get("mode")
            visible = self._visible(self._request("GET", APPS_PATH, setup=True))
        except Exception as exc:
            logger.debug("LaMetric %s: device poll failed: %s", self.host, exc)
            return None
        on_app = visible is not None and visible[:2] == self.app
        if self.lock_to_app:
            if not (mode == KIOSK and on_app):
                logger.info("LaMetric %s: locking the clock to the app again", self.host)
                self._lock(None)
        else:
            self._unlock_checked = True
            if mode == KIOSK and on_app:
                logger.info("LaMetric %s: lock turned off; back to automatic rotation", self.host)
                self._set_mode(AUTO, None)
        return None

    def write(self, frame: CellFrame, *, native: Any, cancel: CancelToken) -> WriteResult:
        return self._show(frame, cancel)

    def write_cells(self, cells: RichCellFrame, *, native: Any, cancel: CancelToken) -> WriteResult:
        return self._show(cells, cancel)

    # --- read-back ------------------------------------------------------------------------------

    def _grid(self) -> tuple[int, int]:
        geometry = getattr(self, "board_geometry", None)
        if isinstance(geometry, tuple) and len(geometry) == 2:
            return geometry
        return 1, 9

    def _centred(self, text: str) -> list[list[int]]:
        """*text* as the board's grid, centred on the first row like the clock does."""
        rows, cols = self._grid()
        line = " ".join(text.split())[:cols].center(cols)
        return text_to_board_array(line, rows=rows, cols=cols)

    def read_current(self) -> CellFrame | None:
        """What the clock shows now (see the module notes); ``None`` when it cannot be read."""
        try:
            current = self._request("GET", CURRENT_NOTIFICATION_PATH, setup=True)
            if isinstance(current, dict) and current:
                frames = (current.get("model") or {}).get("frames") or []
                texts = [str(f.get("text") or "") for f in frames if isinstance(f, dict)]
                return self._centred(next((t for t in texts if t.strip()), ""))
            apps = self._request("GET", APPS_PATH, setup=True)
        except Exception as exc:
            logger.debug("LaMetric %s: read-back failed: %s", self.host, exc)
            return None
        visible = self._visible(apps)
        if visible is None:
            return None
        if visible[:2] == self.app:
            return self._sent
        # The clock left the app: lock it again on the next write.
        self._locked = False
        if visible[0] == CLOCK_PACKAGE:
            return self._centred(time.strftime("%H:%M"))
        return self._centred(widget_title(visible[2]) or app_label(visible[0]))

    # --- probes ---------------------------------------------------------------------------------

    def action_find_apps(self, inputs: dict[str, Any]) -> ActionOutcome:
        """"Find my apps": the My Data DIY apps on the clock, for the App picker."""
        try:
            body = self._request("GET", f"{APPS_PATH}/{DIY_PACKAGE}", setup=True)
        except LaMetricStatusError as exc:
            if exc.status == 404:
                return ActionOutcome(
                    status="error", message="The clock has no My Data DIY app.",
                    guidance=("Add the My Data DIY app to the clock in the LaMetric app and set it to HTTP Push.",),
                )
            check = self._classify(exc)
            return ActionOutcome(status="error", message=check.message, guidance=tuple(check.troubleshooting or ()))
        except Exception as exc:
            check = self._classify(exc)
            return ActionOutcome(status="error", message=check.message, guidance=tuple(check.troubleshooting or ()))
        widgets = body.get("widgets") if isinstance(body, dict) else None
        found = []
        for widget, info in (widgets or {}).items() if isinstance(widgets, dict) else ():
            index = info.get("index") if isinstance(info, dict) else None
            number = f" {index + 1}" if isinstance(index, int) and not isinstance(index, bool) else ""
            name = widget_title(info) or f"My Data DIY{number}"
            shown = " (on screen)" if isinstance(info, dict) and info.get("visible") is True else ""
            found.append({
                "ip": self.host, "port": self.PORT, "app_widget": str(widget),
                "label": f"{name} · {str(widget)[:8]}…{shown}",
            })
        if not found:
            return ActionOutcome(
                status="error", message="The clock has no My Data DIY app.",
                guidance=("Add the My Data DIY app to the clock in the LaMetric app and set it to HTTP Push.",),
            )
        noun = "app" if len(found) == 1 else "apps"
        return ActionOutcome(message=f"Found {len(found)} My Data DIY {noun}.", devices=tuple(found))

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
        app = self._check_app()
        if app is not None:
            return app
        details = {key: body[key] for key in ("name", "model", "os_version", "mode") if key in body}
        details["app_widget"] = self.app[1]
        name = f" “{body['name']}”" if body.get("name") else ""
        version = f" (firmware {body['os_version']})" if body.get("os_version") else ""
        message = f"Connected to the LaMetric TIME{name} at {where}{version}. The app is installed."
        try:
            api = (self._request("GET", API_PATH, setup=True) or {}).get("api_version")
        except Exception:
            api = None
        if api:
            details["api_version"] = api
            message += f" Device API {api}."
            parsed = api_version(api)
            if self.lock_to_app and parsed is not None and parsed < KIOSK_API:
                message += " Lock to this app needs device API 2.3.1 or newer: update the clock's firmware."
        return ConnectionCheck(success=True, message=message, details=details)

    def _check_app(self) -> ConnectionCheck | None:
        """The failed check for the app settings, or ``None`` when the app is there."""
        if self.app is None:
            return self._failed(
                "bad_response", "No app is chosen.", "no app widget",
                "Pick your My Data DIY app with Find my apps.",
            )
        package, widget = self.app
        try:
            body = self._request("GET", f"{APPS_PATH}/{package}", setup=True)
        except LaMetricStatusError as exc:
            if exc.status == 404:
                return self._failed(
                    "bad_response", "The My Data DIY app is not installed on the clock.", str(exc),
                    "Add the My Data DIY app to the clock in the LaMetric app and set it to HTTP Push.",
                )
            return self._classify(exc)
        except Exception as exc:
            return self._classify(exc)
        widgets = body.get("widgets") if isinstance(body, dict) else None
        if not isinstance(widgets, dict) or widget not in widgets:
            return self._failed(
                "bad_response", f"The clock has no My Data DIY app {widget}.", f"widget {widget!r} not found",
                "Pick your My Data DIY app again with Find my apps.",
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
