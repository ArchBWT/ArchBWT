"""Heads-Up No-Limit Texas Hold'em state machine and Dealer Bot AI."""

from __future__ import annotations

import datetime as dt
import random
import re
import secrets
from typing import Any

from poker.crypto import decrypt_json, encrypt_json, make_fair_commit
from poker.evaluator import ALL_CARDS, estimate_equity, evaluate_best

STARTING_STACK = 1000
SMALL_BLIND = 10
BIG_BLIND = 20

ISSUE_COMMAND_RE = re.compile(r"^poker:h(\d+):t(\d+):([a-z0-9]+)$")
NEW_MATCH_RE = re.compile(r"^poker:m(\d+):new$")


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _round_10(value: float) -> int:
    return max(BIG_BLIND, int(round(value / 10.0)) * 10)


def _empty_history() -> dict[str, Any]:
    return {
        "recent_hands": [],
        "matches": [],
        "leaderboard": {},
    }


def _ensure_player_stats(history: dict[str, Any], author: str) -> dict[str, int]:
    lb = history.setdefault("leaderboard", {})
    if author not in lb:
        lb[author] = {"moves": 0, "hands_won": 0, "chips_won": 0}
    return lb[author]


def _append_log(
    state: dict[str, Any],
    actor: str,
    actor_type: str,
    text: str,
    issue_number: int | None = None,
) -> None:
    state["hand_log"].append(
        {
            "time": _now_iso(),
            "actor": actor,
            "actor_type": actor_type,
            "street": state["street"],
            "text": text,
            "issue_number": issue_number,
        }
    )


