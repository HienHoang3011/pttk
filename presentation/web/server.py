"""Small HTTP server: sessions, static files, the JSON routes and the sandbox payment page."""

from __future__ import annotations

import argparse
import html
import json
import logging
import re
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import parse_qsl, unquote, urlsplit

from app import Marketplace
from domain.errors import AccessDenied, MarketplaceError, NotFound, RuleViolation, ServiceUnavailable
from presentation.web.api import ROUTES, Request, reportQuery

STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
         ".js": "text/javascript; charset=utf-8", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}
STATUS = ((AccessDenied, 403), (NotFound, 404), (ServiceUnavailable, 503), (RuleViolation, 409))
MAX_BODY = 12 * 1024 * 1024
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin", "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
                               "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}


class Sessions:
    """Signed-in browsers. The cookie holds only a random token."""

    LIFETIME = 8 * 3600

    def __init__(self) -> None:
        self._entries: Dict[str, tuple] = {}
        self._lock = threading.Lock()

    def open(self, accountId: int) -> str:
        token, now = secrets.token_urlsafe(32), time.time()
        with self._lock:
            self._entries = {t: e for t, e in self._entries.items() if e[1] > now}
            self._entries[token] = (accountId, now + self.LIFETIME)
        return token

    def find(self, token: str) -> Optional[int]:
        accountId, until = self._entries.get(token, (None, 0))
        return accountId if until > time.time() else None

    def close(self, token: str) -> None:
        with self._lock:
            self._entries.pop(token, None)


class Handler(BaseHTTPRequestHandler):
    server_version = "Northfield"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = 60
    market: Marketplace
    sessions: Sessions

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def do_PUT(self) -> None:
        self._handle("PUT")

    def do_DELETE(self) -> None:
        self._handle("DELETE")

    def _handle(self, method: str) -> None:
        url = urlsplit(self.path)
        path, query = unquote(url.path), dict(parse_qsl(url.query))
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            return self._json(413, {"error": "The file is too large. The limit is 12 MB."})
        body = self.rfile.read(length)
        try:
            if method != "GET" and not self._sameOrigin():
                raise AccessDenied("The request came from another site.")
            if path == "/sandbox-provider":
                return self._provider(method, query, body)
            if path == "/api/staff/report.csv" and method == "GET":
                return self._csv(query)
            if path.startswith("/api/"):
                return self._api(method, path, query, body)
            if method == "GET":
                return self._file(path)
            raise NotFound("Not found.")
        except MarketplaceError as error:
            code = next((c for kind, c in STATUS if isinstance(error, kind)), 400)
            self._json(401 if code == 403 and self._account() is None and path != "/api/sign-in" else code,
                       {"error": str(error)})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:
            logging.exception("%s %s failed", method, path)
            self._json(500, {"error": "Something went wrong. Please try again."})

    def _api(self, method: str, path: str, query: Dict[str, str], body: bytes) -> None:
        for verb, pattern, handler in ROUTES:
            match = pattern.match(path)
            if match and verb == method:
                request = Request(self.market, self._account(), query, body, self.headers.get("Content-Type", ""))
                result = handler(request, **match.groupdict())
                headers = {}
                if request.signInAs or request.signOut:
                    self.sessions.close(self._token())
                    token = self.sessions.open(request.signInAs) if request.signInAs else ""
                    age = Sessions.LIFETIME if token else 0
                    headers["Set-Cookie"] = f"session={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}"
                return self._json(200, result, headers)
        raise NotFound("Not found.")

    def _csv(self, query: Dict[str, str]) -> None:
        account = self._account()
        staffId = account.staffAccount.staffAccountId if account and account.staffAccount else None
        path = Path(self.market.reports.exportReport(staffId, reportQuery(query)))
        try:
            content = path.read_bytes()
        finally:
            path.unlink(missing_ok=True)
        self._send(200, content, "text/csv; charset=utf-8",
                   {"Content-Disposition": f'attachment; filename="{path.name}"'})

    def _provider(self, method: str, query: Dict[str, str], body: bytes) -> None:
        """The stand-in for the payment provider's own site, then its signed callback."""
        provider = self.market.paymentProvider
        request = provider.readRequest(query)
        if method == "POST":
            outcome = dict(parse_qsl(body.decode("utf-8", "replace"))).get("outcome", "")
            self.market.payment.receiveProviderResult(*provider.respond(query, outcome))
            return self._send(303, b"", "text/plain", {"Location": f"/#/checkout/{request['checkoutRef']}"})
        page = (STATIC / "provider.html").read_text(encoding="utf-8")
        values = {**request, "amount": f"{float(request['amount']):,.0f}"}
        page = re.sub(r"{{(\w+)}}", lambda m: html.escape(values[m.group(1)]), page)
        self._send(200, page.encode(), TYPES[".html"], {"Cache-Control": "no-store"})

    def _file(self, path: str) -> None:
        folder, name = STATIC, path.lstrip("/") or "index.html"
        if name.startswith("images/"):
            folder, name = Path(self.market.config.imageRoot), name[7:]
        file = folder / name
        if not re.fullmatch(r"[\w-]+\.\w+", name) or file.suffix not in TYPES or not file.is_file():
            raise NotFound("Not found.")
        cache = "max-age=86400" if folder != STATIC else "no-cache"
        self._send(200, file.read_bytes(), TYPES[file.suffix], {"Cache-Control": cache})

    # Helpers

    def _sameOrigin(self) -> bool:
        origin = self.headers.get("Origin")
        return origin is None or urlsplit(origin).netloc == self.headers.get("Host")

    def _token(self) -> str:
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("session")
        except CookieError:
            cookie = None
        return cookie.value if cookie else ""

    def _account(self):
        accountId = self.sessions.find(self._token())
        return self.market.accounts.currentAccount(accountId) if accountId else None

    def _json(self, code: int, data: object, headers: Optional[Dict[str, str]] = None) -> None:
        self._send(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8",
                   {"Cache-Control": "no-store", **(headers or {})})

    def _send(self, code: int, content: bytes, contentType: str, headers: Dict[str, str]) -> None:
        self.send_response(code)
        for name, value in {**SECURITY_HEADERS, "Content-Type": contentType,
                            "Content-Length": str(len(content)), **headers}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format: str, *args: object) -> None:
        pass  # paths can carry search text


def createServer(market: Marketplace, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    handler = type("MarketplaceHandler", (Handler,), {"market": market, "sessions": Sessions()})
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Northfield Marketplace")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    market, stop = Marketplace(), threading.Event()
    market.runInBackground(stop)
    server = createServer(market, options.host, options.port)
    print(f"Northfield Marketplace: http://{options.host}:{server.server_port}")
    if not market.config.geminiApiKey:
        print("GEMINI_API_KEY is not set. The assistant shows the approved passages without a composed answer.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
