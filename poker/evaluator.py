"""Exact 5-to-7 card Texas Hold'em hand evaluator and Monte Carlo equity estimator."""

from __future__ import annotations

import itertools
import random
from collections import Counter

RANKS = "23456789TJQKA"
SUITS = "shdc"
ALL_CARDS = [r + s for r in RANKS for s in SUITS]
RANK_VALUE = {r: idx + 2 for idx, r in enumerate(RANKS)}

RANK_SINGULAR = {
    2: "2",
    3: "3",
    4: "4",
    5: "5",
    6: "6",
    7: "7",
    8: "8",
    9: "9",
    10: "Ten",
    11: "Jack",
    12: "Queen",
    13: "King",
    14: "Ace",
}

RANK_PLURAL = {
    2: "Twos",
    3: "Threes",
    4: "Fours",
    5: "Fives",
    6: "Sixes",
    7: "Sevens",
    8: "Eights",
    9: "Nines",
    10: "Tens",
    11: "Jacks",
    12: "Queens",
    13: "Kings",
    14: "Aces",
}


def _straight_high(unique_ranks_desc: list[int]) -> int | None:
    if len(unique_ranks_desc) != 5:
        return None
    if unique_ranks_desc[0] - unique_ranks_desc[4] == 4:
        return unique_ranks_desc[0]
    if unique_ranks_desc == [14, 5, 4, 3, 2]:
        return 5
    return None


def evaluate_five(cards: list[str]) -> tuple[int, tuple[int, ...]]:
    """Evaluate exactly 5 cards into a comparable (category, tiebreakers) tuple."""
    if len(cards) != 5:
        raise ValueError(f"Expected 5 cards, got {len(cards)}")

    ranks = sorted((RANK_VALUE[c[0]] for c in cards), reverse=True)
    suits = [c[1] for c in cards]
    is_flush = len(set(suits)) == 1

    counts = Counter(ranks)
    # Sort groups by frequency desc, then rank desc
    groups = sorted(counts.items(), key=lambda item: (item[1], item[0]), reverse=True)
    freq_pattern = tuple(freq for _, freq in groups)
    ordered_ranks = tuple(rank for rank, _ in groups)

    unique_desc = sorted(counts.keys(), reverse=True)
    straight_top = _straight_high(unique_desc)

    if is_flush and straight_top is not None:
        return (8, (straight_top,))
    if freq_pattern == (4, 1):
        return (7, ordered_ranks)
    if freq_pattern == (3, 2):
        return (6, ordered_ranks)
    if is_flush:
        return (5, tuple(ranks))
    if straight_top is not None:
        return (4, (straight_top,))
    if freq_pattern == (3, 1, 1):
        return (3, ordered_ranks)
    if freq_pattern == (2, 2, 1):
        return (2, ordered_ranks)
    if freq_pattern == (2, 1, 1, 1):
        return (1, ordered_ranks)
    return (0, tuple(ranks))


def describe_hand(score: tuple[int, tuple[int, ...]]) -> str:
    """Return human-readable hand name from an evaluate_five score tuple."""
    cat, tie = score
    if cat == 8:
        if tie[0] == 14:
            return "Royal Flush"
        return f"Straight Flush ({RANK_SINGULAR[tie[0]]}-high)"
    if cat == 7:
        return f"Four of a Kind ({RANK_PLURAL[tie[0]]})"
    if cat == 6:
        return f"Full House ({RANK_PLURAL[tie[0]]} full of {RANK_PLURAL[tie[1]]})"
    if cat == 5:
        return f"Flush ({RANK_SINGULAR[tie[0]]}-high)"
    if cat == 4:
        return f"Straight ({RANK_SINGULAR[tie[0]]}-high)"
    if cat == 3:
        return f"Three of a Kind ({RANK_PLURAL[tie[0]]})"
    if cat == 2:
        return f"Two Pair ({RANK_PLURAL[tie[0]]} & {RANK_PLURAL[tie[1]]})"
    if cat == 1:
        return f"Pair of {RANK_PLURAL[tie[0]]}"
    return f"High Card ({RANK_SINGULAR[tie[0]]})"


def evaluate_best(cards: list[str]) -> tuple[tuple[int, tuple[int, ...]], list[str], str]:
    """Return (best_score, best_5_cards, hand_name) across 5..7 cards."""
    if not (5 <= len(cards) <= 7):
        raise ValueError(f"Expected 5..7 cards, got {len(cards)}")

    best_score: tuple[int, tuple[int, ...]] | None = None
    best_combo: list[str] = []
    for combo in itertools.combinations(cards, 5):
        combo_list = list(combo)
        score = evaluate_five(combo_list)
        if best_score is None or score > best_score:
            best_score = score
            best_combo = combo_list

    assert best_score is not None
    return best_score, best_combo, describe_hand(best_score)


def describe_preflop(hole: list[str]) -> str:
    """Return short pre-flop label for 2 hole cards."""
    if len(hole) != 2:
        return ""
    r1, r2 = sorted((RANK_VALUE[hole[0][0]], RANK_VALUE[hole[1][0]]), reverse=True)
    suited = hole[0][1] == hole[1][1]
    if r1 == r2:
        return f"Pocket {RANK_PLURAL[r1]}"
    suffix = "Suited" if suited else "Offsuit"
    return f"{RANK_SINGULAR[r1]}-{RANK_SINGULAR[r2]} {suffix}"


def estimate_equity(
    hole: list[str],
    board: list[str],
    iterations: int = 220,
    rng: random.Random | None = None,
) -> float:
    """Monte Carlo equity estimate vs a random opponent holding."""
    generator = rng or random.Random()
    used = set(hole) | set(board)
    deck = [c for c in ALL_CARDS if c not in used]
    need_board = 5 - len(board)
    sample_count = 2 + need_board

    wins = 0.0
    for _ in range(iterations):
        drawn = generator.sample(deck, sample_count)
        opp_hole = drawn[:2]
        full_board = board + drawn[2:]
        my_score, _, _ = evaluate_best(hole + full_board)
        opp_score, _, _ = evaluate_best(opp_hole + full_board)
        if my_score > opp_score:
            wins += 1.0
        elif my_score == opp_score:
            wins += 0.5
    return wins / iterations
