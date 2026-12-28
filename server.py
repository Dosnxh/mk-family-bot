"""WSGI application for the MK Family test environment."""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qs
from xml.sax.saxutils import escape
from bot import _respond, BY_ID, MENU, REST, norm, explicit_restaurant
import semantic
import services
import languages

ROOT = Path(__file__).parent

def load_env():
    file = ROOT / ".env"
    if file.exists():
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

load_env()
PUBLIC = os.getenv("PUBLIC_MODE") == "1"
if os.getenv("AI_REQUIRED") == "1" and not semantic.enabled():
    raise RuntimeError("AI_REQUIRED requires OPENAI_API_KEY")
OPERATOR_KEY = os.getenv("OPERATOR_KEY") or ("" if PUBLIC else secrets.token_urlsafe(24))
if PUBLIC and len(OPERATOR_KEY) < 24:
    raise RuntimeError("PUBLIC_MODE requires OPERATOR_KEY of at least 24 characters")
TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
PUBLIC_URL = os.getenv("PUBLIC_WEBHOOK_URL", "")
ALLOWED = set(filter(None, os.getenv("TWILIO_TEST_SENDERS", "").split(",")))
DB_PATH = Path(os.getenv("DATA_DIR", str(ROOT / ".data"))) / "orders.sqlite3"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
LOCK = threading.RLock()
SECRET = secrets.token_bytes(32)
SESSIONS = OrderedDict()
SESSION_LOCKS = {}
REPLAY_LOCKS = [threading.RLock() for _ in range(64)]
LIMITS = OrderedDict()
REPLAYS = OrderedDict()

def digest(value):
    return hmac.new(SECRET, value.encode(), hashlib.sha256).hexdigest()

@contextmanager
def database():
    db = sqlite3.connect(DB_PATH, timeout=10)
    try:
        with db:
            yield db
    finally:
        db.close()

