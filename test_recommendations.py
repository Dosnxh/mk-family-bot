import unittest
from datetime import datetime

from bot import BY_ID, MENU, REST, TZ, details, items_for, price, respond
import recommendations as rec

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=TZ)


class RecommendationTests(unittest.TestCase):
    def test_evidence_and_choice(self):
        state = {}
        answer = respond("На 4 человека до 20000 тенге, без острого", state, NOW)
        self.assertEqual(len(state["options"]), 2)
        self.assertIn("Почему:", answer)
        for option in state["options"]:
            self.assertLessEqual(option["total"], 20000)
            self.assertEqual(option["total"], sum(BY_ID[i]["price_kzt"] * q for i, q in option["items"]))
            for item_id, qty in option["items"]:
                item = BY_ID[item_id]
                self.assertIn(item_id, answer)
                self.assertIn(item["name"], answer)
                self.assertEqual(item["restaurant"], option["restaurant"])
                self.assertEqual(item["spiciness"], "неострое")
                self.assertFalse(item.get("spiciness_note"))
                self.assertGreater(qty, 0)
        second = state["options"][1]["restaurant"]
        respond("2", state, NOW)
        self.assertEqual(state["restaurant"], second)
        respond("да", state, NOW)
        self.assertIn(state["stage"], ("addon", "details"))

    def test_mood_and_children(self):
        state = {}
        answer = respond("Что-нибудь легкое на 2 человека до 18000 тенге", state, NOW)
        self.assertIn("Почему:", answer)
        self.assertTrue(all(rec.LIGHT.search(rec.fold(m["category"] + " " + m["name"])) for m in items_for(state)))
        child = {}
        respond("Для детей на 2 человека до 15000 тенге", child, NOW)
        self.assertTrue(child["mild"])
        self.assertTrue(items_for(child))
        self.assertTrue(all("детск" in rec.fold(m["category"]) for m in items_for(child)))
        self.assertTrue(all(m["spiciness"] == "неострое" and not m.get("spiciness_note") for m in items_for(child)))

    def test_dairy_requires_operator(self):
        item = {"id":"TEST", "name":"Рис", "category":"Основные блюда", "price_kzt":1000,
                "composition":"рис, вода", "description":"", "spiciness":"неострое"}
        self.assertIsNotNone(rec.item_score(item, {"dairy":True}))
        self.assertIsNone(rec.item_score(dict(item, composition=""), {"dairy":True}))
        self.assertIsNone(rec.item_score(dict(item, composition="рис, сливки"), {"dairy":True}))
        state = {}
        answer = respond("На 2 человека до 20000 тенге без молочного", state, NOW)
        if state.get("proposal"):
            queue = []
            respond("да", state, NOW, queue.append)
            self.assertEqual(queue[0]["type"], "вопрос о составе")
            self.assertNotIn("заказ", queue[0]["type"])
        else:
            self.assertIn("оператор", answer)
            self.assertTrue(state.get("allergy"))

    def test_delivery_cannot_exceed_budget(self):
        item = next(m for m in MENU if m["restaurant"] == "Taksim Fast Food" and 0 < m["price_kzt"] < 7000)
        state = {"proposal":[item["id"]], "restaurant":item["restaurant"], "budget":item["price_kzt"],
                 "method":"delivery", "zone":"city", "address":"Тестовая улица, 1",
                 "time":(14, 0), "payment":"карта", "stage":"details"}
        answer = details(state, NOW)
        self.assertIn("выше бюджета", answer)
        self.assertNotEqual(state["stage"], "confirm")

    def test_shared_portions(self):
        self.assertEqual(rec.servings({"name":"Кебаб на двоих"}), 2)
        self.assertEqual(rec.servings({"name":"Ассорти на 3-4х"}), 3)
        self.assertEqual(rec.servings({"name":"Плов"}), 1)

    def test_cuisine_priority_and_light_categories(self):
        state = {}
        respond("Азиатская кухня на 4 человека до 20000 тенге без острого", state, NOW)
        self.assertEqual(state["options"][0]["restaurant"], "Wok Point")
        self.assertEqual(rec.item_score(BY_ID["MK055"], {"mood":"light"}), None)
        self.assertEqual(rec.item_score(BY_ID["MK700"], {"mood":"light"}), None)

    def test_new_request_cannot_select_old_option_by_name(self):
        state = {}
        respond("На 4 человека до 20000 тенге", state, NOW)
        name = state["options"][0]["restaurant"]
        respond(name + " без острого", state, NOW)
        self.assertTrue(state.get("mild"))
        self.assertFalse(state.get("option_selected"))


if __name__ == "__main__":
    unittest.main()
