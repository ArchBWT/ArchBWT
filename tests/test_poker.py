"""Comprehensive unit tests for the GitHub Profile Poker engine and renderers."""

from __future__ import annotations

import random
import unittest
import xml.etree.ElementTree as ET

from poker.crypto import decrypt_json, encrypt_json, make_fair_commit
from poker.engine import (
    BIG_BLIND,
    SMALL_BLIND,
    STARTING_STACK,
    apply_issue_command,
    get_valid_actions,
    new_match,
)
from poker.evaluator import describe_preflop, estimate_equity, evaluate_best, evaluate_five
from poker.render_readme import render_readme
from poker.render_svg import render_table_svg

TEST_SECRET = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"


class TestCrypto(unittest.TestCase):
    def test_encrypt_decrypt_roundtrip(self) -> None:
        payload = {"dealer_cards": ["As", "Kd"], "deck": ["2c", "7h"], "salt": "abc123"}
        token = encrypt_json(payload, TEST_SECRET)
        self.assertNotIn("As", token)
        self.assertEqual(decrypt_json(token, TEST_SECRET), payload)

    def test_wrong_secret_and_tampering_rejected(self) -> None:
        token = encrypt_json({"dealer_cards": ["Ah", "Ad"]}, TEST_SECRET)
        with self.assertRaises(ValueError):
            decrypt_json(token, "wrong-secret")

        tampered = token[:-4] + ("AAAA" if token[-4:] != "AAAA" else "BBBB")
        with self.assertRaises(ValueError):
            decrypt_json(tampered, TEST_SECRET)

    def test_make_fair_commit(self) -> None:
        c1 = make_fair_commit(["As", "Ks"], "salt1")
        c2 = make_fair_commit(["As", "Ks"], "salt2")
        self.assertEqual(len(c1), 64)
        self.assertNotEqual(c1, c2)


class TestEvaluator(unittest.TestCase):
    def test_all_hand_categories_ordered(self) -> None:
        hands = [
            (["2c", "5d", "7h", "9s", "Kd"], 0, "Старшая карта (Король)"),
            (["As", "Ac", "7h", "9s", "2d"], 1, "Пара тузов"),
            (["As", "Ac", "Th", "Ts", "2d"], 2, "Две пары (тузов и десяток)"),
            (["Jh", "Js", "Jd", "4c", "9s"], 3, "Тройка вальтов"),
            (["Ah", "2c", "3d", "4s", "5h"], 4, "Стрит (до 5)"),
            (["8h", "9h", "Th", "Jh", "Qc"], 4, "Стрит (до Дамы)"),
            (["2s", "5s", "9s", "Js", "As"], 5, "Флеш (старшая — Туз)"),
            (["Kh", "Kd", "Ks", "Tc", "Th"], 6, "Фулл-хаус (королей и десяток)"),
            (["Ac", "Ad", "Ah", "As", "7c"], 7, "Каре из тузов"),
            (["5d", "6d", "7d", "8d", "9d"], 8, "Стрит-флеш (до 9)"),
            (["Ts", "Js", "Qs", "Ks", "As"], 8, "Роял-флеш"),
        ]
        scores = []
        for cards, expected_cat, expected_name in hands:
            score, _, name = evaluate_best(cards)
            self.assertEqual(score[0], expected_cat)
            self.assertEqual(name, expected_name)
            scores.append(score)
        for i in range(len(scores) - 1):
            self.assertLess(scores[i], scores[i + 1])

    def test_seven_card_best_five_and_kicker(self) -> None:
        s1, _, _ = evaluate_best(["As", "Kd", "Ah", "7c", "2s", "9d", "3h"])
        s2, _, _ = evaluate_best(["As", "Qd", "Ah", "7c", "2s", "9d", "3h"])
        self.assertGreater(s1, s2)
        self.assertEqual(evaluate_five(["Ah", "Ad", "Ks", "Kc", "2d"])[0], 2)

    def test_preflop_and_equity(self) -> None:
        self.assertEqual(describe_preflop(["As", "Ad"]), "Карманная пара тузов")
        self.assertEqual(describe_preflop(["As", "Ks"]), "Туз–Король одномастные")
        eq_aces = estimate_equity(["As", "Ah"], [], iterations=120, rng=random.Random(42))
        self.assertGreater(eq_aces, 0.70)


