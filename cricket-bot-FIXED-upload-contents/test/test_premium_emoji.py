import unittest

from src.premium_emoji import PremiumEmoji, custom_emoji_from_message, is_emoji_error


class PremiumEmojiTests(unittest.TestCase):
    def setUp(self):
        self.premium = PremiumEmoji({"🏏": "111", "⚙": "222"})

    def test_wraps_mapped_emoji_and_leaves_others_alone(self):
        text = self.premium.apply("🏏 <b>Score</b> 🔥 ⚙️ done")
        self.assertIn('<tg-emoji emoji-id="111">🏏</tg-emoji> <b>Score</b>', text)
        self.assertIn("🔥 ", text)  # not mapped
        self.assertIn('<tg-emoji emoji-id="222">⚙️</tg-emoji>', text)  # variation selector kept

    def test_does_not_touch_tags_code_or_existing_custom_emoji(self):
        html = '<a href="x🏏">🏏</a> <code>🏏</code> <tg-emoji emoji-id="9">🏏</tg-emoji>'
        out = self.premium.apply(html)
        self.assertIn('<a href="x🏏">', out)
        self.assertIn("<code>🏏</code>", out)
        self.assertEqual(out.count("<tg-emoji"), 2)  # the new one in the link + the original

    def test_buttons_move_the_leading_emoji_into_the_icon(self):
        button = self.premium.decorate_button({"text": "🏏 Aggressive", "callback_data": "bat:x"})
        self.assertEqual(button["text"], "Aggressive")
        self.assertEqual(button["icon_custom_emoji_id"], "111")
        plain = {"text": "🔥 Ultra", "callback_data": "bat:y"}
        self.assertEqual(self.premium.decorate_button(plain), plain)
        only_emoji = {"text": "🏏", "callback_data": "z"}
        self.assertEqual(self.premium.decorate_button(only_emoji), only_emoji)

    def test_request_is_only_rewritten_for_html_messages(self):
        request = {"chat_id": 1, "text": "🏏 hi", "parse_mode": "HTML",
                   "reply_markup": {"inline_keyboard": [[{"text": "🏏 Go", "callback_data": "a"}]]}}
        decorated = self.premium.decorate_request("sendMessage", request)
        self.assertIn("tg-emoji", decorated["text"])
        self.assertEqual(decorated["reply_markup"]["inline_keyboard"][0][0]["icon_custom_emoji_id"], "111")
        self.assertIn("🏏", request["text"])  # original untouched, so it can be retried
        self.assertNotIn("tg-emoji", request["text"])
        self.assertIsNone(self.premium.decorate_request("sendMessage", {"chat_id": 1, "text": "🏏 hi"}))
        self.assertIsNone(self.premium.decorate_request("getMe", {}))

    def test_disabled_or_empty_map_changes_nothing(self):
        self.premium.enabled = False
        self.assertIsNone(self.premium.decorate_request("sendMessage", {"text": "🏏", "parse_mode": "HTML"}))
        self.assertFalse(PremiumEmoji())

    def test_reads_custom_emoji_ids_from_message_entities_in_utf16(self):
        message = {
            "text": "😀 🏏🔥",
            "entities": [
                {"type": "custom_emoji", "offset": 3, "length": 2, "custom_emoji_id": "777"},
                {"type": "custom_emoji", "offset": 5, "length": 2, "custom_emoji_id": "888"},
                {"type": "bold", "offset": 0, "length": 2},
            ],
        }
        self.assertEqual(custom_emoji_from_message(message), {"🏏": "777", "🔥": "888"})

    def test_json_round_trip_and_error_detection(self):
        again = PremiumEmoji.from_json(self.premium.to_json())
        self.assertEqual(again.map, self.premium.map)
        self.assertTrue(again.enabled)
        self.assertEqual(PremiumEmoji.from_json('{"🏏": "5"}').map, {"🏏": "5"})
        self.assertEqual(PremiumEmoji.from_json("not json").map, {})
        self.assertTrue(is_emoji_error(RuntimeError("Bad Request: can't parse entities")))
        self.assertFalse(is_emoji_error(RuntimeError("Too Many Requests")))


if __name__ == "__main__":
    unittest.main()
