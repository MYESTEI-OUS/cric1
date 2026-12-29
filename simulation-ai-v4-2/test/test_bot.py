import json
import random
import unittest
import tempfile
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from src.game import BATTING_STYLES, BOWLING_STYLES
from src.bot import TelegramBot


TEAMS_FOR_TEST_SPIN = ("Kuldeep Yadav",)


class TelegramBotTests(unittest.TestCase):
    def test_https_context_is_built_once_and_reused_for_api_requests(self):
        context = object()
        with patch("src.bot.build_https_context", return_value=context) as build_context:
            with patch("src.bot.urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.read.return_value = (
                    b'{"ok": true, "result": true}'
                )
                bot = TelegramBot("test-token", database_path=":memory:")

                bot.api("getMe")
                bot.api("getMe")

        build_context.assert_called_once_with()
        self.assertEqual(urlopen.call_count, 2)
        self.assertIs(urlopen.call_args_list[0].kwargs["context"], context)
        self.assertIs(urlopen.call_args_list[1].kwargs["context"], context)

    def setUp(self):
        self.bot = TelegramBot("test-token", database_path=":memory:")
        self.bot.username = "cricket_simulator_bot"
        self.api_calls = []
        # Random extras and dropped catches make score assertions flaky; tests that need them set them.
        self.bot.rules.update(wide=0.0, no_ball=0.0, bye=0.0, drop_catch=0.0)
        random.seed(2024)
        self.bot.toss_delay = 0
        self.bot.default_ui = "classic"  # the V3 text layout; V4 tests switch to broadcast explicitly

        def fake_api(method, parameters=None):
            self.api_calls.append((method, parameters))
            if method == "sendMessage":
                return {"message_id": 77}
            return True

        self.bot.api = fake_api

    def test_webhook_server_checks_secret_and_handles_telegram_updates(self):
        message = {
            "chat": {"id": 12, "type": "private"},
            "from": {"id": 12},
            "text": "/start",
        }
        with patch.dict("os.environ", {"PORT": "0"}):
            server = self.bot.create_webhook_server("expected-secret")

        def request(path, method="GET", secret=None, body=None):
            result = {}

            def send_request():
                headers = {}
                data = None
                if secret:
                    headers["X-Telegram-Bot-Api-Secret-Token"] = secret
                if body is not None:
                    headers["Content-Type"] = "application/json"
                    data = json.dumps(body).encode()
                request = Request(
                    f"http://127.0.0.1:{server.server_port}{path}",
                    data=data,
                    headers=headers,
                    method=method,
                )
                try:
                    with urlopen(request, timeout=2) as response:
                        result["status"] = response.status
                except HTTPError as error:
                    result["status"] = error.code

            thread = threading.Thread(target=send_request)
            thread.start()
            server.handle_request()
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
            return result["status"]

        try:
            self.assertEqual(request("/health"), 200)
            self.assertEqual(
                request("/telegram", method="POST", secret="wrong", body={}),
                403,
            )
            with patch.object(self.bot, "handle_message") as handle_message:
                self.assertEqual(
                    request(
                        "/telegram",
                        method="POST",
                        secret="expected-secret",
                        body={"message": message},
                    ),
                    200,
                )
                handle_message.assert_called_once_with(message)
            with patch.object(
                self.bot,
                "handle_message",
                side_effect=RuntimeError("Telegram API sendMessage failed (HTTP 429)"),
            ):
                self.assertEqual(
                    request(
                        "/telegram",
                        method="POST",
                        secret="expected-secret",
                        body={"message": message},
                    ),
                    200,
                )
        finally:
            server.server_close()

    def callback(self, data, user_id=1, first_name=None, chat_id=-100, message_id=None):
        # Press a button on the bot's current message (its ID changes when a scorecard is reposted).
        current = self.bot.sessions.get(chat_id)
        message_id = message_id or (current or {}).get("message_id") or 77
        self.bot.handle_callback(
            {
                "id": f"callback-{len(self.api_calls)}",
                "from": {"id": user_id, "first_name": first_name or f"Player {user_id}"},
                "data": data,
                "message": {
                    "message_id": message_id,
                    "chat": {
                        "id": chat_id,
                        "type": "private" if chat_id > 0 else "supergroup",
                    },
                },
            }
        )

    def run_toss(self, chat_id=-100, user_id=1):
        """Host calls heads, wins the toss and chooses to bat first."""
        with patch("src.bot.random.choice", return_value="heads"):
            self.callback("toss-call:heads", user_id=user_id, chat_id=chat_id)
        self.callback("toss-choice:bat", user_id=user_id, chat_id=chat_id)

    def start_group_match_at_home_team(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1, "first_name": "Home captain"},
            "text": "/newmatch",
        })
        self.callback("join", user_id=2, first_name="Away captain")
        self.run_toss()

    def start_vs_bot_at_home_team(self, chat_id=12, command="/vsbot"):
        self.bot.handle_message({
            "chat": {"id": chat_id, "type": "private"},
            "from": {"id": 1, "first_name": "Solo player"},
            "text": command,
        })
        self.run_toss(chat_id=chat_id)

    def create_ready_match(self):
        self.start_group_match_at_home_team()
        self.callback("team:home:india", user_id=1)
        self.callback("team:away:australia", user_id=2)
        self.callback("overs:2", user_id=1)
        self.callback("pitch:green", user_id=1)
        for index in range(11):
            self.callback(f"xi:home:{index}", user_id=1)
        self.callback("xi-confirm:home", user_id=1)
        for index in range(11):
            self.callback(f"xi:away:{index}", user_id=2)
        self.callback("xi-confirm:away", user_id=2)
        self.callback("start-match", user_id=1)

    def test_requires_a_group_for_multiplayer_matches(self):
        self.bot.handle_message({"chat": {"id": 12, "type": "private"}, "from": {"id": 1}, "text": "/newmatch"})
        self.assertNotIn(12, self.bot.sessions)
        self.assertIn("Telegram group", self.last_text())

    def test_match_sessions_restore_from_sqlite_and_cancel_is_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "matches.sqlite3"
            bot = TelegramBot("test-token", database_path=database_path)
            bot.api = lambda method, parameters=None: (
                {"message_id": 77} if method == "sendMessage" else True
            )
            bot.handle_update({
                "message": {
                    "chat": {"id": -100, "type": "supergroup"},
                    "from": {"id": 1, "first_name": "Host"},
                    "text": "/newmatch",
                }
            })

            restored_bot = TelegramBot("test-token", database_path=database_path)
            self.assertEqual(restored_bot.sessions[-100]["stage"], "join")
            self.assertEqual(restored_bot.sessions[-100]["captains"]["home"], 1)

            restored_bot.api = lambda method, parameters=None: True
            restored_bot.handle_update({
                "message": {
                    "chat": {"id": -100, "type": "supergroup"},
                    "from": {"id": 1},
                    "text": "/cancel",
                }
            })
            restarted_bot = TelegramBot("test-token", database_path=database_path)
            self.assertNotIn(-100, restarted_bot.sessions)

            bot.database.close()
            restored_bot.database.close()
            restarted_bot.database.close()

    def test_callback_is_acknowledged_before_scorecard_edit(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Host"},
        )
        self.api_calls.clear()

        self.callback("join", user_id=2)

        self.assertEqual(self.api_calls[0][0], "answerCallbackQuery")
        self.assertEqual(self.api_calls[1][0], "editMessageText")

    def test_commands_accept_arguments_and_this_bots_username_mention(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1, "first_name": "Host"},
            "text": "/NEWMATCH@Cricket_Simulator_Bot please",
        })
        self.assertEqual(self.bot.sessions[-100]["stage"], "join")

    def test_commands_addressed_to_another_bot_are_ignored(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1, "first_name": "Host"},
            "text": "/newmatch@some_other_bot",
        })
        self.assertNotIn(-100, self.bot.sessions)
        self.assertEqual(self.api_calls, [])

    def test_play_commands_start_the_correct_league(self):
        self.bot.handle_message({
            "chat": {"id": -101, "type": "supergroup"},
            "from": {"id": 1, "first_name": "Host"},
            "text": "/playipl",
        })
        self.assertEqual(self.bot.sessions[-101]["league"], "ipl")
        self.assertEqual(self.bot.sessions[-101]["stage"], "join")

        self.bot.handle_message({
            "chat": {"id": -102, "type": "supergroup"},
            "from": {"id": 1, "first_name": "Host"},
            "text": "/playint",
        })
        self.assertEqual(self.bot.sessions[-102]["league"], "international")
        self.assertEqual(self.bot.sessions[-102]["stage"], "join")

    def test_vs_bot_commands_create_private_matches_for_both_leagues(self):
        self.bot.handle_message({
            "chat": {"id": 12, "type": "private"},
            "from": {"id": 1, "first_name": "Solo player"},
            "text": "/vsbot",
        })
        self.assertEqual(self.bot.sessions[12]["league"], "international")
        self.assertTrue(self.bot.sessions[12]["vs_bot"])
        self.assertEqual(self.bot.sessions[12]["stage"], "toss_call")

        self.bot.handle_message({
            "chat": {"id": 13, "type": "private"},
            "from": {"id": 2, "first_name": "IPL player"},
            "text": "/vsbotipl",
        })
        self.assertEqual(self.bot.sessions[13]["league"], "ipl")
        self.assertTrue(self.bot.sessions[13]["vs_bot"])

    def test_vs_bot_match_auto_selects_opponent_and_plays_bot_bowling_turns(self):
        chat_id = 12
        self.start_vs_bot_at_home_team(chat_id)
        self.callback("team:home:india", user_id=1, chat_id=chat_id)
        game = self.bot.sessions[chat_id]

        self.assertEqual(game["stage"], "overs")
        self.assertNotEqual(game["teams"]["home"], game["teams"]["away"])
        self.assertEqual(len(game["lineups"]["away"]), 11)

        self.callback("overs:2", user_id=1, chat_id=chat_id)
        self.callback("pitch:green", user_id=1, chat_id=chat_id)
        self.assertEqual(game["stage"], "home_xi")
        for index in range(11):
            self.callback(f"xi:home:{index}", user_id=1, chat_id=chat_id)
        self.callback("xi-confirm:home", user_id=1, chat_id=chat_id)
        self.callback("start-match", user_id=1, chat_id=chat_id)
        self.assertEqual(game["phase"], "bat")

        game["show_commentary"] = True
        self.callback("bat:aggressive", user_id=1, chat_id=chat_id)
        self.assertEqual(game["innings"]["match"]["balls"], 1)
        self.assertEqual(game["phase"], "bat")
        self.assertIn("Last ball:", self.last_text())
        self.assertIn("BALL-BY-BALL COMMENTARY", self.last_text())
        self.assertEqual(
            self.api_calls[-1][1]["reply_markup"]["inline_keyboard"][0][0]["callback_data"],
            "bat:aggressive",
        )

    def test_vs_bot_xi_selection_survives_telegram_edit_rate_limit(self):
        chat_id = 12
        self.start_vs_bot_at_home_team(chat_id)

        calls = []

        def rate_limited_edit(method, parameters=None):
            calls.append(method)
            if method == "editMessageText":
                raise RuntimeError("Telegram API editMessageText failed (HTTP 429)")
            return True

        self.bot.api = rate_limited_edit
        self.callback("team:home:india", user_id=1, chat_id=chat_id)
        self.callback("overs:2", user_id=1, chat_id=chat_id)
        self.callback("pitch:green", user_id=1, chat_id=chat_id)
        game = self.bot.sessions[chat_id]
        self.assertEqual(game["stage"], "home_xi")

        self.callback("xi:home:0", user_id=1, chat_id=chat_id)

        self.assertEqual(game["lineups"]["home"], [0])
        self.assertEqual(game["stage"], "home_xi")
        self.assertNotIn("sendMessage", calls)

    def test_vs_bot_batting_turn_automatically_faces_user_selected_bowling(self):
        chat_id = 12
        self.start_vs_bot_at_home_team(chat_id)
        self.callback("team:home:india", user_id=1, chat_id=chat_id)
        self.callback("overs:2", user_id=1, chat_id=chat_id)
        self.callback("pitch:balanced", user_id=1, chat_id=chat_id)
        for index in range(11):
            self.callback(f"xi:home:{index}", user_id=1, chat_id=chat_id)
        self.callback("xi-confirm:home", user_id=1, chat_id=chat_id)
        self.callback("start-match", user_id=1, chat_id=chat_id)

        def finish_first_innings(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] = 12
            match["score"] = 24
            return {"outcome": "four", "runs": 4, "over": "2.0"}

        def reach_target(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] = 25
            return {"outcome": "one", "runs": 1, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=finish_first_innings):
            self.callback("bat:aggressive", user_id=1, chat_id=chat_id)
        game = self.bot.sessions[chat_id]
        self.assertEqual(game["stage"], "innings_break")
        self.callback("second-innings", user_id=1, chat_id=chat_id)
        self.assertEqual(game["batting_side"], "away")
        self.assertEqual(game["phase"], "bowl")
        self.assertIn("Choose bowling style:", self.last_text())
        with patch("src.bot.simulate_ball", side_effect=reach_target):
            self.callback("bowl:variation", user_id=1, chat_id=chat_id)

        self.assertEqual(game["stage"], "complete")
        self.assertEqual(game["results"][1]["score"], 25)
        self.assertIn("🏆 <b>MATCH NET RUN RATE (NRR)</b>", self.last_text())

    def test_scorecard_shows_striker_and_bowler_rotation(self):
        self.create_ready_match()
        self.callback("bat:aggressive", user_id=1)
        self.assertIn("Strike:", self.last_text())
        self.assertIn("Current bowler:", self.last_text())
        self.assertIn("Next bowler:", self.last_text())

    def test_live_scorecard_shows_run_rates_batter_rates_and_bowler_figures(self):
        self.create_ready_match()

        text = self.last_text()
        self.assertIn("Run rate (RR/CRR): 0.00 runs/over", text)
        self.assertIn("Batting SR: 0.00 | Non-striker SR: 0.00", text)
        self.assertIn("Current bowler:", text)
        self.assertIn("Econ 0.00", text)
        self.assertEqual(self.api_calls[-1][1]["parse_mode"], "HTML")

        game = self.bot.sessions[-100]
        game["captain_names"]["home"] = "<Captain & Co>"
        self.assertIn("&lt;Captain &amp; Co&gt;", self.bot.scorecard_text(game))

    def test_refresh_redraws_live_match_scorecard_and_controls(self):
        self.create_ready_match()
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/refresh",
        })

        method, parameters = self.api_calls[-1]
        self.assertEqual(method, "editMessageText")
        self.assertIn("Score: 0/0 (0.0/2 overs)", parameters["text"])
        self.assertIn("Choose batting approach:", parameters["text"])
        self.assertIn("reply_markup", parameters)

    def test_completed_scorecard_clears_old_buttons_without_duplicate_fallback(self):
        game = {"chat_id": -100, "message_id": 77}

        def unchanged_message(method, parameters=None):
            self.api_calls.append((method, parameters))
            raise RuntimeError("Bad Request: message is not modified")

        self.bot.api = unchanged_message
        self.bot.edit(game, "Match complete")

        self.assertEqual(len(self.api_calls), 1)
        self.assertEqual(self.api_calls[0][0], "editMessageText")
        self.assertEqual(
            self.api_calls[0][1]["reply_markup"],
            {"inline_keyboard": []},
        )

    def test_stale_buttons_cannot_change_current_match(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Host"},
        )
        game = self.bot.sessions[-100]
        game["message_id"] = 88

        self.callback("join", user_id=2, message_id=77)

        self.assertEqual(game["stage"], "join")
        self.assertIsNone(game["captains"]["away"])
        self.assertIn("out of date", self.last_text())

    def test_branding_labels_are_clear_for_international_and_ipl_modes(self):
        self.assertEqual(self.bot.league_name("international"), "International")
        self.assertEqual(self.bot.league_name("ipl"), "IPL Franchise")
        self.assertEqual(self.bot.mode_badge("international"), "🌍 International Cricket")
        self.assertEqual(self.bot.mode_badge("ipl"), "🏆 IPL Franchise")
        self.assertIn("IPL Franchise", str(self.bot.mode_keyboard()))
        self.assertIn("International Cricket", str(self.bot.mode_keyboard()))
        self.assertIn("India", self.bot.team_badge("india"))

    def test_ping_members_and_refresh_commands_are_available(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/ping",
        })
        self.assertIn("Pong!", self.last_text())

        def fake_members(method, parameters=None):
            self.api_calls.append((method, parameters))
            if method == "getChatMembersCount":
                return 24
            return {"message_id": 78}

        self.bot.api = fake_members
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/members",
        })
        self.assertIn("Group members: 24", self.last_text())

        self.bot.create_lobby({"id": -101, "type": "supergroup"}, {"id": 1, "first_name": "Host"})
        self.bot.handle_message({
            "chat": {"id": -101, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/refresh",
        })
        self.assertIn("Another group member should join", self.last_text())

    def test_unknown_command_gets_helpful_response(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/newmatchplease",
        })
        self.assertIn("Unknown command", self.last_text())

    def test_newmatch_does_not_discard_an_active_match(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Host"},
        )
        current_game = self.bot.sessions[-100]
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 2, "first_name": "Other member"},
            "text": "/newmatch",
        })
        self.assertIs(self.bot.sessions[-100], current_game)
        self.assertIn("Use /cancel", self.last_text())

    def test_cancel_is_host_only_and_help_does_not_reset_match(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Host"},
        )
        current_game = self.bot.sessions[-100]
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 2},
            "text": "/cancel",
        })
        self.assertIs(self.bot.sessions[-100], current_game)
        self.assertIn("Only the match host", self.last_text())

        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 2},
            "text": "/help",
        })
        self.assertIs(self.bot.sessions[-100], current_game)
        self.assertIn("/newmatch", self.api_calls[-2][1]["text"])

    def test_targeted_command_is_ignored_before_bot_username_is_known(self):
        self.bot.username = None
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/newmatch@cricket_simulator_bot",
        })
        self.assertNotIn(-100, self.bot.sessions)

    def test_team_selection_falls_back_to_new_message_if_edit_fails(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Home captain"},
        )
        fallback_messages = []

        def fail_edit_but_send(method, parameters=None):
            if method == "editMessageText":
                raise RuntimeError("edit failed")
            fallback_messages.append((method, parameters))
            return {"message_id": 88}

        self.bot.api = fail_edit_but_send
        self.callback("join", user_id=2)
        game = self.bot.sessions[-100]
        self.assertEqual(game["stage"], "toss_call")
        self.assertEqual(game["message_id"], 88)
        self.assertEqual(fallback_messages[-1][0], "sendMessage")
        self.assertIn("TOSS TIME", fallback_messages[-1][1]["text"])

    def test_expired_callback_ack_does_not_block_player_selection(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Home captain"},
        )
        self.bot.sessions[-100]["stage"] = "home_xi"
        self.bot.sessions[-100]["teams"]["home"] = "india"
        self.bot.sessions[-100]["captains"]["away"] = 2
        self.bot.api = lambda method, parameters=None: (
            (_ for _ in ()).throw(RuntimeError("callback query is too old"))
            if method == "answerCallbackQuery"
            else True
        )

        self.callback("xi:home:0", user_id=1)

        self.assertEqual(self.bot.sessions[-100]["lineups"]["home"], [0])

    def test_full_lobby_setup_and_captain_permissions(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        self.assertEqual(game["stage"], "live")
        self.assertEqual(game["teams"], {"home": "india", "away": "australia"})
        self.assertEqual(len(game["lineups"]["home"]), 11)
        self.assertEqual(len(game["lineups"]["away"]), 11)
        self.assertEqual(game["overs_limit"], 2)
        self.assertEqual(game["pitch"], "green")
        self.assertEqual(game["batting_side"], "home")
        self.assertIn("0/0 (0.0/2 overs)", self.last_text())
        self.callback("bat:aggressive", user_id=2)
        self.assertIn("Only the batting captain", self.last_text())

    def test_captains_play_delivery_and_scorecard_updates(self):
        self.create_ready_match()
        self.callback("bat:ultra", user_id=1)

        def fake_delivery(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] += 4
            return {"outcome": "four", "runs": 4, "over": "0.1"}

        self.bot.sessions[-100]["show_commentary"] = True
        with patch("src.bot.simulate_ball", side_effect=fake_delivery):
            self.callback("bowl:knuckle", user_id=2)

        game = self.bot.sessions[-100]
        self.assertEqual(game["phase"], "bat")
        self.assertIn("Score: 4/0 (0.1/2 overs)", self.last_text())
        self.assertIn("Run rate (RR/CRR): 24.00 runs/over", self.last_text())
        self.assertIn("Batting SR: 400.00", self.last_text())
        self.assertIn("FOUR!", self.last_text())
        self.assertIn("BALL-BY-BALL COMMENTARY", self.last_text())
        self.assertIn("finds the boundary", self.last_text())
        self.assertIn("R(B)", self.last_text())

    def test_wicket_is_counted_once_in_scorecard(self):
        self.create_ready_match()
        self.callback("bat:aggressive", user_id=1)

        def fake_wicket(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["wickets"] += 1
            return {"outcome": "wicket", "runs": 0, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=fake_wicket):
            self.callback("bowl:variation", user_id=2)
        self.assertIn("Score: 0/1 (0.1/2 overs)", self.last_text())
        innings = self.bot.sessions[-100]["innings"]
        self.assertEqual(innings["striker"], 2)
        self.assertEqual(innings["non_striker"], 1)

    def test_odd_runs_rotate_batting_strike(self):
        self.create_ready_match()
        self.callback("bat:rotate", user_id=1)

        def fake_single(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] += 1
            return {"outcome": "one", "runs": 1, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=fake_single):
            self.callback("bowl:defensive", user_id=2)
        innings = self.bot.sessions[-100]["innings"]
        self.assertEqual(innings["striker"], 1)
        self.assertEqual(innings["non_striker"], 0)

    def test_match_transitions_to_chase_and_declares_winner(self):
        self.create_ready_match()
        self.callback("bat:aggressive", user_id=1)

        def finish_first_innings(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] = 12
            match["score"] = 24
            return {"outcome": "four", "runs": 4, "over": "2.0"}

        with patch("src.bot.simulate_ball", side_effect=finish_first_innings):
            self.callback("bowl:aggressive", user_id=2)
        game = self.bot.sessions[-100]
        self.assertEqual(game["stage"], "innings_break")
        self.assertEqual(game["results"][0]["score"], 24)

        self.callback("second-innings", user_id=1)
        self.assertEqual(game["batting_side"], "away")
        self.assertIn("Required RR (RRR): 12.50", self.last_text())
        self.callback("bat:aggressive", user_id=2)

        def reach_target(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] = 25
            return {"outcome": "one", "runs": 1, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=reach_target):
            self.callback("bowl:aggressive", user_id=1)
        self.assertEqual(game["stage"], "complete")
        self.assertIn("Australia win by 10 wickets!", self.last_text())
        text = self.last_text()
        self.assertIn("🏆 <b>MATCH NET RUN RATE (NRR)</b>", text)
        self.assertIn("🟢🥇 <b>Best NRR:</b> 🌏 Australia <b>+138.00</b>", text)
        self.assertIn("🔴 🇮🇳 India <b>-138.00</b>", text)

    def test_match_nrr_section_marks_a_tie_without_selecting_a_leader(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        game["innings_number"] = 2
        game["results"] = [
            {"side": "home", "team": "India", "score": 24, "wickets": 0, "balls": 12},
            {"side": "away", "team": "Australia", "score": 24, "wickets": 0, "balls": 12},
        ]
        game["stage"] = "complete"
        text = self.bot.scorecard_text(game, "The match is tied!")

        self.assertIn("🤝 Net run rate is tied", text)
        self.assertNotIn("🥇 Best NRR:", text)


    # ------------------------------------------------------------------
    # Toss, help and commentary
    # ------------------------------------------------------------------
    def open_group_toss(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "Home captain"},
        )
        self.callback("join", user_id=2, first_name="Away captain")

    def test_toss_winner_chooses_bat_or_bowl_when_host_wins(self):
        self.open_group_toss()
        with patch("src.bot.random.choice", return_value="heads"):
            self.callback("toss-call:heads", user_id=1)
        game = self.bot.sessions[-100]
        text = self.last_text()
        self.assertEqual(game["stage"], "toss_decision")
        self.assertEqual(game["toss"]["winner"], "home")
        self.assertIn("won the toss", text)
        self.assertIn("Home captain", text)
        self.assertIn("Bat first", text)
        self.assertEqual(self.api_calls[-1][1]["parse_mode"], "HTML")
        buttons = str(self.api_calls[-1][1]["reply_markup"])
        self.assertIn("toss-choice:bat", buttons)
        self.assertIn("toss-choice:bowl", buttons)

        # The loser cannot decide; the winner can.
        self.callback("toss-choice:bowl", user_id=2)
        self.assertEqual(game["stage"], "toss_decision")
        self.callback("toss-choice:bowl", user_id=1)
        self.assertEqual(game["stage"], "home_team")
        self.assertEqual(game["first_batting"], "away")
        self.assertIn("chose to", self.last_text())
        self.assertIn("will bowl first", self.last_text())

    def test_toss_winner_chooses_bat_or_bowl_when_away_captain_wins(self):
        self.open_group_toss()
        with patch("src.bot.random.choice", return_value="tails"):
            self.callback("toss-call:heads", user_id=1)
        game = self.bot.sessions[-100]
        self.assertEqual(game["toss"]["winner"], "away")
        self.assertIn("Away captain", self.last_text())

        # Only the away captain (toss winner) can choose.
        self.callback("toss-choice:bat", user_id=1)
        self.assertEqual(game["stage"], "toss_decision")
        self.callback("toss-choice:bat", user_id=2)
        self.assertEqual(game["first_batting"], "away")
        self.assertEqual(game["stage"], "home_team")

    def test_only_host_can_call_the_toss(self):
        self.open_group_toss()
        self.callback("toss-call:heads", user_id=2)
        self.assertEqual(self.bot.sessions[-100]["stage"], "toss_call")
        self.assertIn("Only the host", self.last_text())

    def test_toss_command_redraws_toss_and_explains_when_no_match(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/toss",
        })
        self.assertIn("No toss yet", self.last_text())

        self.open_group_toss()
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/toss",
        })
        self.assertEqual(self.api_calls[-1][0], "editMessageText")
        self.assertIn("TOSS TIME", self.last_text())

        with patch("src.bot.random.choice", return_value="heads"):
            self.callback("toss-call:heads", user_id=1)
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/toss",
        })
        self.assertIn("won the toss", self.last_text())

    def test_toss_screens_escape_captain_names(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "<Home & Co>"},
        )
        self.callback("join", user_id=2, first_name="Away")
        self.assertIn("&lt;Home &amp; Co&gt;", self.last_text())

    def test_vs_bot_toss_always_lets_the_winner_decide(self):
        self.bot.handle_message({
            "chat": {"id": 12, "type": "private"},
            "from": {"id": 1, "first_name": "Solo player"},
            "text": "/vsbot",
        })
        with patch("src.bot.random.choice", return_value="heads"):
            self.callback("toss-call:heads", user_id=1, chat_id=12)
        self.assertEqual(self.bot.sessions[12]["stage"], "toss_decision")
        self.assertIn("Solo player", self.last_text())

        self.bot.handle_message({
            "chat": {"id": 13, "type": "private"},
            "from": {"id": 1, "first_name": "Solo player"},
            "text": "/vsbot",
        })
        with patch("src.bot.random.choice", side_effect=["tails", "bowl"]):
            self.callback("toss-call:heads", user_id=1, chat_id=13)
        game = self.bot.sessions[13]
        self.assertEqual(game["toss"]["winner"], "away")
        self.assertEqual(game["toss"]["decision"], "bowl")
        self.assertEqual(game["first_batting"], "home")
        self.assertIn("Cricket AI", self.last_text())

    def last_text(self):
        """Text of the newest sendMessage/editMessageText (ignores a trailing deleteMessage)."""
        for method, parameters in reversed(self.api_calls):
            if parameters and "text" in parameters:
                return parameters["text"]
        raise AssertionError("no message with text was sent")

    def test_store_sends_a_backup_file_and_restore_loads_it(self):
        uploads = []

        def fake_upload(method, fields, file_field, filename, data, content_type="image/png"):
            uploads.append((method, fields, filename, data, content_type))
            return True

        self.bot.api_upload = fake_upload
        private = {"id": 5, "type": "private"}
        self.bot.handle_message({"chat": private, "from": {"id": 5, "first_name": "Asha"}, "text": "/store"})
        self.assertEqual(uploads[0][0], "sendDocument")
        self.assertEqual(uploads[0][4], "application/json")
        backup = uploads[0][3]

        self.bot.accounts.adjust_coins(5, -1000, "test spend")
        self.bot.download_file = lambda file_id, limit: backup
        self.bot.handle_message({
            "chat": private, "from": {"id": 5}, "text": "/restore",
            "reply_to_message": {"document": {"file_id": "abc"}},
        })
        self.assertIn("older", self.last_text())  # replay of an outdated backup is refused

    def test_store_is_private_chat_only(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"}, "from": {"id": 5}, "text": "/store",
        })
        self.assertIn("private chat", self.last_text())

    def test_help_is_formatted_and_lists_every_command(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/help",
        })
        text = self.api_calls[-2][1]["text"]
        self.assertEqual(self.api_calls[-2][1]["parse_mode"], "HTML")
        for command in (
            "/playint", "/newmatch", "/playipl", "/vsbot", "/vsbotipl",
            "/toss", "/refresh", "/cancel", "/ping", "/members", "/help",
        ):
            self.assertIn(command, text)
        self.assertIn("MATCH FLOW", text)
        self.assertLess(len(text), 4096)

    def test_ball_commentary_has_colour_variety_and_names(self):
        for outcome, runs in (
            ("wicket", 0), ("six", 6), ("four", 4), ("dot", 0), ("one", 1), ("two", 2),
        ):
            lines = {
                self.bot.ball_commentary("Bumrah", "Smith", outcome, runs, variant=index)
                for index in range(4)
            }
            self.assertGreater(len(lines), 1)
            for line in lines:
                self.assertIn("Bumrah", line)
                self.assertIn("Smith", line)
        self.assertTrue(
            self.bot.ball_commentary("A", "B", "wicket", 0).startswith("🔴")
        )
        self.assertTrue(
            self.bot.ball_commentary("A", "B", "four", 4).startswith("🔵")
        )

    def test_end_of_over_commentary_and_long_innings_fit_in_one_message(self):
        self.create_ready_match()
        self.bot.sessions[-100]["show_commentary"] = True

        def fake_dot(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            return {"outcome": "dot", "runs": 0, "over": f"{(match['balls'] - 1) // 6}.{(match['balls'] - 1) % 6 + 1}"}

        with patch("src.bot.simulate_ball", side_effect=fake_dot):
            for _ in range(6):
                self.callback("bat:defensive", user_id=1)
                self.callback("bowl:defensive", user_id=2)
        text = self.last_text()
        self.assertIn("End of over 1", text)
        self.assertLess(len(text), 4096)


    # ------------------------------------------------------------------
    # Over-by-over simulation
    # ------------------------------------------------------------------
    def create_ready_match_stage_only(self):
        """Like create_ready_match but stops on the ready screen."""
        self.start_group_match_at_home_team()
        self.callback("team:home:india", user_id=1)
        self.callback("team:away:australia", user_id=2)
        self.callback("overs:2", user_id=1)
        self.callback("pitch:green", user_id=1)
        for index in range(11):
            self.callback(f"xi:home:{index}", user_id=1)
        self.callback("xi-confirm:home", user_id=1)
        for index in range(11):
            self.callback(f"xi:away:{index}", user_id=2)
        self.callback("xi-confirm:away", user_id=2)

    @staticmethod
    def fake_ball_factory(outcome, runs):
        def fake_ball(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] += runs
            if outcome == "wicket":
                match["wickets"] += 1
            ball = match["balls"] - 1
            return {"outcome": outcome, "runs": runs, "over": f"{ball // 6}.{ball % 6 + 1}"}
        return fake_ball

    def test_ready_screen_offers_ball_by_ball_and_over_by_over(self):
        self.create_ready_match_stage_only()
        game = self.bot.sessions[-100]
        self.assertEqual(game["stage"], "ready")
        buttons = str(self.api_calls[-1][1]["reply_markup"])
        self.assertIn("start-match'", buttons)
        self.assertIn("start-match-over", buttons)
        self.assertIn("Over by over", self.last_text())

    def test_over_by_over_plays_a_whole_over_with_ball_by_ball_commentary(self):
        self.create_ready_match_stage_only()
        self.callback("start-match-over", user_id=1)
        game = self.bot.sessions[-100]
        self.assertEqual(game["sim_mode"], "over")
        self.assertIn("applies to the whole over", self.last_text())

        game["show_commentary"] = True
        self.callback("bat:aggressive", user_id=1)
        self.assertEqual(game["innings"]["match"]["balls"], 0)
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("four", 4)):
            self.callback("bowl:variation", user_id=2)

        innings = game["innings"]
        text = self.last_text()
        self.assertEqual(innings["match"]["balls"], 6)
        self.assertEqual(innings["match"]["score"], 24)
        self.assertEqual(game["phase"], "bat")
        self.assertEqual(innings["last_over"]["runs"], 24)
        self.assertEqual(innings["last_over"]["balls"], ["4"] * 6)
        self.assertIn("OVER 1 SUMMARY", text)
        self.assertIn("BALL-BY-BALL COMMENTARY", text)
        self.assertGreaterEqual(text.count("🔵 "), 6)  # one blue dot per four
        self.assertIn("End of over 1", text)
        self.assertIn("Score: 24/0 (1.0/2 overs)", text)
        self.assertIn("Over by over", text)

    def test_over_by_over_shows_wickets_and_stops_when_innings_ends(self):
        self.create_ready_match_stage_only()
        self.callback("start-match-over", user_id=1)
        game = self.bot.sessions[-100]
        self.callback("bat:aggressive", user_id=1)
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("wicket", 0)):
            self.callback("bowl:aggressive", user_id=2)
        self.assertEqual(game["innings"]["match"]["wickets"], 6)
        self.assertEqual(game["innings"]["last_over"]["balls"], ["W"] * 6)
        self.assertIn("6 wkts", self.last_text())

        # Second over: the innings ends when 10 wickets have fallen (4 more balls).
        self.callback("bat:aggressive", user_id=1)
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("wicket", 0)):
            self.callback("bowl:aggressive", user_id=2)
        self.assertEqual(game["innings"]["match"]["wickets"], 10)
        self.assertEqual(game["innings"]["match"]["balls"], 10)
        self.assertEqual(game["stage"], "innings_break")

    def test_over_by_over_stops_mid_over_when_chase_is_complete(self):
        self.create_ready_match_stage_only()
        self.callback("start-match-over", user_id=1)
        game = self.bot.sessions[-100]
        game["innings_number"] = 2
        game["target"] = 5
        game["results"] = [{
            "side": "away", "team": "Australia", "score": 4, "wickets": 0,
            "balls": 6, "milestones": [], "best_partnership": None,
        }]
        self.callback("bat:aggressive", user_id=1)
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("four", 4)):
            self.callback("bowl:aggressive", user_id=2)
        self.assertEqual(game["innings"]["match"]["balls"], 2)
        self.assertEqual(game["stage"], "complete")
        self.assertIn("win by 10 wickets", self.last_text())

    def test_host_can_switch_between_ball_and_over_mode_mid_match(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        self.assertEqual(game["sim_mode"], "ball")
        self.assertIn("sim-mode:over", str(self.api_calls[-1][1]["reply_markup"]))

        self.callback("sim-mode:over", user_id=2)
        self.assertEqual(game["sim_mode"], "ball")
        self.assertIn("Only the host", self.last_text())

        self.callback("sim-mode:over", user_id=1)
        self.assertEqual(game["sim_mode"], "over")
        self.assertIn("sim-mode:ball", str(self.api_calls[-1][1]["reply_markup"]))
        self.callback("sim-mode:ball", user_id=1)
        self.assertEqual(game["sim_mode"], "ball")

    def test_over_by_over_works_against_the_bot(self):
        self.start_vs_bot_at_home_team()
        game = self.bot.sessions[12]
        self.callback("team:home:india", user_id=1, chat_id=12)
        self.callback("overs:2", user_id=1, chat_id=12)
        self.callback("pitch:green", user_id=1, chat_id=12)
        for index in range(11):
            self.callback(f"xi:home:{index}", user_id=1, chat_id=12)
        self.callback("xi-confirm:home", user_id=1, chat_id=12)
        self.callback("start-match-over", user_id=1, chat_id=12)
        self.assertEqual(game["sim_mode"], "over")

        # Home bats first; picking the batting style makes the bot bowl the whole over.
        self.callback("bat:rotate", user_id=1, chat_id=12)
        self.assertEqual(game["innings"]["match"]["balls"], 6)
        self.assertEqual(game["phase"], "bat")
        self.assertIn("OVER 1 SUMMARY", self.last_text())

    def test_full_over_by_over_innings_fits_telegram_limit(self):
        self.create_ready_match_stage_only()
        self.callback("start-match-over", user_id=1)
        game = self.bot.sessions[-100]
        game["overs_limit"] = 20
        game["innings"]["match"]["overs_limit"] = 20
        for _ in range(19):
            self.callback("bat:aggressive", user_id=1)
            with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("six", 6)):
                self.callback("bowl:variation", user_id=2)
            self.assertLess(len(self.last_text()), 4096)
        self.assertEqual(game["innings"]["match"]["balls"], 114)

    # ------------------------------------------------------------------ 2027 update
    def test_ipl_2027_and_bbl_squads_are_loaded_with_roles(self):
        from src.teams import ROLES, TEAMS, player_role

        leagues = {}
        for team in TEAMS.values():
            leagues.setdefault(team["league"], []).append(team)
        self.assertEqual({k: len(v) for k, v in leagues.items()}, {"international": 10, "ipl": 10, "bbl": 8})
        for team in leagues["ipl"]:
            self.assertGreaterEqual(len(team["players"]), 24)
        for team in leagues["bbl"]:
            self.assertGreaterEqual(len(team["players"]), 16)
        for team in TEAMS.values():
            self.assertEqual(len(set(team["players"])), len(team["players"]), team["name"])
            self.assertTrue(all(name in ROLES for name in team["players"]), team["name"])
            doers = [n for n in team["players"] if player_role(n) in ("BOWL", "AR")]
            self.assertGreaterEqual(len(doers), 5, team["name"])
        self.assertIn("Virat Kohli", TEAMS["royal_challengers_bengaluru"]["players"])
        self.assertIn("Matheesha Pathirana", TEAMS["mumbai_indians"]["players"])
        self.assertIn("Ben Stokes", TEAMS["kolkata_knight_riders"]["players"])
        self.assertIn("Ben Stokes", TEAMS["adelaide_strikers"]["players"])
        self.assertIn("David Warner", TEAMS["sydney_thunder"]["players"])

    def test_fifty_over_matches_are_offered_and_score_like_an_odi(self):
        from src.game import create_match, is_match_over, simulate_ball
        from src.teams import PITCHES

        buttons = [b["callback_data"] for row in self.bot.overs_keyboard() for b in row]
        self.assertIn("overs:50", buttons)
        self.assertEqual(create_match(50)["overs_limit"], 50)
        self.assertEqual(
            self.bot.bowler_quota({"overs_limit": 50, "innings": {"bowler_rotation": ["x"] * 11}}), 10
        )
        rng = random.Random(7)
        scores, wickets = [], []
        for _ in range(300):
            match = create_match(50)
            while not is_match_over(match):
                simulate_ball(
                    match, rng.choice(list(BATTING_STYLES)), rng.choice(list(BOWLING_STYLES)),
                    PITCHES["balanced"]["modifiers"], rng=rng.random,
                )
            scores.append(match["score"])
            wickets.append(match["wickets"])
        average = sum(scores) / len(scores)
        self.assertTrue(230 < average < 340, average)
        self.assertTrue(6 < sum(wickets) / len(wickets) < 10)

    def test_bbl_matches_use_only_bbl_teams(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"}, "from": {"id": 1, "first_name": "Host"},
            "text": "/playbbl",
        })
        game = self.bot.sessions[-100]
        self.assertEqual(game["league"], "bbl")
        self.assertIn("Big Bash", self.last_text())
        self.bot.handle_message({"chat": {"id": 5, "type": "private"}, "from": {"id": 5}, "text": "/vsbotbbl"})
        self.assertEqual(self.bot.sessions[5]["league"], "bbl")
        keyboard = self.bot.team_keyboard("home", "bbl")
        data = [b["callback_data"] for row in keyboard for b in row]
        self.assertIn("mode:bbl", data)
        team_keys = [d.split(":")[2] for d in data if d.startswith("team:")]
        self.assertEqual(len(team_keys), 8)
        self.assertIn("perth_scorchers", team_keys)

    def test_commentary_is_hidden_until_the_host_turns_it_on(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("four", 4)):
            self.callback("bat:aggressive", user_id=1)
            self.callback("bowl:variation", user_id=2)
        self.assertNotIn("BALL-BY-BALL COMMENTARY", self.last_text())
        self.assertIn("Score: 4/0", self.last_text())

        def command(user_id):
            self.bot.handle_message({
                "chat": {"id": -100, "type": "supergroup"}, "from": {"id": user_id}, "text": "/commentary",
            })

        command(2)
        self.assertFalse(game.get("show_commentary"))
        self.assertIn("Only the match host", self.last_text())
        command(1)
        self.assertTrue(game["show_commentary"])
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("four", 4)):
            self.callback("bat:aggressive", user_id=1)
            self.callback("bowl:variation", user_id=2)
        self.assertIn("BALL-BY-BALL COMMENTARY", self.last_text())

    def test_extra_popups_are_off_by_default(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        before = len(self.api_calls)
        self.bot.send_celebrations(game, ["🔥 FIFTY!"])
        self.assertEqual(len(self.api_calls), before)
        game["show_popups"] = True
        self.bot.send_celebrations(game, ["🔥 FIFTY!"])
        self.assertEqual(self.api_calls[-1][0], "sendMessage")

    def test_scorecard_is_reposted_and_the_old_one_deleted_after_every_over(self):
        ids = iter(range(100, 1000))

        def numbered_api(method, parameters=None):
            self.api_calls.append((method, parameters))
            return {"message_id": next(ids)} if method == "sendMessage" else True

        self.bot.api = numbered_api
        self.create_ready_match()
        game = self.bot.sessions[-100]
        start_id = game["message_id"]
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("dot", 0)):
            for ball in range(1, 6):
                mark = len(self.api_calls)
                self.callback("bat:defensive", user_id=1)
                self.callback("bowl:defensive", user_id=2)
                methods = [m for m, _ in self.api_calls[mark:]]
                self.assertNotIn("deleteMessage", methods, f"ball {ball}")
            self.assertEqual(game["message_id"], start_id)
            mark = len(self.api_calls)
            self.callback("bat:defensive", user_id=1)
            self.callback("bowl:defensive", user_id=2)
        new_calls = self.api_calls[mark:]
        sends = [p for m, p in new_calls if m == "sendMessage" and "Score:" in p.get("text", "")]
        deletes = [p for m, p in new_calls if m == "deleteMessage"]
        self.assertEqual(len(sends), 1)
        self.assertEqual(len(deletes), 1)
        self.assertEqual(deletes[0]["message_id"], start_id)
        self.assertNotEqual(game["message_id"], start_id)

    def test_emojiid_command_reads_premium_emoji_ids(self):
        self.bot.handle_message({
            "chat": {"id": 5, "type": "private"}, "from": {"id": 5},
            "text": "/emojiid 🏏",
            "entities": [
                {"type": "bot_command", "offset": 0, "length": 8},
                {"type": "custom_emoji", "offset": 9, "length": 2, "custom_emoji_id": "5368324170671202286"},
            ],
        })
        self.assertIn("5368324170671202286", self.last_text())
        self.assertIn("CUSTOM_EMOJI_MAP", self.last_text())
        self.bot.handle_message({"chat": {"id": 5, "type": "private"}, "from": {"id": 5}, "text": "/emojiid"})
        self.assertIn("no premium emoji are set up yet", self.last_text())

    def test_premium_emoji_are_added_and_dropped_if_telegram_refuses_them(self):
        from src.emoji import CustomEmoji

        bot = TelegramBot("test-token", database_path=":memory:")
        bot.emoji = CustomEmoji({"🏏": "5368324170671202286"})
        sent = []

        def raw_call(method, parameters):
            sent.append(parameters)
            if "tg-emoji" in json.dumps(parameters):
                raise RuntimeError("Telegram API sendMessage failed (HTTP 400): Bad Request: can't parse entities: custom emoji")
            return {"message_id": 1}

        bot._api_call = raw_call
        result = bot.api("sendMessage", {"chat_id": 1, "text": "🏏 hello", "parse_mode": "HTML"})
        self.assertEqual(result, {"message_id": 1})
        self.assertFalse(bot.emoji.enabled)
        self.assertIn("tg-emoji", sent[0]["text"])
        self.assertEqual(sent[1]["text"], "🏏 hello")
        sent.clear()
        bot.api("sendMessage", {"chat_id": 1, "text": "🏏 again", "parse_mode": "HTML"})
        self.assertEqual([p["text"] for p in sent], ["🏏 again"])

    def test_premium_emoji_also_decorate_button_icons(self):
        from src.emoji import CustomEmoji

        emoji = CustomEmoji({"🏏": "111"})
        request = emoji.decorate("sendMessage", {
            "text": "🏏 Score", "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": [[{"text": "🏏 Bat", "callback_data": "x"}]]},
        })
        self.assertEqual(request["text"], '<tg-emoji emoji-id="111">🏏</tg-emoji> Score')
        button = request["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["icon_custom_emoji_id"], "111")
        self.assertEqual(button["text"], "Bat")

    # ------------------------------------------------------------------ V4
    def private_message(self, text, user_id=5, name="Asha", entities=None):
        message = {"chat": {"id": user_id, "type": "private"}, "from": {"id": user_id, "first_name": name}, "text": text}
        self.bot.handle_message(message)

    def sent_texts(self):
        return [p["text"] for m, p in self.api_calls if p and "text" in p]

    def test_start_shows_a_dynamic_dashboard_with_a_welcome_squad(self):
        self.private_message("/start")
        text = self.last_text()
        self.assertIn("Welcome to Simulation AI", text)
        self.assertIn("🪙 Coins  <b>5,000</b>", text)
        self.assertIn("👥 Squad  <b>12 players</b>", text)
        self.assertIn("🏏 Record  <b>0 W / 0 L</b>", text)
        self.assertIn("/daily", text)
        buttons = [b["callback_data"] for row in self.api_calls[-1][1]["reply_markup"]["inline_keyboard"] for b in row]
        self.assertIn("eco:daily", buttons)
        self.private_message("/daily")
        self.private_message("/start")
        text = self.last_text()
        self.assertIn("Welcome back", text)
        self.assertNotIn("<b>5,000</b>", text)  # the balance is read from the database, never hardcoded
        self.assertIn("🔥 Login streak  <b>1 days</b>", text)
        self.assertIn("⏳ 📅 Daily reward in", text)

    def test_rewards_ready_notice_is_sent_once_per_day_in_private_chat(self):
        self.private_message("/ping")
        self.assertTrue(any("Rewards ready for you!" in t for t in self.sent_texts()))
        self.assertIn("login streak resets in", " ".join(self.sent_texts()))
        before = sum("Rewards ready for you!" in t for t in self.sent_texts())
        self.private_message("/ping")
        self.assertEqual(sum("Rewards ready for you!" in t for t in self.sent_texts()), before)

    def test_reward_commands_and_buttons(self):
        self.private_message("/setteam phoniex strikers")
        self.assertIn("phoniex strikers", self.last_text())
        self.private_message("/daily")
        self.assertIn("DAILY REWARD", self.last_text())
        self.private_message("/daily")
        self.assertIn("already claimed", self.last_text())
        self.private_message("/claim")
        self.assertIn("HOURLY CLAIM", self.last_text())
        self.private_message("/claim")
        self.assertIn("Hourly claim ready in", self.last_text())
        self.private_message("/balance")
        self.assertIn("💎 Gems <b>1</b>", self.last_text())
        self.private_message("/gspin")
        pick = [b["callback_data"] for row in self.api_calls[-1][1]["reply_markup"]["inline_keyboard"] for b in row]
        self.assertEqual(pick, ["gs:5:1", "gs:5:2", "gs:5:3"])
        self.bot.handle_callback({
            "id": "c1", "from": {"id": 5, "first_name": "Asha"}, "data": "gs:5:2",
            "message": {"message_id": 900, "chat": {"id": 5, "type": "private"}},
        })
        self.assertIn("Added to your squad", self.last_text())
        self.assertEqual(self.bot.economy.squad_size(5), 13)
        self.private_message("/openpack")
        self.assertIn("Free Pack", self.last_text())
        self.bot.handle_callback({
            "id": "c2", "from": {"id": 5}, "data": "pk:5:free",
            "message": {"message_id": 901, "chat": {"id": 5, "type": "private"}},
        })
        self.assertIn("FREE PACK OPENED", self.last_text())
        # Someone else cannot open my menu.
        self.bot.handle_callback({
            "id": "c3", "from": {"id": 6}, "data": "pk:5:standard",
            "message": {"message_id": 901, "chat": {"id": 5, "type": "private"}},
        })
        self.assertEqual(self.bot.economy.row(5)["coins"] > 3000, True)
        self.private_message("/squad")
        self.assertIn("YOUR SQUAD", self.last_text())
        self.private_message("/commands")
        for command in ("/daily", "/claim", "/gspin", "/openpack", "/leaderboard", "/playbbl", "/emojiid"):
            self.assertIn(command, self.last_text())
        self.private_message("/howto")
        self.assertIn("HOW TO PLAY", self.last_text())
        self.private_message("/profile")
        self.assertIn("phoniex strikers", self.last_text())

    def test_toss_is_a_genuine_fifty_fifty_and_is_saved(self):
        heads = 0
        rounds = 2000
        for number in range(rounds):
            chat = {"id": 1000 + number, "type": "private"}
            self.bot.create_match_lobby(chat, {"id": 7, "first_name": "Toss"}, "international", vs_bot=True)
            self.bot.callback_chat_id = chat["id"]
            self.bot.handle_callback({
                "id": "t", "from": {"id": 7}, "data": "toss-call:heads",
                "message": {"message_id": self.bot.sessions[chat["id"]]["message_id"] or 77, "chat": chat},
            })
            toss = self.bot.sessions[chat["id"]]["toss"]
            heads += toss["result"] == "heads"
            self.assertEqual(toss["winner"] == "home", toss["call"] == toss["result"])
        self.assertTrue(0.46 < heads / rounds < 0.54, heads / rounds)

    def test_toss_screen_uses_team_names_shows_a_flip_frame_and_cannot_be_repeated(self):
        self.private_message("/setteam phoniex strikers")
        self.bot.toss_delay = 0.001
        self.private_message("/vsbot")
        self.assertIn("THE TOSS", self.last_text())
        self.assertIn("phoniex strikers", self.last_text())
        buttons = [b["text"] for row in self.api_calls[-1][1]["reply_markup"]["inline_keyboard"] for b in row]
        self.assertEqual(buttons, ["👑 HEADS", "🪙 TAILS"])
        game = self.bot.sessions[5]
        self.callback("toss-call:tails", user_id=5, chat_id=5)
        self.assertTrue(any("coin spins" in t for t in self.sent_texts()))
        first = dict(game["toss"])
        self.callback("toss-call:heads", user_id=5, chat_id=5)  # a second tap must not re-toss
        self.assertEqual(game["toss"], first)
        self.assertIn("WINS THE TOSS", " ".join(self.sent_texts()))

    def broadcast_match(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        game["ui"] = "broadcast"
        return game

    def test_broadcast_scoreboard_has_every_section_and_valid_html(self):
        from html.parser import HTMLParser

        game = self.broadcast_match()
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("six", 6)):
            for _ in range(7):
                self.callback("bat:aggressive", user_id=1)
                if game["phase"] == "pick_bowler":
                    self.callback(f"pick-bowler:{self.bot.eligible_bowlers(game)[0][0]}", user_id=2)
                self.callback("bowl:variation", user_id=2)
                if game["phase"] == "pick_bowler":
                    self.callback(f"pick-bowler:{self.bot.eligible_bowlers(game)[0][0]}", user_id=2)
        text = self.bot.broadcast_text(game)
        for part in ("SIMULATION AI", "Innings 1", "Match #", "CRR", "Projected", "Partnership", "Last over:",
                     "<blockquote expandable>", "Bowlers (", "Commentary — last over", "scoring bonus"):
            self.assertIn(part, text)

        class Balanced(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack, self.bad = [], 0

            def handle_starttag(self, tag, attrs):
                self.stack.append(tag)

            def handle_endtag(self, tag):
                if not self.stack or self.stack.pop() != tag:
                    self.bad += 1

        parser = Balanced()
        parser.feed(text)
        self.assertEqual((parser.bad, parser.stack), (0, []))
        self.assertLess(len(text), 4000)
        keyboard = [b["callback_data"] for row in self.bot.live_keyboard(game) for b in row]
        for control in ("mg:open", "iv:view", "ip:open", "mb:open"):
            self.assertIn(control, keyboard)

    def test_manage_batting_impact_player_view_and_manage_controls(self):
        game = self.broadcast_match()
        innings = game["innings"]
        # Manage batting: only the batting captain, and the chosen batter walks in next.
        self.callback("mb:open", user_id=2)
        self.assertIn("Only the batting captain", self.last_text())
        self.callback("mb:open", user_id=1)
        self.assertIn("MANAGE BATTING", self.last_text())
        chosen = innings["batters"][6]["name"]
        self.callback("mb:set:6", user_id=1)
        self.assertEqual(innings["batters"][innings["next_batter"]]["name"], chosen)
        # Impact player: bring on a bench player instead of one who has not batted yet.
        self.callback("ip:open", user_id=1)
        keyboard = self.api_calls[-1][1]["reply_markup"]["inline_keyboard"]
        bench_button = keyboard[0][0]["callback_data"]
        self.callback(bench_button, user_id=1)
        keyboard = self.api_calls[-1][1]["reply_markup"]["inline_keyboard"]
        out_button = keyboard[0][0]["callback_data"]
        self.callback(out_button, user_id=1)
        self.assertIn("home", game["impact"])
        self.assertTrue(game["impact_used"]["home"])
        names = [b["name"] for b in innings["batters"]]
        self.assertIn(game["impact"]["home"]["in"], names)
        self.assertNotIn(game["impact"]["home"]["out"], names)
        self.callback("ip:open", user_id=1)
        self.assertIn("already used", self.last_text())
        # Manage menu: host only toggles.
        self.callback("mg:open", user_id=2)
        self.assertIn("MANAGE MATCH", self.last_text())
        self.callback("mg:commentary", user_id=2)
        self.assertFalse(game.get("show_commentary"))
        self.callback("mg:commentary", user_id=1)
        self.assertTrue(game["show_commentary"])
        self.callback("mg:view", user_id=1)
        self.assertEqual(game["ui"], "classic")
        self.callback("mg:view", user_id=1)
        self.callback("mg:back", user_id=1)
        self.assertIn("SIMULATION AI", self.last_text())
        # View match sends a temporary picture that is removed when the next over starts.
        self.bot.api_upload = lambda *a, **k: {"message_id": 4242}
        self.callback("iv:view", user_id=1)
        self.assertEqual(game["temp_messages"], [4242])
        self.bot.clear_temporary(game)
        self.assertNotIn("temp_messages", game)
        self.assertEqual(self.api_calls[-1], ("deleteMessage", {"chat_id": -100, "message_id": 4242}))

    def test_view_command_switches_between_broadcast_and_classic(self):
        game = self.broadcast_match()

        def view(user_id):
            self.bot.handle_message({"chat": {"id": -100, "type": "supergroup"}, "from": {"id": user_id}, "text": "/view"})

        view(2)
        self.assertEqual(game["ui"], "broadcast")
        view(1)
        self.assertEqual(game["ui"], "classic")
        view(1)
        self.assertEqual(game["ui"], "broadcast")

    def test_over_symbols_and_last_over_commentary_are_kept_for_the_next_screen(self):
        from src.broadcast import pretty_balls, short_name

        self.assertEqual(pretty_balls(["0", "1", "2", "4", "6", "W", "Wd"]), "⚪ ➊ ➋ 4️⃣ 6️⃣ 💀 🚨")
        self.assertEqual(short_name("Virat Kohli"), "V Kohli")
        self.assertEqual(short_name("Jake Fraser-McGurk", 20), "J Fraser-McGurk")
        game = self.broadcast_match()
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("four", 4)):
            for _ in range(6):
                self.callback("bat:aggressive", user_id=1)
                self.callback("bowl:variation", user_id=2)
        innings = game["innings"]
        self.assertEqual(innings["last_over_tokens"], ["4"] * 6)
        self.assertEqual(len(innings["over_commentary"]), 6)

    def test_bowling_types_change_the_real_outcome_weights(self):
        from src.game import bowling_type_modifiers, match_phase, partnership_bonus
        from src.teams import bowling_type

        self.assertEqual(
            [bowling_type(n) for n in ("Jasprit Bumrah", "Kuldeep Yadav", "Bhuvneshwar Kumar", "Hardik Pandya")],
            ["pace", "spin", "swing", "medium"],
        )
        spin_on_turner = bowling_type_modifiers("spin", "spin", "middle", "aggressive")
        pace_on_turner = bowling_type_modifiers("pace", "spin", "middle", "aggressive")
        self.assertGreater(spin_on_turner["wicket"], 1.2)
        self.assertGreater(spin_on_turner["wicket"], pace_on_turner["wicket"])
        swing_green = bowling_type_modifiers("swing", "green", "powerplay", "defensive")
        spin_green = bowling_type_modifiers("spin", "green", "powerplay", "defensive")
        self.assertGreater(swing_green["wicket"], spin_green["wicket"])
        medium_death = bowling_type_modifiers("medium", "balanced", "death", "gaps")
        self.assertGreater(medium_death["six"], bowling_type_modifiers("medium", "balanced", "middle", "gaps")["six"])
        self.assertGreater(
            bowling_type_modifiers("pace", "balanced", "middle", "rotate", partnership_runs=64)["four"],
            bowling_type_modifiers("pace", "balanced", "middle", "rotate", partnership_runs=0)["four"],
        )
        self.assertEqual(partnership_bonus(64), 0.03)
        self.assertEqual(partnership_bonus(500), 0.05)
        self.assertEqual([match_phase(b, 20) for b in (0, 35, 36, 84, 90, 119)],
                         ["powerplay", "powerplay", "middle", "middle", "death", "death"])
        self.assertEqual(match_phase(0, 50), "powerplay")
        self.assertEqual(match_phase(41 * 6 - 6, 50), "death")

    def test_match_modifiers_use_the_bowlers_type(self):
        game = self.broadcast_match()
        game["pitch"] = "spin"
        game["batting_style"] = "aggressive"
        innings = game["innings"]
        spinner = next(n for n in TEAMS_FOR_TEST_SPIN if True)
        pacer = "Jasprit Bumrah"
        with_spin = self.bot.match_modifiers(game, innings["batters"][0]["name"], spinner)
        with_pace = self.bot.match_modifiers(game, innings["batters"][0]["name"], pacer)
        self.assertNotEqual(with_spin["wicket"], with_pace["wicket"])

    def test_scorecard_theme_defaults_to_black_and_gold(self):
        from src import scorecard_png

        self.assertEqual(scorecard_png.apply_theme("black_gold"), "black_gold")
        self.assertEqual(scorecard_png.BG, (8, 8, 8))
        self.assertEqual(scorecard_png.apply_theme("nonsense"), "black_gold")
        self.assertEqual(scorecard_png.apply_theme("broadcast"), "broadcast")
        self.assertEqual(scorecard_png.BG, (6, 14, 40))
        scorecard_png.apply_theme("black_gold")

    def test_pasted_tokens_are_cleaned_and_bad_ones_are_explained(self):
        from src.bot import clean_token, main

        good = "123456789:AAH_example-token_value_1234567890"
        self.assertEqual(clean_token(f'  "{good}"\n'), good)
        self.assertEqual(clean_token("TELEGRAM_BOT_TOKEN=" + good), good)
        self.assertEqual(clean_token("bot" + good), good)
        self.assertEqual(clean_token(None), "")
        with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "not-a-token"}, clear=False):
            with patch("src.bot.load_dotenv"):
                with self.assertRaisesRegex(SystemExit, "does not look like"):
                    main()
        with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": good}, clear=False):
            with patch("src.bot.load_dotenv"), patch(
                "src.bot.TelegramBot.run", side_effect=RuntimeError("Telegram API getMe failed (HTTP 401): Unauthorized")
            ):
                with self.assertRaisesRegex(SystemExit, "rejected the bot token"):
                    main()


if __name__ == "__main__":
    unittest.main()