class TestEngine(unittest.TestCase):
    def test_initial_blinds_and_stale_rejection(self) -> None:
        state, history = new_match(TEST_SECRET, rng=random.Random(1))
        self.assertEqual(state["hand_id"], 1)
        self.assertEqual(state["button"], "player")
        self.assertEqual(state["player_stack"], STARTING_STACK - SMALL_BLIND)
        self.assertEqual(state["bot_stack"], STARTING_STACK - BIG_BLIND)
        self.assertEqual(state["pot"], SMALL_BLIND + BIG_BLIND)

        # Invalid/stale command should not mutate state
        _, _, changed, _, reason = apply_issue_command(
            state, history, TEST_SECRET, "poker:h1:t99:call", "alice", 10, rng=random.Random(1)
        )
        self.assertFalse(changed)
        self.assertEqual(reason, "not_planned")

        _, _, changed2, _, reason2 = apply_issue_command(
            state, history, TEST_SECRET, "unknown-title", "alice", 11, rng=random.Random(1)
        )
        self.assertFalse(changed2)
        self.assertEqual(reason2, "not_planned")

    def test_full_hand_to_showdown_and_provably_fair(self) -> None:
        state, history = new_match(TEST_SECRET, rng=random.Random(7))
        # Drive hand via legal first-available non-fold actions until hand_over/match_over
        steps = 0
        while state["status"] == "playing" and steps < 30:
            actions = get_valid_actions(state)
            # Pick call or check if available, else allin
            pick = next(
                (a for a in actions if a["id"] in ("call", "check")),
                actions[0],
            )
            state, history, changed, _, reason = apply_issue_command(
                state,
                history,
                TEST_SECRET,
                pick["issue_title"],
                "tester",
                100 + steps,
                rng=random.Random(7 + steps),
            )
            self.assertTrue(changed)
            self.assertEqual(reason, "completed")
            steps += 1

        self.assertIn(state["status"], ("hand_over", "match_over"))
        self.assertEqual(state["player_stack"] + state["bot_stack"], STARTING_STACK * 2)
        if state["dealer_cards_revealed"] is not None:
            self.assertEqual(
                make_fair_commit(state["dealer_cards_revealed"], state["fair_salt_revealed"]),
                state["fair_commit"],
            )

        # Deal Hand #2 (bot becomes button and acts first pre-flop)
        if state["status"] == "hand_over":
            next_act = get_valid_actions(state)[0]
            state, history, changed, _, _ = apply_issue_command(
                state, history, TEST_SECRET, next_act["issue_title"], "tester", 200, rng=random.Random(99)
            )
            self.assertTrue(changed)
            self.assertEqual(state["hand_id"], 2)
            self.assertEqual(state["button"], "bot")

    def test_fold_and_allin_uncalled_refund_and_new_match(self) -> None:
        state, history = new_match(TEST_SECRET, rng=random.Random(3))
        state, history, changed, _, _ = apply_issue_command(
            state, history, TEST_SECRET, "poker:h1:t0:fold", "bob", 5, rng=random.Random(3)
        )
        self.assertTrue(changed)
        self.assertEqual(state["status"], "hand_over")
        self.assertEqual(state["player_stack"], STARTING_STACK - SMALL_BLIND)
        self.assertEqual(state["bot_stack"], STARTING_STACK + SMALL_BLIND)
        self.assertIsNone(state["dealer_cards_revealed"])

        # Force asymmetric stacks to test uncalled bet refund + match_over + new match
        state["player_stack"] = 200
        state["bot_stack"] = 1800
        next_act = get_valid_actions(state)[0]
        state, history, _, _, _ = apply_issue_command(
            state, history, TEST_SECRET, next_act["issue_title"], "bob", 6, rng=random.Random(12)
        )
        if state["status"] == "playing":
            allin_act = next((a for a in get_valid_actions(state) if a["id"] == "allin"), None)
            if allin_act:
                state, history, _, _, _ = apply_issue_command(
                    state, history, TEST_SECRET, allin_act["issue_title"], "bob", 7, rng=random.Random(12)
                )
        self.assertEqual(state["player_stack"] + state["bot_stack"], STARTING_STACK * 2)

        # Simulate match_over reset
        state["status"] = "match_over"
        state["player_stack"] = 0
        state["bot_stack"] = STARTING_STACK * 2
        new_act = get_valid_actions(state)
        self.assertEqual(new_act[0]["issue_title"], f"poker:m{state['match_id']}:new")
        state, history, changed, _, _ = apply_issue_command(
            state, history, TEST_SECRET, new_act[0]["issue_title"], "alice", 8, rng=random.Random(4)
        )
        self.assertTrue(changed)
        self.assertEqual(state["match_id"], 2)
        self.assertEqual(state["hand_id"], 1)
        self.assertEqual(state["player_stack"] + state["bot_stack"] + state["pot"], STARTING_STACK * 2)


class TestRenderers(unittest.TestCase):
    def test_svg_and_readme_render_validly(self) -> None:
        state, history = new_match(TEST_SECRET, rng=random.Random(5))
        svg = render_table_svg(state)
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("ПОКЕРНЫЙ СТОЛ В КОРПЕ TALARC", svg)

        readme = render_readme(state, history, "ArchBWT", "ArchBWT")
        self.assertIn("Покерный стол в корпе TalArc", readme)
        self.assertIn("games/table.0.svg", readme)
        self.assertIn("issues/new?title=poker%3Ah1%3At0%3A", readme)
        self.assertIn(state["fair_commit"], readme)

        # Also check showdown SVG rendering
        state, history, _, _, _ = apply_issue_command(
            state, history, TEST_SECRET, "poker:h1:t0:allin", "charlie", 9, rng=random.Random(5)
        )
        svg_after = render_table_svg(state)
        ET.fromstring(svg_after)
        readme_after = render_readme(state, history, "ArchBWT", "ArchBWT")
        self.assertIn(f"games/table.{state['move_seq']}.svg", readme_after)
        self.assertIn("charlie", readme_after)


if __name__ == "__main__":
    unittest.main()
