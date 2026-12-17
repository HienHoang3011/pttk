import io
import json
import threading
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from PIL import Image

from presentation.web.server import createServer
from tests.support import MarketplaceTest


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *arguments):
        return None


class HttpTest(MarketplaceTest):

    def setUp(self):
        super().setUp()
        self.server = createServer(self.market, port=0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.cookie = ""

    def call(self, method, path, body=None, **headers):
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, method=method,
                                         headers={"Cookie": self.cookie, **headers})
        try:
            response = urllib.request.build_opener(NoRedirect).open(request, timeout=20)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            self.headers, content = response.headers, response.read()
            if self.headers.get("Set-Cookie"):
                self.cookie = self.headers["Set-Cookie"].split(";")[0]
            isJson = "json" in self.headers.get("Content-Type", "")
            return response.status, json.loads(content) if isJson else content

    def signIn(self, name):
        self.assertEqual(self.call("POST", "/api/sign-in", {
            "email": f"{name}@northfield.test", "password": "northfield"})[0], 200)

    def testPurchaseThroughTheProviderPage(self):
        self.signIn("customer")
        self.assertIn("HttpOnly", self.headers["Set-Cookie"])
        cart = self.call("POST", "/api/cart", {"variantId": self.variant("SNK-M").variantId, "quantity": 1})[1]
        status, hold = self.call("POST", "/api/checkouts", {
            "cartId": cart["cartId"], "shopId": cart["groups"][0]["shopId"], "expectedTotal": 160000,
            "requestReference": "web-1", "receiverName": "Linh", "receiverPhone": "090", "address": "Ha Noi"})
        self.assertEqual((status, hold["status"]), (200, "Active"))
        url = self.call("POST", f"/api/checkouts/{hold['checkoutRef']}/payments", {"method": "Card"})[1]["redirectUrl"]
        self.assertEqual(self.call("GET", url)[0], 200)
        self.assertEqual(self.call("GET", url.replace("160000", "1"))[0], 409)  # changed amount
        self.assertEqual(self.call("POST", url, b"outcome=approve")[0], 303)
        self.assertEqual(urlsplit(self.headers["Location"]).fragment, f"/checkout/{hold['checkoutRef']}")
        outcome = self.call("GET", f"/api/checkouts/{hold['checkoutRef']}")[1]
        self.assertEqual(self.call("GET", f"/api/orders/{outcome['orderCode']}")[1]["total"], 160000)

    def testAccessAndBadInput(self):
        self.assertEqual(self.call("GET", "/api/cart")[0], 401)
        self.signIn("customer")
        for path in ("/api/staff/accounts", "/api/staff/report?from=2026-01-01&to=2026-01-02", "/api/seller/stock",
                     "/api/staff/report.csv?from=2026-01-01&to=2026-01-02"):
            self.assertEqual(self.call("GET", path)[0], 403, path)
        self.assertEqual(self.call("POST", "/api/cart", b"not json")[0], 409)
        self.assertEqual(self.call("POST", "/api/cart", {"variantId": "1", "quantity": 1})[0], 409)
        self.assertEqual(self.call("POST", "/api/cart", {"variantId": 1, "quantity": 1}, Origin="http://evil.test")[0], 403)
        for path in ("/images/..%2f..%2fconfig.py", "/..%2fserver.py", "/api/unknown"):
            self.assertEqual(self.call("GET", path)[0], 404, path)

    def testNoPasswordHashLeaves(self):
        self.signIn("admin")
        self.assertNotIn("scrypt", json.dumps(self.call("GET", "/api/staff/accounts")[1]))

    def testImageUploadIsChecked(self):
        picture = io.BytesIO()
        Image.new("RGB", (40, 40), "green").save(picture, "PNG")
        self.assertEqual(self.call("POST", "/api/search/image", picture.getvalue())[0], 200)
        self.assertEqual(self.call("POST", "/api/search/image", b"<script>")[0], 409)
        self.assertEqual(self.call("POST", "/api/search/voice", b"x", **{"Content-Type": "text/plain"})[0], 409)
