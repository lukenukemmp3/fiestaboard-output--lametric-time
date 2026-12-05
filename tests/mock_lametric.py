"""A LaMetric TIME on loopback: the local API's device and notification routes.

Plain HTTP (the plugin's ``SCHEME``/``PORT`` are pointed at it); HTTP Basic
``dev:<api_key>`` is checked like the real clock does.
"""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

API_KEY = "test-api-key"
APP_PACKAGE = "com.lametric.diy.devwidget"
APP_WIDGET = "a1b2c3d4"


class MockLaMetric:
    def __init__(self, *, model: str = "sa8", api_key: str = API_KEY) -> None:
        self.model = model
        self.api_key = api_key
        self.requests: list[tuple[str, str, Any]] = []
        self.notifications: dict[str, Any] = {}
        self.fail_status: int | None = None
        #: Installed indicator apps: package -> widget ids.
        self.apps: dict[str, list[str]] = {APP_PACKAGE: [APP_WIDGET]}
        self.app_frames: dict[str, Any] = {}
        self.activated: list[str] = []
        #: The visible app widget as (package, widget); a notification on screen hides it.
        self.visible: tuple[str, str] | None = ("com.lametric.clock", "clock1")
        self.mode = "auto"
        self.api_version = "2.3.1"
        self._next_id = 1
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None

    # --- lifecycle ---

    def start(self) -> "MockLaMetric":
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:  # quiet
                pass

            def _reply(self, status: int, body: Any = None) -> None:
                data = b"" if body is None else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                body = json.loads(raw) if raw else None
                with mock._lock:
                    mock.requests.append((method, self.path, body))
                expected = "Basic " + base64.b64encode(f"dev:{mock.api_key}".encode()).decode()
                if self.headers.get("Authorization") != expected:
                    return self._reply(401, {"errors": [{"message": "Authorization is required"}]})
                if mock.fail_status is not None:
                    return self._reply(mock.fail_status, {"errors": [{"message": "failure"}]})
                status, answer = mock.route(method, self.path, body)
                self._reply(status, answer)

            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

            def do_PUT(self) -> None:
                self._handle("PUT")

            def do_DELETE(self) -> None:
                self._handle("DELETE")

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()

    @property
    def port(self) -> int:
        assert self._server is not None
        return self._server.server_address[1]

    # --- the API ---

    def route(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        if method == "GET" and path == "/api/v2":
            return 200, {"api_version": self.api_version, "endpoints": {}}
        if method == "GET" and path == "/api/v2/device":
            return 200, {
                "id": "12345",
                "name": "Living room",
                "serial_number": "SA000000",
                "os_version": "3.1.4",
                "mode": self.mode,
                "model": self.model,
                "display": {"brightness": 67, "type": "mixed", "width": 37, "height": 8},
            }
        if method == "GET" and path == "/api/v2/device/notifications/current":
            with self._lock:
                if not self.notifications:
                    return 200, {}
                nid = list(self.notifications)[-1]
                return 200, {"id": nid, "type": "external", "priority": "info", "model": self.notifications[nid]["model"]}
        if method == "GET" and path == "/api/v2/device/apps":
            apps: dict[str, Any] = {"com.lametric.clock": {"widgets": {"clock1": {"index": 0, "settings": {"_title": "Uhr"}}}}}
            for package, widgets in self.apps.items():
                apps[package] = {"widgets": {w: {"index": i, "settings": {"_title": f"App {i + 1}"}} for i, w in enumerate(widgets)}}
            if self.visible is not None:
                package, widget = self.visible
                apps.setdefault(package, {"widgets": {}})["widgets"].setdefault(widget, {})["visible"] = True
            for app in apps.values():
                for info in app["widgets"].values():
                    info.setdefault("visible", False)
            return 200, apps
        if method == "POST" and path == "/api/v2/device/notifications" and self.mode == "kiosk":
            return 400, {"errors": [{"message": "Notifications are blocked in kiosk mode"}]}
        if method == "POST" and path == "/api/v2/device/notifications":
            with self._lock:
                nid = str(self._next_id)
                self._next_id += 1
                self.notifications[nid] = body
            return 200, {"success": {"id": nid}}
        if method == "DELETE" and path.startswith("/api/v2/device/notifications/"):
            nid = path.rsplit("/", 1)[1]
            with self._lock:
                if self.notifications.pop(nid, None) is None:
                    return 404, {"errors": [{"message": "Notification not found"}]}
            return 200, {"success": True}
        if method == "POST" and path.startswith("/api/v2/widget/update/"):
            package, widget = path.split("/")[5:7]
            if widget not in self.apps.get(package, []):
                return 404, {"errors": [{"message": "Widget not found"}]}
            self.app_frames[widget] = body
            return 200, {"success": {"data": body, "path": path}}
        if method == "GET" and path.startswith("/api/v2/device/apps/"):
            package = path.rsplit("/", 1)[1]
            if package not in self.apps:
                return 404, {"errors": [{"message": "App not found"}]}
            widgets = {
                w: {"index": i, "package": package, "settings": {"_title": f"App {i + 1}"}, "visible": self.visible == (package, w)}
                for i, w in enumerate(self.apps[package])
            }
            return 200, {"package": package, "vendor": "me", "version": "1.0.0", "widgets": widgets}
        if method == "PUT" and path == "/api/v2/device":
            self.mode = body["mode"]
            return 200, {"success": {"data": {"mode": self.mode}, "path": path}}
        if method == "PUT" and path.endswith("/activate"):
            parts = path.split("/")
            package, widget = parts[5], parts[7]
            if widget not in self.apps.get(package, []):
                return 404, {"errors": [{"message": "Widget not found"}]}
            self.activated.append(widget)
            self.visible = (package, widget)
            return 200, {"success": {"data": {}, "path": path}}
        return 404, {"errors": [{"message": "Not found"}]}

    # --- helpers for tests ---

    def posted(self) -> list[Any]:
        return [body for method, path, body in self.requests if method == "POST" and "/notifications" in path]

    def deleted(self) -> list[str]:
        return [path.rsplit("/", 1)[1] for method, path, _ in self.requests if method == "DELETE"]
