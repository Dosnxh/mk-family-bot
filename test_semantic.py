import json
import os
import unittest
from datetime import datetime
from io import BytesIO
from unittest.mock import patch
from bot import BY_ID, MENU, TZ
import semantic

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=TZ)

def intent(**kw):
    base = dict(action="request", language="ru", budget=15000, people=2,
                restaurant="Wok Point", spice="mild", requested="азиатская кухня",
                items=[], method=None, zone=None, time=None, payment=None, test_address=False,
                date=None, branch=None, topic=None)
    base.update(kw)
    return base

class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.item = next(m for m in MENU if m["restaurant"] == "Wok Point"
                         and m["spiciness"] == "неострое" and not m["spiciness_note"])

    def test_grounded_selection(self):
        s = {}
        answer = semantic.apply_intent(intent(items=[{"id":self.item["id"],"quantity":2}]),
                                       "хочется чего-нибудь азиатского", s, NOW, None)
        self.assertIn(self.item["name"], answer)
        self.assertEqual(s["proposal"], [self.item["id"]] * 2)
        self.assertIn(str(self.item["price_kzt"] * 2).replace(" ", ""), answer.replace(" ", ""))

    def test_reject_invented_and_wrong_restaurant(self):
        for row in [{"id":"FAKE","quantity":2}, {"id":self.item["id"],"quantity":2}]:
            s = {}
            result = semantic.apply_intent(intent(restaurant="Sarqyt", items=[row]), "запрос", s, NOW, None)
            self.assertNotIn("proposal", s)
            self.assertIn("проверить", result)

    def test_reject_overbudget_and_inactive(self):
        row = [{"id":self.item["id"],"quantity":2}]
        s = {}
        semantic.apply_intent(intent(budget=1,items=row), "", s, NOW, None)
        self.assertNotIn("proposal", s)
        with patch.dict(self.item, active=False):
            semantic.apply_intent(intent(items=row), "", s, NOW, None)
        self.assertNotIn("proposal", s)

    def test_api_wire_and_failure(self):
        response = {"status":"completed","output":[{"content":[{"type":"output_text",
                    "text":json.dumps(intent())}]}]}
        with patch.dict(os.environ, OPENAI_API_KEY="test"), patch("urllib.request.urlopen",
             return_value=BytesIO(json.dumps(response).encode())) as call:
            result = semantic.extract("екі адамға", {}, NOW)
            wire = json.loads(call.call_args.args[0].data)
            self.assertFalse(wire["store"])
            self.assertTrue(wire["text"]["format"]["strict"])
            self.assertEqual(result["action"], "request")
            self.assertIn(self.item["id"], wire["input"])
        with patch.object(semantic, "extract", side_effect=OSError("offline")):
            self.assertIn("недоступен", semantic.ai_respond("test", {}, None))

    def test_missing_budget(self):
        s = {}
        answer = semantic.apply_intent(intent(budget=None), "", s, NOW, None)
        self.assertIn("бюджет", answer)
        self.assertEqual(s["people"], 2)

if __name__ == "__main__":
    unittest.main()