def new_match(
    secret: str,
    history: dict[str, Any] | None = None,
    match_id: int = 1,
    move_seq: int = 0,
    rng: random.Random | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Initialize a fresh match (1000 vs 1000) and deal Hand #1."""
    if history is None:
        history = _empty_history()
    state: dict[str, Any] = {
        "match_id": match_id,
        "hand_id": 0,
        "turn_id": 0,
        "move_seq": move_seq,
        "status": "hand_over",
        "street": "preflop",
        "button": "bot",  # Flips to "player" on Hand #1
        "player_stack": STARTING_STACK,
        "bot_stack": STARTING_STACK,
        "pot": 0,
        "player_bet": 0,
        "bot_bet": 0,
        "street_raises": 0,
        "min_raise": BIG_BLIND,
        "bb_option_pending": False,
        "street_first_checked": False,
        "player_cards": [],
        "board": [],
        "dealer_cards_revealed": None,
        "fair_commit": "",
        "fair_salt_revealed": None,
        "secret_blob": "",
        "last_result": None,
        "last_bot_action": "",
        "hand_log": [],
    }
    state = deal_next_hand(state, secret, history=history, rng=rng)
    return state, history


def _post_blind(state: dict[str, Any], who: str, amount: int) -> int:
    stack_key = "player_stack" if who == "player" else "bot_stack"
    bet_key = "player_bet" if who == "player" else "bot_bet"
    paid = min(amount, state[stack_key])
    state[stack_key] -= paid
    state[bet_key] += paid
    state["pot"] += paid
    return paid


def deal_next_hand(
    state: dict[str, Any],
    secret: str,
    history: dict[str, Any] | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Deal the next hand in the current match, flipping the button and posting blinds."""
    sys_rng = rng or secrets.SystemRandom()
    deck = list(ALL_CARDS)
    sys_rng.shuffle(deck)

    player_cards = deck[0:2]
    dealer_cards = deck[2:4]
    remaining_deck = deck[4:]
    salt = secrets.token_hex(16)

    next_button = "bot" if state["button"] == "player" else "player"
    state["hand_id"] += 1
    state["turn_id"] = 0
    state["status"] = "playing"
    state["street"] = "preflop"
    state["button"] = next_button
    state["pot"] = 0
    state["player_bet"] = 0
    state["bot_bet"] = 0
    state["street_raises"] = 0
    state["min_raise"] = BIG_BLIND
    state["bb_option_pending"] = True
    state["street_first_checked"] = False
    state["player_cards"] = player_cards
    state["board"] = []
    state["dealer_cards_revealed"] = None
    state["fair_commit"] = make_fair_commit(dealer_cards, salt)
    state["fair_salt_revealed"] = None
    state["secret_blob"] = encrypt_json(
        {"dealer_cards": dealer_cards, "deck": remaining_deck, "salt": salt},
        secret,
    )
    state["last_result"] = None
    state["last_bot_action"] = ""
    state["hand_log"] = []

    if next_button == "player":
        sb_paid = _post_blind(state, "player", SMALL_BLIND)
        bb_paid = _post_blind(state, "bot", BIG_BLIND)
        _append_log(
            state,
            "Раздача",
            "system",
            f"Раздача #{state['hand_id']}. Гости корпы ставят SB {sb_paid}, Крупье TalArc ставит BB {bb_paid}.",
        )
    else:
        sb_paid = _post_blind(state, "bot", SMALL_BLIND)
        bb_paid = _post_blind(state, "player", BIG_BLIND)
        _append_log(
            state,
            "Раздача",
            "system",
            f"Раздача #{state['hand_id']}. Крупье TalArc ставит SB {sb_paid}, Гости корпы ставят BB {bb_paid}.",
        )

    if _is_allin_locked(state):
        _refund_uncalled_bet(state)
        _runout_to_showdown(state, secret, history=history, author=None, issue_number=None)
        return state

    if state["button"] == "bot":
        _bot_turn(state, history, secret, author=None, issue_number=None, rng=rng)

    return state


def _is_allin_locked(state: dict[str, Any]) -> bool:
    if state["player_stack"] > 0 and state["bot_stack"] > 0:
        return False
    if state["player_stack"] == 0 and state["bot_bet"] >= state["player_bet"]:
        return True
    if state["bot_stack"] == 0 and state["player_bet"] >= state["bot_bet"]:
        return True
    return False


def _refund_uncalled_bet(state: dict[str, Any]) -> None:
    if state["player_bet"] > state["bot_bet"] and state["bot_stack"] == 0:
        excess = state["player_bet"] - state["bot_bet"]
        state["player_bet"] -= excess
        state["player_stack"] += excess
        state["pot"] -= excess
    elif state["bot_bet"] > state["player_bet"] and state["player_stack"] == 0:
        excess = state["bot_bet"] - state["player_bet"]
        state["bot_bet"] -= excess
        state["bot_stack"] += excess
        state["pot"] -= excess


def _draw_community_cards(state: dict[str, Any], secret: str, count: int) -> None:
    payload = decrypt_json(state["secret_blob"], secret)
    deck = payload["deck"]
    drawn = deck[:count]
    payload["deck"] = deck[count:]
    state["board"].extend(drawn)
    state["secret_blob"] = encrypt_json(payload, secret)


def _finish_hand(
    state: dict[str, Any],
    history: dict[str, Any] | None,
    winner: str,
    reason: str,
    author: str | None,
    issue_number: int | None,
    player_hand_name: str | None = None,
    bot_hand_name: str | None = None,
    dealer_cards: list[str] | None = None,
    salt: str | None = None,
) -> None:
    pot = state["pot"]
    if winner == "player":
        state["player_stack"] += pot
    elif winner == "bot":
        state["bot_stack"] += pot
    else:
        half = pot // 2
        rem = pot - half * 2
        if state["button"] == "player":
            state["bot_stack"] += half + rem
            state["player_stack"] += half
        else:
            state["player_stack"] += half + rem
            state["bot_stack"] += half

    state["last_result"] = {
        "winner": winner,
        "amount": pot,
        "reason": reason,
        "player_hand_name": player_hand_name,
        "bot_hand_name": bot_hand_name,
    }
    if dealer_cards is not None and salt is not None:
        state["dealer_cards_revealed"] = dealer_cards
        state["fair_salt_revealed"] = salt

    if state["player_stack"] == 0 or state["bot_stack"] == 0:
        state["status"] = "match_over"
    else:
        state["status"] = "hand_over"

    if history is not None:
        if winner == "player" and author:
            stats = _ensure_player_stats(history, author)
            stats["hands_won"] += 1
            stats["chips_won"] += pot
        elif winner == "split" and author:
            stats = _ensure_player_stats(history, author)
            stats["chips_won"] += pot // 2

        history["recent_hands"].insert(
            0,
            {
                "match_id": state["match_id"],
                "hand_id": state["hand_id"],
                "winner": winner,
                "pot": pot,
                "reason": reason,
                "finished_by": author,
                "issue_number": issue_number,
                "time": _now_iso(),
                "dealer_cards": dealer_cards,
                "fair_salt": salt,
                "fair_commit": state["fair_commit"],
            },
        )
        history["recent_hands"] = history["recent_hands"][:25]

        if state["status"] == "match_over":
            match_winner = "player" if state["bot_stack"] == 0 else "bot"
            history["matches"].insert(
                0,
                {
                    "match_id": state["match_id"],
                    "winner": match_winner,
                    "hands_played": state["hand_id"],
                    "finished_at": _now_iso(),
                    "winning_player": author if match_winner == "player" else "Крупье TalArc",
                },
            )
            history["matches"] = history["matches"][:25]


def _resolve_showdown(
    state: dict[str, Any],
    secret: str,
    history: dict[str, Any] | None,
    author: str | None,
    issue_number: int | None,
) -> None:
    payload = decrypt_json(state["secret_blob"], secret)
    dealer_cards = payload["dealer_cards"]
    salt = payload["salt"]

    state["street"] = "showdown"
    p_score, _, p_name = evaluate_best(state["player_cards"] + state["board"])
    b_score, _, b_name = evaluate_best(dealer_cards + state["board"])

    if p_score > b_score:
        winner = "player"
        reason = f"Гости корпы победили: {p_name} против {b_name}"
    elif b_score > p_score:
        winner = "bot"
        reason = f"Крупье TalArc победил: {b_name} против {p_name}"
    else:
        winner = "split"
        reason = f"Делёж банка ({p_name})"

    _append_log(state, "Шоудаун", "system", f"{reason} (банк: {state['pot']}).")
    _finish_hand(
        state,
        history,
        winner=winner,
        reason=reason,
        author=author,
        issue_number=issue_number,
        player_hand_name=p_name,
        bot_hand_name=b_name,
        dealer_cards=dealer_cards,
        salt=salt,
    )


def _runout_to_showdown(
    state: dict[str, Any],
    secret: str,
    history: dict[str, Any] | None,
    author: str | None,
    issue_number: int | None,
) -> None:
    needed = 5 - len(state["board"])
    if needed > 0:
        _draw_community_cards(state, secret, needed)
        _append_log(
            state,
            "Борд",
            "system",
            f"Олл-ин вскрытие: {' '.join(state['board'])}.",
        )
    _resolve_showdown(state, secret, history, author, issue_number)


def _advance_street(
    state: dict[str, Any],
    secret: str,
    history: dict[str, Any] | None,
    author: str | None,
    issue_number: int | None,
    rng: random.Random | None = None,
) -> None:
    _refund_uncalled_bet(state)
    if state["player_stack"] == 0 or state["bot_stack"] == 0:
        _runout_to_showdown(state, secret, history, author, issue_number)
        return

    state["player_bet"] = 0
    state["bot_bet"] = 0
    state["street_raises"] = 0
    state["min_raise"] = BIG_BLIND
    state["bb_option_pending"] = False
    state["street_first_checked"] = False

    if state["street"] == "preflop":
        state["street"] = "flop"
        _draw_community_cards(state, secret, 3)
        _append_log(state, "Флоп", "system", f"Флоп: {' '.join(state['board'])}.")
    elif state["street"] == "flop":
        state["street"] = "turn"
        _draw_community_cards(state, secret, 1)
        _append_log(state, "Тёрн", "system", f"Тёрн: {state['board'][-1]}.")
    elif state["street"] == "turn":
        state["street"] = "river"
        _draw_community_cards(state, secret, 1)
        _append_log(state, "Ривер", "system", f"Ривер: {state['board'][-1]}.")
    elif state["street"] == "river":
        _resolve_showdown(state, secret, history, author, issue_number)
        return

    if state["button"] == "player":
        _bot_turn(state, history, secret, author=author, issue_number=issue_number, rng=rng)


def _bot_choose_action(
    state: dict[str, Any],
    dealer_cards: list[str],
    rng: random.Random | None = None,
) -> tuple[str, int]:
    """Return ('fold'|'check'|'call'|'bet'|'raise'|'allin', amount_or_total)."""
    generator = rng or random.Random()
    equity = estimate_equity(dealer_cards, state["board"], iterations=220, rng=generator)
    to_call = max(0, state["player_bet"] - state["bot_bet"])
    pot = state["pot"]
    bot_stack = state["bot_stack"]

    if to_call == 0:
        can_bet = bot_stack > 0 and state["player_stack"] > 0
        if not can_bet:
            return ("check", 0)

        roll = generator.random()
        if equity >= 0.62 or (equity >= 0.50 and roll < 0.40) or (equity < 0.35 and roll < 0.12):
            target = _round_10(pot * (0.65 if equity >= 0.70 else 0.50))
            bet_amt = min(target, bot_stack, state["player_stack"])
            if bet_amt >= bot_stack:
                return ("allin", bot_stack)
            if bet_amt >= BIG_BLIND:
                return ("bet", bet_amt)
        return ("check", 0)

    call_amt = min(to_call, bot_stack)
    pot_odds = call_amt / max(1, pot + call_amt)

    if state["street"] == "preflop" and state["street_raises"] == 0 and to_call <= SMALL_BLIND:
        if equity >= 0.58 and bot_stack > call_amt + BIG_BLIND * 2 and state["player_stack"] > BIG_BLIND:
            raise_total = min(state["player_bet"] + BIG_BLIND * 2, state["bot_bet"] + bot_stack)
            return ("raise", raise_total)
        return ("call", call_amt)

    can_raise = (
        state["street_raises"] < 2
        and bot_stack > to_call + state["min_raise"]
        and state["player_stack"] > 0
    )
    if equity >= 0.72 and can_raise and generator.random() < 0.75:
        raise_by = max(state["min_raise"], _round_10(pot * 0.65))
        raise_total = state["player_bet"] + raise_by
        needed = raise_total - state["bot_bet"]
        if needed >= bot_stack:
            return ("allin", bot_stack)
        if raise_total - state["player_bet"] <= state["player_stack"]:
            return ("raise", raise_total)

    if equity + 0.04 >= pot_odds or (call_amt <= BIG_BLIND and equity >= 0.32):
        return ("call", call_amt)

    if call_amt <= max(BIG_BLIND * 2, pot * 0.35) and generator.random() < 0.12:
        return ("call", call_amt)

    return ("fold", 0)


def _bot_turn(
    state: dict[str, Any],
    history: dict[str, Any] | None,
    secret: str,
    author: str | None,
    issue_number: int | None,
    rng: random.Random | None = None,
) -> None:
    if state["status"] != "playing":
        return

    payload = decrypt_json(state["secret_blob"], secret)
    dealer_cards = payload["dealer_cards"]
    action, param = _bot_choose_action(state, dealer_cards, rng=rng)
    to_call = max(0, state["player_bet"] - state["bot_bet"])

    if action == "fold":
        state["last_bot_action"] = "Крупье TalArc сбросил карты"
        _append_log(state, "Крупье TalArc", "bot", "сбросил карты.")
        _finish_hand(
            state,
            history,
            winner="player",
            reason="Крупье TalArc сбросил карты",
            author=author,
            issue_number=issue_number,
        )
        return

    if action == "check":
        state["last_bot_action"] = "Крупье TalArc сказал чек"
        _append_log(state, "Крупье TalArc", "bot", "сказал чек.")
        if state["street"] == "preflop" and state["bb_option_pending"]:
            state["bb_option_pending"] = False
            _advance_street(state, secret, history, author, issue_number, rng=rng)
        elif state["street_first_checked"]:
            _advance_street(state, secret, history, author, issue_number, rng=rng)
        else:
            state["street_first_checked"] = True
        return

    if action == "call":
        paid = min(to_call, state["bot_stack"])
        state["bot_stack"] -= paid
        state["bot_bet"] += paid
        state["pot"] += paid
        is_allin = state["bot_stack"] == 0
        if is_allin:
            state["last_bot_action"] = f"Крупье TalArc заколлировал олл-ин ({paid})"
            _append_log(state, "Крупье TalArc", "bot", f"заколлировал олл-ин ({paid}).")
        else:
            state["last_bot_action"] = f"Крупье TalArc заколлировал {paid}"
            _append_log(state, "Крупье TalArc", "bot", f"заколлировал {paid}.")

        if state["street"] == "preflop" and state["bb_option_pending"] and state["button"] == "bot" and state["player_stack"] > 0:
            return
        _advance_street(state, secret, history, author, issue_number, rng=rng)
        return

    if action == "bet":
        amt = min(param, state["bot_stack"])
        state["bot_stack"] -= amt
        state["bot_bet"] += amt
        state["pot"] += amt
        state["street_raises"] += 1
        state["min_raise"] = max(BIG_BLIND, amt)
        state["street_first_checked"] = False
        state["bb_option_pending"] = False
        state["last_bot_action"] = f"Крупье TalArc поставил {amt}"
        _append_log(state, "Крупье TalArc", "bot", f"поставил {amt}.")
        return

    if action == "raise":
        needed = min(param - state["bot_bet"], state["bot_stack"])
        prev_high = max(state["player_bet"], state["bot_bet"])
        state["bot_stack"] -= needed
        state["bot_bet"] += needed
        state["pot"] += needed
        state["street_raises"] += 1
        state["min_raise"] = max(state["min_raise"], state["bot_bet"] - prev_high)
        state["street_first_checked"] = False
        state["bb_option_pending"] = False
        state["last_bot_action"] = f"Крупье TalArc поднял до {state['bot_bet']}"
        _append_log(state, "Крупье TalArc", "bot", f"поднял до {state['bot_bet']}.")
        return

    if action == "allin":
        amt = state["bot_stack"]
        prev_high = max(state["player_bet"], state["bot_bet"])
        state["bot_stack"] = 0
        state["bot_bet"] += amt
        state["pot"] += amt
        if state["bot_bet"] > prev_high:
            state["street_raises"] += 1
            state["min_raise"] = max(state["min_raise"], state["bot_bet"] - prev_high)
            state["street_first_checked"] = False
            state["bb_option_pending"] = False
            state["last_bot_action"] = f"Крупье TalArc пошёл в олл-ин ({state['bot_bet']})"
            _append_log(state, "Крупье TalArc", "bot", f"пошёл в олл-ин ({state['bot_bet']}).")
            if state["player_stack"] == 0:
                _advance_street(state, secret, history, author, issue_number, rng=rng)
        else:
            state["last_bot_action"] = f"Крупье TalArc заколлировал олл-ин ({amt})"
            _append_log(state, "Крупье TalArc", "bot", f"заколлировал олл-ин ({amt}).")
            _advance_street(state, secret, history, author, issue_number, rng=rng)


def get_valid_actions(state: dict[str, Any]) -> list[dict[str, str]]:
    """Return all currently legal actions for the visitor team."""
    if state["status"] == "match_over":
        m_id = state["match_id"]
        return [
            {
                "id": "new",
                "label": "🔄 Начать новый матч",
                "issue_title": f"poker:m{m_id}:new",
                "description": f"Сбросить стеки до 1 000 и начать Матч #{m_id + 1}",
            }
        ]

    if state["status"] == "hand_over":
        h_id = state["hand_id"]
        t_id = state["turn_id"]
        return [
            {
                "id": "next",
                "label": "🃏 Следующая раздача",
                "issue_title": f"poker:h{h_id}:t{t_id}:next",
                "description": "Передать фишку дилера и раздать новые карты",
            }
        ]

    h_id = state["hand_id"]
    t_id = state["turn_id"]
    p_stack = state["player_stack"]
    b_stack = state["bot_stack"]
    p_bet = state["player_bet"]
    b_bet = state["bot_bet"]
    pot = state["pot"]
    to_call = max(0, b_bet - p_bet)

    actions: list[dict[str, str]] = []

    if to_call == 0:
        actions.append(
            {
                "id": "check",
                "label": "✅ Чек",
                "issue_title": f"poker:h{h_id}:t{t_id}:check",
                "description": "Передать ход без ставки",
            }
        )
        if p_stack > 0 and b_stack > 0:
            max_eff = min(p_stack, b_stack)
            b1 = max(BIG_BLIND, _round_10(pot * 0.5))
            b2 = max(b1 + BIG_BLIND, _round_10(pot))
            seen_bets: set[int] = set()
            for b in (b1, b2):
                if BIG_BLIND <= b < max_eff and b not in seen_bets:
                    seen_bets.add(b)
                    actions.append(
                        {
                            "id": f"bet{b}",
                            "label": f"💰 Бет {b}",
                            "issue_title": f"poker:h{h_id}:t{t_id}:bet{b}",
                            "description": f"Поставить {b} фишек в банк {pot}",
                        }
                    )
            actions.append(
                {
                    "id": "allin",
                    "label": f"🔥 Олл-ин ({p_stack})",
                    "issue_title": f"poker:h{h_id}:t{t_id}:allin",
                    "description": f"Поставить все оставшиеся {p_stack} фишек",
                }
            )
    else:
        call_amt = min(to_call, p_stack)
        call_label = (
            f"📞 Колл олл-ин ({call_amt})"
            if call_amt == p_stack
            else f"📞 Колл {call_amt}"
        )
        actions.append(
            {
                "id": "call",
                "label": call_label,
                "issue_title": f"poker:h{h_id}:t{t_id}:call",
                "description": f"Уравнять ставку ({call_amt} фишек)",
            }
        )
        if state["street_raises"] < 3 and p_stack > to_call and b_stack > 0:
            r1 = b_bet + max(BIG_BLIND, state["min_raise"])
            r2 = b_bet + max(BIG_BLIND * 2, _round_10(pot))
            seen_raises: set[int] = set()
            for r_total in (r1, r2):
                needed = r_total - p_bet
                bot_needed = r_total - b_bet
                if to_call < needed < p_stack and bot_needed < b_stack and r_total not in seen_raises:
                    seen_raises.add(r_total)
                    actions.append(
                        {
                            "id": f"raise{r_total}",
                            "label": f"⬆️ Рейз до {r_total}",
                            "issue_title": f"poker:h{h_id}:t{t_id}:raise{r_total}",
                            "description": f"Поднять общую ставку на улице до {r_total}",
                        }
                    )
        if p_stack > to_call and b_stack > 0:
            actions.append(
                {
                    "id": "allin",
                    "label": f"🔥 Олл-ин ({p_stack})",
                    "issue_title": f"poker:h{h_id}:t{t_id}:allin",
                    "description": f"Поставить все оставшиеся {p_stack} фишек",
                }
            )
        actions.append(
            {
                "id": "fold",
                "label": "🏳️ Фолд",
                "issue_title": f"poker:h{h_id}:t{t_id}:fold",
                "description": "Сбросить карты и отдать банк крупье",
            }
        )

    return actions


def apply_issue_command(
    state: dict[str, Any],
    history: dict[str, Any],
    secret: str,
    issue_title: str,
    author: str,
    issue_number: int,
    rng: random.Random | None = None,
) -> tuple[dict[str, Any], dict[str, Any], bool, str, str]:
    """Validate and apply an issue title command. Returns (state, history, changed, comment, state_reason)."""
    title = issue_title.strip()
    valid = get_valid_actions(state)
    valid_by_title = {item["issue_title"]: item for item in valid}

    if title not in valid_by_title:
        m_new = NEW_MATCH_RE.match(title)
        m_act = ISSUE_COMMAND_RE.match(title)
        if m_new or m_act:
            reason = (
                f"Этот ход (`{title}`) уже устарел — кто-то из гостей корпы успел походить раньше "
                f"(сейчас: Матч #{state['match_id']}, Раздача #{state['hand_id']}, Ход #{state['turn_id']}, статус `{state['status']}`).\n\n"
                "Вернись на [страницу профиля](../../), чтобы выбрать актуальное действие!"
            )
        else:
            reason = (
                f"Неизвестная покерная команда `{title}`.\n\n"
                "Пожалуйста, выбери одно из доступных действий на [странице профиля](../../)."
            )
        return state, history, False, reason, "not_planned"

    chosen = valid_by_title[title]
    action_id = chosen["id"]

    stats = _ensure_player_stats(history, author)
    stats["moves"] += 1
    state["turn_id"] += 1
    state["move_seq"] += 1

    if action_id == "new":
        next_match_id = state["match_id"] + 1
        new_state, history = new_match(
            secret=secret,
            history=history,
            match_id=next_match_id,
            move_seq=state["move_seq"],
            rng=rng,
        )
        comment = (
            f"@{author} запустил **Матч #{next_match_id}** за покерным столом TalArc! "
            f"Карты гостей: `{' '.join(new_state['player_cards'])}`."
            + (f" 🤖 {new_state['last_bot_action']}." if new_state["last_bot_action"] else "")
        )
        return new_state, history, True, comment, "completed"

    if action_id == "next":
        state = deal_next_hand(state, secret, history=history, rng=rng)
        comment = (
            f"@{author} начал **Раздачу #{state['hand_id']}**! "
            f"Карты гостей: `{' '.join(state['player_cards'])}`."
            + (f" 🤖 {state['last_bot_action']}." if state["last_bot_action"] else "")
        )
        return state, history, True, comment, "completed"

    to_call = max(0, state["bot_bet"] - state["player_bet"])
    if action_id == "fold":
        _append_log(state, author, "player", "сбросил карты.", issue_number=issue_number)
        _finish_hand(
            state,
            history,
            winner="bot",
            reason=f"{author} сбросил карты",
            author=author,
            issue_number=issue_number,
        )
        comment = f"@{author} сбросил карты. Крупье TalArc забирает банк **{state['pot']}**."
        return state, history, True, comment, "completed"

    if action_id == "check":
        _append_log(state, author, "player", "сказал чек.", issue_number=issue_number)
        if state["street"] == "preflop" and state["bb_option_pending"]:
            state["bb_option_pending"] = False
            _advance_street(state, secret, history, author, issue_number, rng=rng)
        elif state["street_first_checked"]:
            _advance_street(state, secret, history, author, issue_number, rng=rng)
        else:
            state["street_first_checked"] = True
            _bot_turn(state, history, secret, author=author, issue_number=issue_number, rng=rng)
    elif action_id == "call":
        paid = min(to_call, state["player_stack"])
        state["player_stack"] -= paid
        state["player_bet"] += paid
        state["pot"] += paid
        msg = f"уравнял олл-ин ({paid})." if state["player_stack"] == 0 else f"уравнял {paid}."
        _append_log(state, author, "player", msg, issue_number=issue_number)

        if state["street"] == "preflop" and state["bb_option_pending"] and state["button"] == "player" and state["bot_stack"] > 0:
            _bot_turn(state, history, secret, author=author, issue_number=issue_number, rng=rng)
        else:
            _advance_street(state, secret, history, author, issue_number, rng=rng)
    elif action_id.startswith("bet"):
        amt = int(action_id[3:])
        state["player_stack"] -= amt
        state["player_bet"] += amt
        state["pot"] += amt
        state["street_raises"] += 1
        state["min_raise"] = max(BIG_BLIND, amt)
        state["street_first_checked"] = False
        state["bb_option_pending"] = False
        _append_log(state, author, "player", f"поставил {amt}.", issue_number=issue_number)
        _bot_turn(state, history, secret, author=author, issue_number=issue_number, rng=rng)
    elif action_id.startswith("raise"):
        r_total = int(action_id[5:])
        needed = r_total - state["player_bet"]
        prev_high = max(state["player_bet"], state["bot_bet"])
        state["player_stack"] -= needed
        state["player_bet"] += needed
        state["pot"] += needed
        state["street_raises"] += 1
        state["min_raise"] = max(state["min_raise"], state["player_bet"] - prev_high)
        state["street_first_checked"] = False
        state["bb_option_pending"] = False
        _append_log(state, author, "player", f"поднял до {state['player_bet']}.", issue_number=issue_number)
        _bot_turn(state, history, secret, author=author, issue_number=issue_number, rng=rng)
    elif action_id == "allin":
        amt = state["player_stack"]
        prev_high = max(state["player_bet"], state["bot_bet"])
        state["player_stack"] = 0
        state["player_bet"] += amt
        state["pot"] += amt
        if state["player_bet"] > prev_high:
            state["street_raises"] += 1
            state["min_raise"] = max(state["min_raise"], state["player_bet"] - prev_high)
            state["street_first_checked"] = False
            state["bb_option_pending"] = False
            _append_log(state, author, "player", f"пошёл в олл-ин ({state['player_bet']}).", issue_number=issue_number)
            if state["bot_stack"] == 0:
                _advance_street(state, secret, history, author, issue_number, rng=rng)
            else:
                _bot_turn(state, history, secret, author=author, issue_number=issue_number, rng=rng)
        else:
            _append_log(state, author, "player", f"уравнял олл-ин ({amt}).", issue_number=issue_number)
            _advance_street(state, secret, history, author, issue_number, rng=rng)

    parts = [f"@{author} сыграл **{chosen['label']}**."]
    if state["last_bot_action"]:
        parts.append(f"🤖 {state['last_bot_action']}.")
    if state["last_result"]:
        parts.append(f"🏆 **{state['last_result']['reason']}** (банк: {state['last_result']['amount']}).")
    elif state["board"]:
        parts.append(f"Борд: `{' '.join(state['board'])}` | Банк: **{state['pot']}**.")
    parts.append("Обновлённый стол — на [странице профиля](../../)!")
    return state, history, True, " ".join(parts), "completed"