with database() as db:
    db.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL, payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS menu_overrides (id TEXT PRIMARY KEY, price INTEGER NOT NULL, active INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS menu_records (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS menu_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT NOT NULL, changed REAL NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS ai_usage (day TEXT PRIMARY KEY, count INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS demand (kind TEXT NOT NULL, key TEXT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(kind,key))")
    db.execute("CREATE TABLE IF NOT EXISTS booking_refs (ref TEXT PRIMARY KEY, order_id INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS request_refs (ref TEXT PRIMARY KEY, order_id INTEGER NOT NULL)")
    db.execute("INSERT OR IGNORE INTO request_refs SELECT ref,order_id FROM booking_refs")
    overrides = db.execute("SELECT id,price,active FROM menu_overrides").fetchall()
    records = db.execute("SELECT payload FROM menu_records").fetchall()
    popularity = db.execute("SELECT key,count FROM demand WHERE kind='order_item'").fetchall()
for (payload,) in records:
    item = json.loads(payload)
    if item["id"] in BY_ID:
        BY_ID[item["id"]].update(item)
    else:
        MENU.append(item)
        BY_ID[item["id"]] = item
for item_id, amount, active in overrides:
    if item_id in BY_ID:
        BY_ID[item_id].update(price_kzt=amount, active=bool(active))
for item_id, count in popularity:
    if item_id in BY_ID:
        BY_ID[item_id]["_demand"] = count

def record_activity(message, state, previous_proposal, answer):
    """Store only predefined categories, restaurant names and menu IDs."""
    t = norm(message)
    categories = {
        "азиатская кухня": ["азиат", "рамен", "вок", "ролл", "суши"],
        "турецкая кухня": ["турец", "донер", "дурум", "пиде"],
        "узбекская кухня": ["узбек", "плов", "манты", "лагман"],
        "казахская кухня": ["казах", "бешбармак", "куырдак", "казак"],
        "фастфуд": ["бургер", "фастфуд", "наггетс"],
        "десерты и выпечка": ["торт", "десерт", "выпеч", "круассан"],
        "кофе и завтраки": ["кофе", "капучино", "завтрак", "латте"],
        "бронирование": ["брони", "столик", "заброни"],
    }
    events = [("category", name) for name, terms in categories.items() if any(x in t for x in terms)]
    named = explicit_restaurant(t)
    if named:
        events.append(("restaurant", named))
    if state.get("stage") == "proposal":
        proposal = tuple(state.get("proposal", []))
        if proposal and proposal != previous_proposal:
            events.extend(("item", item_id) for item_id in set(proposal) if item_id in BY_ID)
    if any(x in answer for x in ("не нашёл", "не удалось подтвердить", "не нашёл подтверждённого")):
        events.append(("outcome", "не найден вариант"))
    if not events:
        return
    with LOCK:
        with database() as db:
            for kind, key in events:
                db.execute("INSERT INTO demand(kind,key,count) VALUES (?,?,1) ON CONFLICT(kind,key) DO UPDATE SET count=count+1", (kind,key))

def authorized(environ):
    auth = environ.get("HTTP_AUTHORIZATION", "")
    return auth.startswith("Bearer ") and hmac.compare_digest(auth[7:].encode(), OPERATOR_KEY.encode())

def reserve_ai_call():
    limit = int(os.getenv("AI_MAX_REQUESTS_PER_DAY", "300" if PUBLIC else "0"))
    if limit <= 0:
        return True
    day = time.strftime("%Y-%m-%d", time.gmtime())
    with LOCK:
        with database() as db:
            row = db.execute("SELECT count FROM ai_usage WHERE day=?", (day,)).fetchone()
            if row and row[0] >= limit:
                return False
            db.execute("INSERT INTO ai_usage(day,count) VALUES (?,1) ON CONFLICT(day) DO UPDATE SET count=count+1", (day,))
    return True

def update_menu(item_id, amount, active):
    if item_id not in BY_ID or type(amount) is not int or not 1 <= amount <= 10000000 or type(active) is not bool:
        raise ValueError("Invalid menu update")
    with LOCK:
        with database() as db:
            db.execute("INSERT INTO menu_overrides(id,price,active) VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET price=excluded.price,active=excluded.active",
                       (item_id, amount, int(active)))
        BY_ID[item_id].update(price_kzt=amount, active=active)

def save_menu_record(data):
    item_id = data.get("id") or "OP" + secrets.token_hex(6).upper()
    if data.get("id") and item_id not in BY_ID:
        raise ValueError("unknown item")
    restaurant = data.get("restaurant")
    amount, active = data.get("price_kzt"), data.get("active")
    if restaurant not in REST or type(amount) is not int or not 1 <= amount <= 10000000 or type(active) is not bool:
        raise ValueError("invalid menu values")
    def field(key, limit, required=False):
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
            raise ValueError("invalid text")
        return value.strip()
    name = field("name", 160, True)
    category = field("category", 100, True)
    spice = data.get("spiciness")
    if spice not in ("неострое", "острое"):
        raise ValueError("invalid spice")
    with LOCK:
        item = dict(BY_ID.get(item_id, {}))
        item.update(id=item_id, restaurant=restaurant, name=name, category=category,
                    price_kzt=amount, active=active, spiciness=spice,
                    spiciness_note=field("spiciness_note", 400),
                    composition=field("composition", 1000), description=field("description", 2000),
                    source_url=REST[restaurant]["source_url"])
        with database() as db:
            db.execute("INSERT INTO menu_records(id,payload) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                       (item_id, json.dumps(item, ensure_ascii=False)))
            db.execute("INSERT INTO menu_overrides(id,price,active) VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET price=excluded.price,active=excluded.active",
                       (item_id, amount, int(active)))
            db.execute("INSERT INTO menu_audit(item_id,changed) VALUES (?,?)", (item_id,time.time()))
        if item_id in BY_ID:
            BY_ID[item_id].update(item)
        else:
            MENU.append(item)
            BY_ID[item_id] = item
    return item_id

def save_order(order):
    # Persist only structured demo fields. Never persist the guest's free text.
    order = dict(order)
    if "address" in order:
        order["address"] = "Тестовый адрес" if order.get("method") == "delivery" else "самовывоз"
    ref = secrets.token_urlsafe(16) if order.get("type") in ("бронирование", "заказ") else None
    if ref:
        order["reference"] = ref
        order.setdefault("status", "ожидает подтверждения")
    with LOCK:
        with database() as db:
            cursor = db.execute("INSERT INTO orders(created,payload) VALUES (?,?)", (time.time(), json.dumps(order, ensure_ascii=False)))
            if ref:
                db.execute("INSERT INTO request_refs(ref,order_id) VALUES (?,?)", (ref, cursor.lastrowid))
                if order.get("type") == "бронирование":
                    db.execute("INSERT INTO booking_refs(ref,order_id) VALUES (?,?)", (ref, cursor.lastrowid))
            if order.get("type") == "заказ":
                for item in order.get("items", []):
                    item_id = item.get("id")
                    if item_id in BY_ID:
                        db.execute("INSERT INTO demand(kind,key,count) VALUES ('order_item',?,1) ON CONFLICT(kind,key) DO UPDATE SET count=count+1", (item_id,))
                for item in order.get("items", []):
                    item_id = item.get("id")
                    if item_id in BY_ID:
                        BY_ID[item_id]["_demand"] = db.execute("SELECT count FROM demand WHERE kind='order_item' AND key=?", (item_id,)).fetchone()[0]
            db.execute("DELETE FROM orders WHERE id NOT IN (SELECT id FROM orders ORDER BY id DESC LIMIT 500)")
            db.execute("DELETE FROM booking_refs WHERE order_id NOT IN (SELECT id FROM orders)")
            db.execute("DELETE FROM request_refs WHERE order_id NOT IN (SELECT id FROM orders)")
    return ref

BOOKING_STATUSES = {"ожидает подтверждения", "подтверждено", "отклонено", "запрошена отмена", "отменено"}

def booking_reference(message):
    match = re.search(r"(?<![A-Za-z0-9_-])([A-Za-z0-9_-]{22})(?![A-Za-z0-9_-])", message)
    t = norm(message)
    if not match:
        if re.search(r"(?:статус|отменить|где)\s+(?:мой\s+)?(?:заказ|брон)", t):
            return "Укажите код заказа или бронирования из сообщения о передаче оператору."
        return None
    if not re.search(r"статус|провер|отмен|мартебе|болдырма|где.*заказ|когда.*заказ", t):
        return None
    with database() as db:
        row = db.execute("SELECT o.id,o.payload FROM request_refs b JOIN orders o ON o.id=b.order_id WHERE b.ref=?", (match[1],)).fetchone()
        if not row:
            return "Заявка с таким кодом не найдена."
        payload = json.loads(row[1])
        if re.search(r"отмен|болдырма", norm(message)) and payload["status"] not in ("отменено", "отклонено", "выдано"):
            payload["status"] = "запрошена отмена"
            db.execute("UPDATE orders SET payload=? WHERE id=?", (json.dumps(payload, ensure_ascii=False), row[0]))
            return "Запрос на отмену передан оператору."
        return "Статус заявки: " + payload["status"] + "."

def set_booking_status(order_id, status):
    if type(order_id) is not int or status not in ("подтверждено", "отклонено", "отменено"):
        raise ValueError("invalid status")
    with database() as db:
        row = db.execute("SELECT payload FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise ValueError("booking not found")
        payload = json.loads(row[0])
        if payload.get("type") != "бронирование":
            raise ValueError("not a booking")
        payload["status"] = status
        db.execute("UPDATE orders SET payload=? WHERE id=?", (json.dumps(payload, ensure_ascii=False), order_id))

def set_order_status(order_id, status):
    if type(order_id) is not int or status not in ("подтверждено", "готовится", "готово", "выдано", "отклонено", "отменено"):
        raise ValueError("invalid status")
    with database() as db:
        row = db.execute("SELECT payload FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            raise ValueError("order not found")
        payload = json.loads(row[0])
        if payload.get("type") != "заказ":
            raise ValueError("not an order")
        payload["status"] = status
        db.execute("UPDATE orders SET payload=? WHERE id=?", (json.dumps(payload, ensure_ascii=False), order_id))

def chat(key, message):
    with LOCK:
        now = time.time()
        while SESSIONS and now - next(iter(SESSIONS.values()))[0] > 3600:
            expired, _ = SESSIONS.popitem(last=False)
            SESSION_LOCKS.pop(expired, None)
        previous = SESSIONS.pop(key, None)
        state = previous[1] if previous else {}
        SESSIONS[key] = (now, state)
        if len(SESSIONS) > 2000:
            expired, _ = SESSIONS.popitem(last=False)
            SESSION_LOCKS.pop(expired, None)
        session_lock = SESSION_LOCKS.setdefault(key, threading.RLock())
    with session_lock:
        lang = languages.detect(message, state.get("lang"))
        canonical = languages.to_russian(message[:1500], lang)
        # Process one internal language, then render in the guest's language.
        state["lang"] = "ru"
        reference_answer = booking_reference(canonical)
        if reference_answer is not None:
            state["lang"] = lang
            return languages.with_hint(languages.localize(reference_answer, lang), lang, reference_answer)
        previous = tuple(state.get("proposal", []))
        if semantic.enabled():
            if not reserve_ai_call():
                state["lang"] = lang
                answer = languages.localize("Дневной лимит AI-запросов исчерпан. Попробуйте завтра или обратитесь к оператору.", lang)
                return languages.with_hint(answer, lang, "Дневной лимит AI-запросов исчерпан.")
            answer = semantic.ai_respond(canonical, state, save_order, canonical=True)
        else:
            now = services.now_local()
            answer = services.fallback(canonical, state, now, save_order, lang_override="ru")
            if answer is None:
                answer = _respond(canonical, state, submit=save_order)
        state["lang"] = lang
        record_activity(message[:1500], state, previous, answer)
        return languages.with_hint(languages.localize(answer, lang), lang, answer)

def allowed_rate(key, limit=120):
    now = int(time.time())
    with LOCK:
        old = LIMITS.pop(key, (now // 60, 0))
        bucket = now // 60
        count = old[1] + 1 if old[0] == bucket else 1
        LIMITS[key] = (bucket, count)
        if len(LIMITS) > 4000:
            LIMITS.popitem(last=False)
        return count <= limit

def application(environ, start_response):
    def reply(status, body, mime="application/json; charset=utf-8"):
        if not isinstance(body, str):
            body = json.dumps(body, ensure_ascii=False)
        data = body.encode("utf-8")
        start_response(status, [("Content-Type", mime), ("Content-Length", str(len(data))),
            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer")])
        return [data]
    method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO", "/")
    ip = digest(environ.get("REMOTE_ADDR", "unknown"))
    if not allowed_rate(ip, limit=1200):
        return reply("429 Too Many Requests", {"error": "rate limit"})
    try:
        if method == "GET" and path == "/health":
            return reply("200 OK", {"status": "ok", "ai_enabled": semantic.enabled(),
                "whatsapp_configured": bool(TOKEN and PUBLIC_URL and ALLOWED)})
        if method == "GET" and path == "/":
            return reply("200 OK", (ROOT / "index.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        if method == "GET" and path == "/orders":
            if not authorized(environ):
                return reply("403 Forbidden", {"error": "forbidden"})
            with database() as db:
                rows = db.execute("SELECT id,payload FROM orders ORDER BY id DESC LIMIT 500").fetchall()
            return reply("200 OK", [{"number": n, **json.loads(p)} for n, p in rows])
        if method == "GET" and path == "/insights":
            if not authorized(environ):
                return reply("403 Forbidden", {"error":"forbidden"})
            with database() as db:
                rows = db.execute("SELECT kind,key,count FROM demand ORDER BY count DESC LIMIT 100").fetchall()
            return reply("200 OK", [{"kind":kind, "key":key, "count":count,
                "name":BY_ID[key]["name"] if kind == "item" and key in BY_ID else key}
                for kind,key,count in rows])
        if method == "POST" and path in ("/booking-status", "/order-status"):
            if not authorized(environ):
                return reply("403 Forbidden", {"error":"forbidden"})
            size = int(environ.get("CONTENT_LENGTH") or 0)
            if not 0 < size <= 1024 or not environ.get("CONTENT_TYPE", "").startswith("application/json"):
                return reply("400 Bad Request", {"error":"invalid request"})
            obj = json.loads(environ["wsgi.input"].read(size))
            (set_booking_status if path == "/booking-status" else set_order_status)(obj["id"], obj["status"])
            return reply("200 OK", {"ok":True})
        if path == "/menu-admin" and method in ("GET", "POST"):
            if not authorized(environ):
                return reply("403 Forbidden", {"error": "forbidden"})
            if method == "GET":
                return reply("200 OK", [{"id":m["id"], "name":m["name"], "restaurant":m["restaurant"],
                    "price_kzt":m["price_kzt"], "active":m.get("active", True),
                    **{k:m.get(k, "") for k in ("category","spiciness","spiciness_note","composition","description")}}
                    for m in MENU])
            if not environ.get("CONTENT_TYPE", "").startswith("application/json"):
                return reply("415 Unsupported Media Type", {"error": "JSON required"})
            size = int(environ.get("CONTENT_LENGTH") or 0)
            if not 0 < size <= 1024:
                return reply("400 Bad Request", {"error": "invalid size"})
            obj = json.loads(environ["wsgi.input"].read(size))
            update_menu(obj["id"], obj["price_kzt"], obj["active"])
            return reply("200 OK", {"ok":True})
        if method == "POST" and path == "/menu-record":
            if not authorized(environ):
                return reply("403 Forbidden", {"error":"forbidden"})
            size = int(environ.get("CONTENT_LENGTH") or 0)
            if not 0 < size <= 8192 or not environ.get("CONTENT_TYPE", "").startswith("application/json"):
                return reply("400 Bad Request", {"error":"invalid request"})
            item_id = save_menu_record(json.loads(environ["wsgi.input"].read(size)))
            return reply("200 OK", {"ok":True, "id":item_id})
        if method != "POST" or path not in ("/chat", "/whatsapp"):
            return reply("404 Not Found", {"error": "not found"})
        size = int(environ.get("CONTENT_LENGTH") or 0)
        if not 0 < size <= 16384:
            return reply("413 Payload Too Large", {"error": "invalid size"})
        raw = environ["wsgi.input"].read(size)
        if path == "/chat":
            if not environ.get("CONTENT_TYPE", "").startswith("application/json"):
                return reply("415 Unsupported Media Type", {"error": "JSON required"})
            obj = json.loads(raw)
            session, message = obj.get("session"), obj.get("message")
            if not isinstance(session, str) or not 8 <= len(session) <= 100 or not isinstance(message, str) or len(message) > 1500:
                return reply("400 Bad Request", {"error": "invalid chat"})
            key = "web:" + digest(session)
            if not allowed_rate(key, limit=60):
                return reply("429 Too Many Requests", {"error": "rate limit"})
            return reply("200 OK", {"reply": chat(key, message)})
        if not TOKEN or not PUBLIC_URL or not ALLOWED:
            return reply("503 Service Unavailable", {"error": "Twilio not configured"})
        from twilio.request_validator import RequestValidator
        fields = {k: v[0] for k, v in parse_qs(raw.decode(), keep_blank_values=True).items()}
        if not RequestValidator(TOKEN).validate(PUBLIC_URL, fields, environ.get("HTTP_X_TWILIO_SIGNATURE", "")):
            return reply("403 Forbidden", {"error": "invalid signature"})
        sender = fields.get("From", "")
        if sender not in ALLOWED:
            return reply("403 Forbidden", {"error": "sender not allowed"})
        sid = fields.get("MessageSid", "")
        cache_key = digest(sid) if sid else None
        replay_lock = REPLAY_LOCKS[int(digest(sid or sender)[:8], 16) % len(REPLAY_LOCKS)]
        with replay_lock:
            if cache_key and cache_key in REPLAYS:
                xml = REPLAYS[cache_key]
            else:
                answer = chat("wa:" + digest(sender), fields.get("Body", ""))
                xml = '<?xml version="1.0" encoding="UTF-8"?><Response><Message>' + escape(answer) + '</Message></Response>'
                if cache_key:
                    with LOCK:
                        REPLAYS[cache_key] = xml
                        if len(REPLAYS) > 4000:
                            REPLAYS.popitem(last=False)
        return reply("200 OK", xml, "application/xml; charset=utf-8")
    except (ValueError, KeyError, TypeError, AttributeError, UnicodeError):
        return reply("400 Bad Request", {"error": "invalid request"})
    except ImportError:
        return reply("503 Service Unavailable", {"error": "install requirements"})
    except sqlite3.Error:
        return reply("503 Service Unavailable", {"error": "storage unavailable"})

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8080"))
    if host != "127.0.0.1" and not PUBLIC:
        raise RuntimeError("Set PUBLIC_MODE=1 and OPERATOR_KEY before public binding")
    print(f"Demo: http://{host}:{port}", flush=True)
    if not PUBLIC:
        print(f"Operator key (keep private): {OPERATOR_KEY}", flush=True)
    from waitress import serve
    serve(application, host=host, port=port, threads=4, clear_untrusted_proxy_headers=True)
