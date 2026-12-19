import json
import random
import unittest
import tempfile
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from src.bot import TelegramBot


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

    def callback(self, data, user_id=1, first_name=None, chat_id=-100):
        self.bot.handle_callback(
            {
                "id": f"callback-{len(self.api_calls)}",
                "from": {"id": user_id, "first_name": first_name or f"Player {user_id}"},
                "data": data,
                "message": {
                    "message_id": 77,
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
        self.assertIn("Telegram group", self.api_calls[-1][1]["text"])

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

        game["chatty"] = True
        self.callback("overs:2", user_id=1, chat_id=chat_id)
        self.callback("pitch:green", user_id=1, chat_id=chat_id)
        self.assertEqual(game["stage"], "home_xi")
        for index in range(11):
            self.callback(f"xi:home:{index}", user_id=1, chat_id=chat_id)
        self.callback("xi-confirm:home", user_id=1, chat_id=chat_id)
        self.callback("start-match", user_id=1, chat_id=chat_id)
        self.assertEqual(game["phase"], "bat")

        self.callback("bat:aggressive", user_id=1, chat_id=chat_id)
        self.assertEqual(game["innings"]["match"]["balls"], 1)
        self.assertEqual(game["phase"], "bat")
        self.assertIn("Last ball:", self.api_calls[-1][1]["text"])
        self.assertIn("BALL-BY-BALL COMMENTARY", self.api_calls[-1][1]["text"])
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
        self.assertIn("Choose bowling style:", self.api_calls[-1][1]["text"])
        with patch("src.bot.simulate_ball", side_effect=reach_target):
            self.callback("bowl:variation", user_id=1, chat_id=chat_id)

        self.assertEqual(game["stage"], "complete")
        self.assertEqual(game["results"][1]["score"], 25)
        self.assertIn("🏆 <b>MATCH NET RUN RATE (NRR)</b>", self.api_calls[-1][1]["text"])

    def test_scorecard_shows_striker_and_bowler_rotation(self):
        self.create_ready_match()
        self.callback("bat:aggressive", user_id=1)
        self.assertIn("Strike:", self.api_calls[-1][1]["text"])
        self.assertIn("Current bowler:", self.api_calls[-1][1]["text"])
        self.assertIn("Next bowler:", self.api_calls[-1][1]["text"])

    def test_live_scorecard_shows_run_rates_batter_rates_and_bowler_figures(self):
        self.create_ready_match()

        text = self.api_calls[-1][1]["text"]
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

        self.callback("join", user_id=2)

        self.assertEqual(game["stage"], "join")
        self.assertIsNone(game["captains"]["away"])
        self.assertIn("out of date", self.api_calls[-1][1]["text"])

    def test_branding_labels_are_clear_for_international_and_ipl_modes(self):
        self.assertEqual(self.bot.league_name("international"), "International")
        self.assertEqual(self.bot.league_name("ipl"), "IPL Franchise")
        self.assertEqual(self.bot.mode_badge("international"), "🌍 International Cricket")
        self.assertEqual(self.bot.mode_badge("ipl"), "🏆 IPL Franchise")
        self.assertEqual(self.bot.league_name("bbl"), "Big Bash League")
        self.assertEqual(self.bot.mode_badge("bbl"), "🏏 Big Bash League")
        keyboard = str(self.bot.mode_keyboard())
        for callback in ("mode:international", "mode:ipl", "mode:bbl"):
            self.assertIn(callback, keyboard)
        self.assertIn("India", self.bot.team_badge("india"))

    def test_ping_members_and_refresh_commands_are_available(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/ping",
        })
        self.assertIn("Pong!", self.api_calls[-1][1]["text"])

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
        self.assertIn("Group members: 24", self.api_calls[-1][1]["text"])

        self.bot.create_lobby({"id": -101, "type": "supergroup"}, {"id": 1, "first_name": "Host"})
        self.bot.handle_message({
            "chat": {"id": -101, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/refresh",
        })
        self.assertIn("Another group member should join", self.api_calls[-1][1]["text"])

    def test_unknown_command_gets_helpful_response(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/newmatchplease",
        })
        self.assertIn("Unknown command", self.api_calls[-1][1]["text"])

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
        self.assertIn("Use /cancel", self.api_calls[-1][1]["text"])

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
        self.assertIn("Only the match host", self.api_calls[-1][1]["text"])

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
        self.assertIn("0/0 (0.0/2 overs)", self.api_calls[-1][1]["text"])
        self.callback("bat:aggressive", user_id=2)
        self.assertIn("Only the batting captain", self.api_calls[-1][1]["text"])

    def test_captains_play_delivery_and_scorecard_updates(self):
        self.create_ready_match()
        self.bot.sessions[-100]["chatty"] = True
        self.callback("bat:ultra", user_id=1)

        def fake_delivery(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] += 4
            return {"outcome": "four", "runs": 4, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=fake_delivery):
            self.callback("bowl:knuckle", user_id=2)

        game = self.bot.sessions[-100]
        self.assertEqual(game["phase"], "bat")
        self.assertIn("Score: 4/0 (0.1/2 overs)", self.api_calls[-1][1]["text"])
        self.assertIn("Run rate (RR/CRR): 24.00 runs/over", self.api_calls[-1][1]["text"])
        self.assertIn("Batting SR: 400.00", self.api_calls[-1][1]["text"])
        self.assertIn("FOUR!", self.api_calls[-1][1]["text"])
        self.assertIn("BALL-BY-BALL COMMENTARY", self.api_calls[-1][1]["text"])
        self.assertIn("finds the boundary", self.api_calls[-1][1]["text"])
        self.assertIn("R(B)", self.api_calls[-1][1]["text"])

    def test_wicket_is_counted_once_in_scorecard(self):
        self.create_ready_match()
        self.callback("bat:aggressive", user_id=1)

        def fake_wicket(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["wickets"] += 1
            return {"outcome": "wicket", "runs": 0, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=fake_wicket):
            self.callback("bowl:variation", user_id=2)
        self.assertIn("Score: 0/1 (0.1/2 overs)", self.api_calls[-1][1]["text"])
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
        self.assertIn("Required RR (RRR): 12.50", self.api_calls[-1][1]["text"])
        self.callback("bat:aggressive", user_id=2)

        def reach_target(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            match["score"] = 25
            return {"outcome": "one", "runs": 1, "over": "0.1"}

        with patch("src.bot.simulate_ball", side_effect=reach_target):
            self.callback("bowl:aggressive", user_id=1)
        self.assertEqual(game["stage"], "complete")
        self.assertIn("Australia win by 10 wickets!", self.api_calls[-1][1]["text"])
        text = self.api_calls[-1][1]["text"]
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
        text = self.api_calls[-1][1]["text"]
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
        self.assertIn("chose to", self.api_calls[-1][1]["text"])
        self.assertIn("will bowl first", self.api_calls[-1][1]["text"])

    def test_toss_winner_chooses_bat_or_bowl_when_away_captain_wins(self):
        self.open_group_toss()
        with patch("src.bot.random.choice", return_value="tails"):
            self.callback("toss-call:heads", user_id=1)
        game = self.bot.sessions[-100]
        self.assertEqual(game["toss"]["winner"], "away")
        self.assertIn("Away captain", self.api_calls[-1][1]["text"])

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
        self.assertIn("Only the host", self.api_calls[-1][1]["text"])

    def test_toss_command_redraws_toss_and_explains_when_no_match(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/toss",
        })
        self.assertIn("No toss yet", self.api_calls[-1][1]["text"])

        self.open_group_toss()
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/toss",
        })
        self.assertEqual(self.api_calls[-1][0], "editMessageText")
        self.assertIn("TOSS TIME", self.api_calls[-1][1]["text"])

        with patch("src.bot.random.choice", return_value="heads"):
            self.callback("toss-call:heads", user_id=1)
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"},
            "from": {"id": 1},
            "text": "/toss",
        })
        self.assertIn("won the toss", self.api_calls[-1][1]["text"])

    def test_toss_screens_escape_captain_names(self):
        self.bot.create_lobby(
            {"id": -100, "type": "supergroup"},
            {"id": 1, "first_name": "<Home & Co>"},
        )
        self.callback("join", user_id=2, first_name="Away")
        self.assertIn("&lt;Home &amp; Co&gt;", self.api_calls[-1][1]["text"])

    def test_vs_bot_toss_always_lets_the_winner_decide(self):
        self.bot.handle_message({
            "chat": {"id": 12, "type": "private"},
            "from": {"id": 1, "first_name": "Solo player"},
            "text": "/vsbot",
        })
        with patch("src.bot.random.choice", return_value="heads"):
            self.callback("toss-call:heads", user_id=1, chat_id=12)
        self.assertEqual(self.bot.sessions[12]["stage"], "toss_decision")
        self.assertIn("Solo player", self.api_calls[-1][1]["text"])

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
        self.assertIn("Cricket AI", self.api_calls[-1][1]["text"])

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
        self.assertIn("older", self.api_calls[-1][1]["text"])  # replay of an outdated backup is refused

    def test_store_is_private_chat_only(self):
        self.bot.handle_message({
            "chat": {"id": -100, "type": "supergroup"}, "from": {"id": 5}, "text": "/store",
        })
        self.assertIn("private chat", self.api_calls[-1][1]["text"])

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
        self.bot.sessions[-100]["chatty"] = True

        def fake_dot(match, batting_style, bowling_style, pitch_modifiers):
            match["balls"] += 1
            return {"outcome": "dot", "runs": 0, "over": f"{(match['balls'] - 1) // 6}.{(match['balls'] - 1) % 6 + 1}"}

        with patch("src.bot.simulate_ball", side_effect=fake_dot):
            for _ in range(6):
                self.callback("bat:defensive", user_id=1)
                self.callback("bowl:defensive", user_id=2)
        text = self.api_calls[-1][1]["text"]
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
        self.assertIn("Over by over", self.api_calls[-1][1]["text"])

    def test_over_by_over_plays_a_whole_over_with_ball_by_ball_commentary(self):
        self.create_ready_match_stage_only()
        self.callback("start-match-over", user_id=1)
        game = self.bot.sessions[-100]
        game["chatty"] = True
        self.assertEqual(game["sim_mode"], "over")
        self.assertIn("applies to the whole over", self.api_calls[-1][1]["text"])

        self.callback("bat:aggressive", user_id=1)
        self.assertEqual(game["innings"]["match"]["balls"], 0)
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("four", 4)):
            self.callback("bowl:variation", user_id=2)

        innings = game["innings"]
        text = self.api_calls[-1][1]["text"]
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
        self.assertIn("6 wkts", self.api_calls[-1][1]["text"])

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
        self.assertIn("win by 10 wickets", self.api_calls[-1][1]["text"])

    def test_host_can_switch_between_ball_and_over_mode_mid_match(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        self.assertEqual(game["sim_mode"], "ball")
        self.assertIn("sim-mode:over", str(self.api_calls[-1][1]["reply_markup"]))

        self.callback("sim-mode:over", user_id=2)
        self.assertEqual(game["sim_mode"], "ball")
        self.assertIn("Only the host", self.api_calls[-1][1]["text"])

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
        self.assertIn("OVER 1 SUMMARY", self.api_calls[-1][1]["text"])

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
            self.assertLess(len(self.api_calls[-1][1]["text"]), 4096)
        self.assertEqual(game["innings"]["match"]["balls"], 114)


    # ------------------------------------------------------------------
    # 2027 update: BBL, 50 overs, quiet mode, per-over repost, premium emoji, /daily
    # ------------------------------------------------------------------
    def command(self, text, user_id=1, chat_id=-100, chat_type="supergroup", **extra):
        self.bot.handle_message({
            "chat": {"id": chat_id, "type": chat_type},
            "from": {"id": user_id, "first_name": f"Player {user_id}"},
            "text": text,
            **extra,
        })

    def test_playbbl_starts_a_bbl_lobby_and_only_bbl_teams_are_offered(self):
        self.command("/playbbl")
        game = self.bot.sessions[-100]
        self.assertEqual(game["league"], "bbl")
        self.callback("join", user_id=2)
        self.callback("toss-call:heads", user_id=1)
        winner = game["toss"]["winner"]
        self.callback("toss-choice:bat", user_id=game["captains"][winner])
        self.assertEqual(game["stage"], "home_team")
        buttons = [
            button["callback_data"]
            for row in self.api_calls[-1][1]["reply_markup"]["inline_keyboard"]
            for button in row
            if button["callback_data"].startswith("team:")
        ]
        self.assertEqual(len(buttons), 8)
        self.assertIn("team:home:perth_scorchers", buttons)
        self.assertNotIn("team:home:india", buttons)

    def test_vsbotbbl_picks_a_bbl_opponent(self):
        self.command("/vsbotbbl", chat_id=5, chat_type="private")
        game = self.bot.sessions[5]
        self.assertEqual(game["league"], "bbl")
        self.callback("toss-call:heads", user_id=1, chat_id=5)
        if game["stage"] == "toss_decision":
            self.callback("toss-choice:bat", user_id=1, chat_id=5)
        self.callback("team:home:sydney_sixers", user_id=1, chat_id=5)
        self.assertEqual(game["teams"]["home"], "sydney_sixers")
        away = game["teams"]["away"]
        self.assertNotEqual(away, "sydney_sixers")
        from src.teams import TEAMS
        self.assertEqual(TEAMS[away]["league"], "bbl")

    def test_fifty_over_match_can_be_chosen(self):
        self.start_group_match_at_home_team()
        self.callback("team:home:india", user_id=1)
        self.callback("team:away:australia", user_id=2)
        self.assertIn("overs:50", str(self.api_calls[-1][1]["reply_markup"]))
        self.callback("overs:50", user_id=1)
        game = self.bot.sessions[-100]
        self.assertEqual(game["overs_limit"], 50)
        self.assertEqual(game["stage"], "pitch")
        self.callback("overs:51", user_id=1)  # invalid, ignored
        self.assertEqual(game["overs_limit"], 50)

    def test_scorecard_hides_commentary_by_default_and_chatty_toggles_it(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        self.callback("bat:aggressive", user_id=1)
        self.callback("bowl:variation", user_id=2)
        text = self.api_calls[-1][1]["text"]
        self.assertNotIn("COMMENTARY", text)
        self.assertNotIn("SLEDGING", text)
        self.assertIn("Last ball:", text)

        self.command("/chatty", user_id=2)  # not the host
        self.assertFalse(game["chatty"])
        self.command("/chatty", user_id=1)
        self.assertTrue(game["chatty"])
        self.assertIn("BALL-BY-BALL COMMENTARY", self.api_calls[-1][1]["text"])

    def test_celebration_messages_only_in_chatty_mode(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        before = len(self.api_calls)
        self.bot.send_celebrations(game, ["🔥 FIFTY"])
        self.assertEqual(len(self.api_calls), before)
        game["chatty"] = True
        self.bot.send_celebrations(game, ["🔥 FIFTY"])
        self.assertEqual(self.api_calls[-1][0], "sendMessage")

    def test_a_fresh_scorecard_is_posted_each_over_and_the_old_one_deleted(self):
        self.create_ready_match()
        game = self.bot.sessions[-100]
        next_id = iter(range(500, 600))

        def numbered_api(method, parameters=None):
            self.api_calls.append((method, parameters))
            if method == "sendMessage":
                return {"message_id": next(next_id)}
            return True

        self.bot.api = numbered_api
        game["message_id"] = 77
        with patch("src.bot.simulate_ball", side_effect=self.fake_ball_factory("dot", 0)):
            for _ in range(5):
                self.callback("bat:defensive", user_id=1)
                self.callback("bowl:defensive", user_id=2)
            methods = [call[0] for call in self.api_calls]
            self.assertNotIn("deleteMessage", methods)  # mid-over: just edits
            self.assertEqual(game["message_id"], 77)
            self.api_calls.clear()
            self.callback("bat:defensive", user_id=1)
            self.callback("bowl:defensive", user_id=2)  # sixth ball finishes the over

        self.assertEqual(game["message_id"], 500)
        sends = [call for call in self.api_calls if call[0] == "sendMessage"]
        self.assertTrue(any("Score: 0/0 (1.0/2 overs)" in call[1]["text"] for call in sends))
        self.assertIn(("deleteMessage", {"chat_id": -100, "message_id": 77}), self.api_calls)

    def test_premium_emoji_wrapper_retries_with_plain_emoji_when_telegram_rejects_them(self):
        bot = TelegramBot("test-token", database_path=":memory:")
        bot.premium.update({"🏏": "5368324170671202286"})
        calls = []

        def fake_raw(method, parameters=None):
            calls.append(parameters)
            if "tg-emoji" in parameters["text"]:
                raise RuntimeError("Telegram API sendMessage failed (HTTP 400): Bad Request: invalid custom emoji")
            return {"message_id": 1}

        with patch.object(bot, "_api_raw", side_effect=fake_raw):
            result = bot.api("sendMessage", {"chat_id": 1, "text": "🏏 hello", "parse_mode": "HTML"})
        self.assertEqual(result, {"message_id": 1})
        self.assertIn("tg-emoji", calls[0]["text"])
        self.assertEqual(calls[1]["text"], "🏏 hello")
        self.assertEqual(bot.premium.failures, 1)

    def test_premium_command_learns_custom_emoji_for_the_admin_only(self):
        self.bot.admin_ids = {9}
        entity = {"type": "custom_emoji", "offset": 15, "length": 2, "custom_emoji_id": "5111111111111111111"}
        text = "/premium learn 🏏"
        self.assertEqual(len("/premium learn "), 15)
        self.command(text, user_id=3, chat_id=3, chat_type="private", entities=[entity])
        self.assertFalse(self.bot.premium.map)
        self.command(text, user_id=9, chat_id=9, chat_type="private", entities=[entity])
        self.assertEqual(self.bot.premium.map, {"🏏": "5111111111111111111"})
        row = self.bot.database.execute("SELECT value FROM settings WHERE key = 'premium_emoji'").fetchone()
        self.assertIn("5111111111111111111", row[0])

    def test_daily_command_gives_coins_once_per_day(self):
        self.command("/daily", user_id=4, chat_id=4, chat_type="private")
        self.assertIn("Daily reward claimed", self.api_calls[-1][1]["text"])
        coins = self.bot.accounts.get(4)["coins"]
        self.command("/daily", user_id=4, chat_id=4, chat_type="private")
        self.assertIn("not ready yet", self.api_calls[-1][1]["text"])
        self.assertEqual(self.bot.accounts.get(4)["coins"], coins)


if __name__ == "__main__":
    unittest.main()
