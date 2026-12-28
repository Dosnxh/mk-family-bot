import io
import json
import os
import tempfile
import unittest
from urllib.parse import urlencode
from unittest.mock import patch

TEMP = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = TEMP.name
os.environ["OPENAI_API_KEY"] = ""
os.environ["AI_REQUIRED"] = "0"
import server

def request(path, method="GET", data=b"", headers=None):
    env = {"REQUEST_METHOD":method, "PATH_INFO":path, "REMOTE_ADDR":"test-client",
           "CONTENT_LENGTH":str(len(data)), "wsgi.input":io.BytesIO(data)}
    env.update(headers or {})
    result = {}
    def start(status, response_headers):
        result["status"] = int(status.split()[0])
        result["headers"] = dict(response_headers)
    result["body"] = b"".join(server.application(env, start)).decode()
    return result

def send(session, message):
    return request("/chat", "POST", json.dumps({"session":session,"message":message}).encode(),
                   {"CONTENT_TYPE":"application/json"})

class HttpTests(unittest.TestCase):
    def setUp(self):
        server.LIMITS.clear()
        server.SESSIONS.clear()
        server.REPLAYS.clear()

    def test_health_and_page(self):
        self.assertEqual(request("/health")["status"], 200)
        self.assertIn("MK Family", request("/")["body"])
        self.assertEqual(request("/missing")["status"], 404)

    def test_bad_requests(self):
        self.assertEqual(request("/chat", "POST", b"{", {"CONTENT_TYPE":"application/json"})["status"], 400)
        self.assertEqual(send("", "hello")["status"], 400)
        self.assertEqual(request("/orders")["status"], 403)
        self.assertEqual(request("/whatsapp", "POST", b"x", {})["status"], 503)

    def test_checkout_persists_sanitized(self):
        from datetime import datetime
        from bot import respond, TZ
        now = datetime(2026, 12, 27, 12, 0, tzinfo=TZ)
        sid = "test-session-123"
        def msg(m):
            r = send(sid, m)
            self.assertEqual(r["status"], 200)
            return json.loads(r["body"])["reply"]
        with patch.object(server, "_respond", side_effect=lambda text, state, submit: respond(text, state, now, submit)):
            msg("Плов на 2 человека до 12000 ₸")
            msg("да")
            if server.SESSIONS["web:" + server.digest(sid)][1].get("stage") == "addon":
                msg("нет")
            for m in ["доставка", "по городу", "Тестовая улица, 77", "14:30", "картой", "да"]:
                msg(m)
        auth = {"HTTP_AUTHORIZATION":"Bearer " + server.OPERATOR_KEY}
        orders = json.loads(request("/orders", headers=auth)["body"])
        self.assertTrue(orders)
        self.assertNotIn("77", orders[0].get("address", ""))

    def test_twilio_signature_and_allowlist(self):
        try:
            from twilio.request_validator import RequestValidator
        except ImportError:
            self.skipTest("Install requirements for Twilio integration tests")
        url = "https://example.com/whatsapp"
        fields = {"From":"whatsapp:+10000000000", "Body":"старт", "MessageSid":"SMtest123"}
        signature = RequestValidator("test-token").compute_signature(url, fields)
        with patch.multiple(server, TOKEN="test-token", PUBLIC_URL=url, ALLOWED={fields["From"]}):
            def post(sig):
                return request("/whatsapp", "POST", urlencode(fields).encode(), {"HTTP_X_TWILIO_SIGNATURE":sig})
            self.assertEqual(post("bad")["status"], 403)
            good = post(signature)
            self.assertEqual(good["status"], 200)
            self.assertIn("<Message>", good["body"])
            self.assertEqual(post(signature)["body"], good["body"])
            with patch.object(server, "ALLOWED", {"whatsapp:+19999999999"}):
                self.assertEqual(post(signature)["status"], 403)

    def test_rate_limit(self):
        for _ in range(120):
            self.assertTrue(server.allowed_rate("rate-test"))
        self.assertFalse(server.allowed_rate("rate-test"))

    def test_menu_admin(self):
        from bot import MENU
        item = MENU[0]
        old = dict(item)
        auth = {"HTTP_AUTHORIZATION":"Bearer " + server.OPERATOR_KEY, "CONTENT_TYPE":"application/json"}
        payload = json.dumps({"id":item["id"], "price_kzt":1234, "active":False}).encode()
        try:
            self.assertEqual(request("/menu-admin")["status"], 403)
            self.assertEqual(request("/menu-admin", "POST", payload, auth)["status"], 200)
            self.assertEqual(item["price_kzt"], 1234)
            self.assertFalse(item["active"])
            bad = json.dumps({"id":"FAKE", "price_kzt":-1, "active":True}).encode()
            self.assertEqual(request("/menu-admin", "POST", bad, auth)["status"], 400)
        finally:
            item.clear()
            item.update(old)
            with server.database() as db:
                db.execute("DELETE FROM menu_overrides WHERE id=?", (old["id"],))

    def test_ai_chat_route(self):
        from bot import MENU, TZ
        from datetime import datetime
        import semantic
        item = next(m for m in MENU if m["restaurant"] == "Wok Point")
        result = {"action":"request","language":"ru","budget":100000,"people":2,
                  "restaurant":"Wok Point","spice":"any","requested":"азиатская кухня",
                  "items":[{"id":item["id"],"quantity":2}],"method":None,"zone":None,
                  "time":None,"payment":None,"test_address":False}
        with patch.dict(os.environ, OPENAI_API_KEY="test"), patch.object(semantic, "extract", return_value=result), \
             patch.object(semantic, "now_local", return_value=datetime(2026,12,27,12,0,tzinfo=TZ)):
            response = send("ai-route-test", "Хочу азиатское на двоих до 100000 ₸")
            self.assertEqual(response["status"], 200)
            self.assertIn(item["name"], json.loads(response["body"])["reply"])

    def test_booking_status_and_cancel(self):
        ref = server.save_order({"type":"бронирование","status":"ожидает подтверждения",
                                 "restaurant":"Sarqyt","people":2,"date":"2026-12-28","time":"19:00"})
        self.assertIsInstance(ref, str)
        self.assertIn("ожидает", server.booking_reference("статус " + ref))
        self.assertIn("отмену", server.booking_reference("отменить " + ref))
        with server.database() as db:
            order_id = db.execute("SELECT order_id FROM booking_refs WHERE ref=?", (ref,)).fetchone()[0]
        payload = json.dumps({"id":order_id,"status":"отменено"}).encode()
        headers = {"HTTP_AUTHORIZATION":"Bearer " + server.OPERATOR_KEY, "CONTENT_TYPE":"application/json"}
        self.assertEqual(request("/booking-status", "POST", payload)["status"], 403)
        self.assertEqual(request("/booking-status", "POST", payload, headers)["status"], 200)
        self.assertIn("отменено", server.booking_reference("статус " + ref))

    def test_demand_updates_and_privacy(self):
        from bot import MENU
        item = MENU[-1]
        server.save_order({"type":"заказ","items":[{"id":item["id"]},{"id":item["id"]}]})
        self.assertGreaterEqual(item["_demand"], 2)
        self.assertEqual(request("/insights")["status"], 403)
        headers = {"HTTP_AUTHORIZATION":"Bearer " + server.OPERATOR_KEY}
        result = json.loads(request("/insights", headers=headers)["body"])
        self.assertTrue(any(x["kind"] == "order_item" and x["key"] == item["id"] for x in result))
        server.record_activity("Мой личный текст 5551234567", {}, (), "Не нашёл вариант")
        result = json.loads(request("/insights", headers=headers)["body"])
        self.assertNotIn("5551234567", json.dumps(result))

    def test_order_tracking(self):
        ref = server.save_order({"type":"заказ","items":[]})
        with server.database() as db:
            order_id = db.execute("SELECT order_id FROM request_refs WHERE ref=?", (ref,)).fetchone()[0]
        server.set_order_status(order_id, "готовится")
        self.assertIn("готовится", server.booking_reference("статус " + ref))
        self.assertIn("отмену", server.booking_reference("отменить " + ref))
        self.assertIn("запрошена отмена", server.booking_reference("статус " + ref))

    def test_full_menu_record(self):
        from bot import MENU, BY_ID
        auth = {"HTTP_AUTHORIZATION":"Bearer " + server.OPERATOR_KEY, "CONTENT_TYPE":"application/json"}
        data = {"id":None,"restaurant":"Sarqyt","name":"Тестовое блюдо","category":"Тест",
                "price_kzt":2500,"active":True,"spiciness":"неострое","spiciness_note":"",
                "composition":"тестовый состав","description":"тест"}
        payload = json.dumps(data).encode()
        self.assertEqual(request("/menu-record", "POST", payload)["status"], 403)
        response = request("/menu-record", "POST", payload, auth)
        self.assertEqual(response["status"], 200)
        item_id = json.loads(response["body"])["id"]
        try:
            self.assertEqual(BY_ID[item_id]["price_kzt"], 2500)
            data.update(id=item_id, price_kzt=2800, active=False)
            self.assertEqual(request("/menu-record", "POST", json.dumps(data).encode(), auth)["status"], 200)
            self.assertFalse(BY_ID[item_id]["active"])
            with server.database() as db:
                stored = json.loads(db.execute("SELECT payload FROM menu_records WHERE id=?", (item_id,)).fetchone()[0])
                self.assertEqual(stored["price_kzt"], 2800)
        finally:
            MENU.remove(BY_ID.pop(item_id))
            with server.database() as db:
                for table, column in (("menu_records","id"),("menu_overrides","id"),("menu_audit","item_id")):
                    db.execute(f"DELETE FROM {table} WHERE {column}=?", (item_id,))

if __name__ == "__main__":
    unittest.main()
