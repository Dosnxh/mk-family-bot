import unittest
from datetime import datetime
from unittest.mock import patch

# Import the HTTP test fixture first to use temporary storage and offline mode.
from test_http import server
from bot import TZ
import languages

NOW = datetime(2026, 12, 27, 12, 0, tzinfo=TZ)


class LanguageTests(unittest.TestCase):
    def setUp(self):
        server.SESSIONS.clear()
        server.SESSION_LOCKS.clear()
        self.clock = patch("bot.now_local", return_value=NOW)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def test_english_conversation(self):
        self.assertIn("How many people", server.chat("en", "Hello, what do you recommend?"))
        self.assertIn("budget", server.chat("en", "for four people"))
        answer = server.chat("en", "under 15000 tenge")
        self.assertIn("Why:", answer)
        self.assertIn("Total", answer)
        next_reply = server.chat("en", "yes")
        if "Add it?" in next_reply:
            next_reply = server.chat("en", "no")
        self.assertIn("Pickup or delivery", next_reply)
        self.assertEqual(languages.detect("19:00", "en"), "en")

    def test_kazakh_conversation(self):
        self.assertIn("Неше", server.chat("kk", "Сәлем! Не ұсынасыз?"))
        self.assertIn("бюджет", server.chat("kk", "төрт адамға"))
        answer = server.chat("kk", "15000 теңге")
        self.assertIn("Неліктен", answer)
        self.assertIn("Барлығы:", answer)
        next_reply = server.chat("kk", "иә")
        if "Қосамыз ба?" in next_reply:
            next_reply = server.chat("kk", "жоқ")
        self.assertIn("жеткізу", next_reply)

    def test_switch_languages(self):
        self.assertIn("Здравствуйте", server.chat("switch", "Здравствуйте, что посоветуете?"))
        self.assertIn("How many people", server.chat("switch", "Hello, what do you recommend?"))
        self.assertIn("Неше", server.chat("switch", "Сәлем! Не ұсынасыз?"))
        self.assertIn("Какой бюджет", server.chat("switch", "на четверых"))

    def test_booking_and_safety(self):
        with patch("services.now_local", return_value=NOW):
            self.assertIn("Which restaurant", server.chat("book", "Book a table for four tomorrow at 7 pm"))
            answer = server.chat("book", "AFSONA")
            self.assertIn("guests: 4", answer)
            self.assertIn("operator", server.chat("book", "yes"))
        self.assertIn("operator", server.chat("allergy", "I have an allergy to nuts"))
        self.assertIn("оператор", server.chat("allergy-kk", "Жаңғақсыз"))

    def test_codes_and_names(self):
        code = "AbCdEf1234567890123456"
        self.assertIn(code, languages.to_russian("order status " + code, "en"))
        self.assertEqual(languages.detect("AFSONA", "kk"), "kk")
        self.assertEqual(languages.detect("15000 теңге", "kk"), "kk")
        self.assertEqual(languages.detect("да", "ru"), "ru")
        self.assertEqual(languages.detect("Good morning", "ru"), "en")
        self.assertEqual(languages.detect("Не ұсынасыз?", "ru"), "kk")

    def test_checkout_english(self):
        sid = "english-checkout"
        reply = server.chat(sid, "I want pilaf for two under 12000 tenge")
        self.assertIn("Total", reply)
        reply = server.chat(sid, "yes")
        if "Add it?" in reply:
            reply = server.chat(sid, "no")
        self.assertIn("Pickup or delivery", reply)
        server.chat(sid, "pickup")
        server.chat(sid, "14:30")
        reply = server.chat(sid, "card")
        self.assertIn("Dishes:", reply)
        self.assertNotRegex(reply, r"[А-Яа-яЁё]")
        self.assertIn("operator", server.chat(sid, "yes"))

    def test_contextual_hints(self):
        self.assertTrue(server.chat("hint-ru", "Здравствуйте").endswith(languages.HINTS["group_budget"][0]))
        self.assertTrue(server.chat("hint-ru", "на четверых").endswith(languages.HINTS["budget"][0]))
        self.assertTrue(server.chat("hint-en", "Hello").endswith(languages.HINTS["group_budget"][2]))
        self.assertTrue(server.chat("hint-en", "for four people").endswith(languages.HINTS["budget"][2]))
        self.assertTrue(server.chat("hint-kk", "Сәлем").endswith(languages.HINTS["group_budget"][1]))
        self.assertTrue(server.chat("hint-kk", "төрт адамға").endswith(languages.HINTS["budget"][1]))
        for source, kind in [
            ("На какое время?", "time"), ("На какую дату?", "date"),
            ("Самовывоз или доставка?", "method"), ("Как оплатите?", "payment"),
            ("Предлагаю AFSONA. Оформляем?", "confirm"),
            ("Выберите адрес заведения.", "branch"),
        ]:
            self.assertTrue(languages.with_hint(source, "ru", source).endswith(languages.HINTS[kind][0]))
        self.assertEqual(languages.with_hint("Спасибо!", "ru", "Спасибо!"), "Спасибо!")


if __name__ == "__main__":
    unittest.main()
