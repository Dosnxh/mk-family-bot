import json
import unittest
from datetime import datetime
from bot import TZ, REST
import services
import semantic

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=TZ)

class ServiceTests(unittest.TestCase):
    def test_all_restaurants_info(self):
        text = services.info("hours")
        for name in REST:
            self.assertIn(name, text)
        self.assertIn("7 000", services.info("delivery"))

    def test_booking_full(self):
        state, queue = {}, []
        text = services.fallback("Забронируйте столик в Sarqyt на 4 завтра в 19:00", state, NOW, queue.append)
        self.assertIn("Передать", text)
        self.assertEqual(state["stage"], "booking_confirm")
        services.fallback("да", state, NOW, queue.append)
        self.assertEqual(queue[0]["type"], "бронирование")
        self.assertEqual(queue[0]["people"], 4)
        self.assertEqual(queue[0]["date"], "2026-12-28")
        self.assertFalse(state)

    def test_booking_closed_and_past(self):
        state = {}
        values = dict(restaurant="Sarqyt", people=2, date="2026-12-27", time="10:00")
        self.assertIn("прошло", services.booking(state, values, NOW, None))
        values.update(date="2026-12-28", time="03:00")
        self.assertIn("работает", services.booking(state, values, NOW, None))
        self.assertNotEqual(state.get("stage"), "booking_confirm")

    def test_multiple_branches(self):
        state = {}
        values = dict(restaurant="Traveler's Coffee", people=2, date="2026-12-28", time="19:00")
        self.assertIn("Выберите адрес", services.booking(state, values, NOW, None))
        self.assertIn("Передать", services.booking(state, {"branch":2}, NOW, None))
        queue = []
        services.confirm_booking(state, queue.append, NOW)
        self.assertEqual(queue[0]["branch"], 2)

    def test_ai_booking(self):
        state, queue = {}, []
        intent = {"action":"booking","language":"ru","restaurant":"AFSONA","people":3,
                  "date":"2026-12-28","time":"18:00","branch":None}
        self.assertIn("Передать", semantic.apply_intent(intent, "столик", state, NOW, queue.append))
        semantic.apply_intent({"action":"accept","language":"ru"}, "да", state, NOW, queue.append)
        self.assertEqual(len(queue), 1)

    def test_cancel_and_expired(self):
        state = {}
        services.booking(state, dict(restaurant="AFSONA", people=2, date="2026-12-27", time="13:00"), NOW, None)
        queue = []
        later = NOW.replace(hour=14)
        self.assertIn("новое время", services.confirm_booking(state, queue.append, later))
        self.assertFalse(queue)

if __name__ == "__main__":
    unittest.main()
