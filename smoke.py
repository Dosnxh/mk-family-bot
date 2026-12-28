"""Run a real local HTTP server and exercise it with synthetic Twilio requests."""
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from twilio.request_validator import RequestValidator

def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    token, key = "local-test-token", secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, HOST="127.0.0.1", PORT=str(port), PUBLIC_MODE="1",
                   DATA_DIR=temp, OPERATOR_KEY=key, TWILIO_AUTH_TOKEN=token,
                   OPENAI_API_KEY="", AI_REQUIRED="0",
                   PUBLIC_WEBHOOK_URL=base + "/whatsapp", TWILIO_TEST_SENDERS="whatsapp:+10000000000")
        proc = subprocess.Popen([sys.executable, "server.py"], cwd=Path(__file__).parent, env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        def fetch(path, data=None, headers=None):
            with urlopen(Request(base + path, data=data, headers=headers or {}), timeout=5) as r:
                return r.read().decode()
        try:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("Server exited during startup")
                try:
                    health = json.loads(fetch("/health"))
                    break
                except (URLError, TimeoutError):
                    time.sleep(.1)
            else:
                raise RuntimeError("Server did not start")
            assert health["whatsapp_configured"]
            assert "MK Family" in fetch("/")
            payload = json.dumps({"session":"smoke-session-123", "message":"Плов на 2 человека до 12000 ₸"}).encode()
            assert "reply" in json.loads(fetch("/chat", payload, {"Content-Type":"application/json"}))
            try:
                fetch("/orders")
                raise AssertionError("Orders must require authorization")
            except HTTPError as e:
                assert e.code == 403
            assert isinstance(json.loads(fetch("/orders", headers={"Authorization":"Bearer " + key})), list)
            fields = {"From":"whatsapp:+10000000000", "Body":"старт", "MessageSid":"SMsmoketest"}
            sig = RequestValidator(token).compute_signature(base + "/whatsapp", fields)
            xml = fetch("/whatsapp", urlencode(fields).encode(), {"X-Twilio-Signature":sig})
            assert "<Message>" in xml
            print("PASS: startup, health, web page, chat, operator authorization, signed Twilio webhook")
        finally:
            proc.terminate()
            proc.wait(timeout=10)

if __name__ == "__main__":
    main()
