"""Casino-grade SVG poker table renderer."""

from __future__ import annotations

from typing import Any
from xml.sax.saxutils import escape

from poker.evaluator import describe_preflop, evaluate_best

SUIT_SYMBOL = {
    "s": "♠",
    "h": "♥",
    "d": "♦",
    "c": "♣",
}

SUIT_COLOR = {
    "s": "#1b1f23",
    "c": "#1b1f23",
    "h": "#d62828",
    "d": "#d62828",
}

STREET_LABEL = {
    "preflop": "PRE-FLOP",
    "flop": "FLOP",
    "turn": "TURN",
    "river": "RIVER",
    "showdown": "SHOWDOWN",
}


def _display_rank(rank_char: str) -> str:
    return "10" if rank_char == "T" else rank_char


def _render_card_face(x: int, y: int, card: str, w: int = 58, h: int = 82) -> str:
    rank = _display_rank(card[0])
    suit_ch = card[1]
    suit = SUIT_SYMBOL[suit_ch]
    color = SUIT_COLOR[suit_ch]
    rank_font = 14 if len(rank) == 2 else 15
    return (
        f'<g transform="translate({x},{y})">'
        f'<rect width="{w}" height="{h}" rx="7" fill="#fdfdfb" stroke="#d0d7de" stroke-width="1.2" filter="url(#cardShadow)"/>'
        f'<text x="6" y="17" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="{rank_font}" font-weight="700" fill="{color}">{escape(rank)}</text>'
        f'<text x="6" y="30" font-family="Segoe UI Symbol,Apple Symbols,sans-serif" font-size="13" fill="{color}">{suit}</text>'
        f'<text x="{w / 2:.1f}" y="{h / 2 + 11:.1f}" text-anchor="middle" font-family="Segoe UI Symbol,Apple Symbols,sans-serif" font-size="30" fill="{color}">{suit}</text>'
        f'<text x="{w - 6}" y="{h - 7}" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="{rank_font}" font-weight="700" fill="{color}">{escape(rank)}</text>'
        f"</g>"
    )


def _render_card_back(x: int, y: int, w: int = 58, h: int = 82) -> str:
    return (
        f'<g transform="translate({x},{y})">'
        f'<rect width="{w}" height="{h}" rx="7" fill="#fdfdfb" stroke="#d0d7de" stroke-width="1.2" filter="url(#cardShadow)"/>'
        f'<rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="4" fill="url(#cardBackPattern)" stroke="#f4d06f" stroke-width="1"/>'
        f'<circle cx="{w / 2:.1f}" cy="{h / 2:.1f}" r="11" fill="#8c1d18" stroke="#f4d06f" stroke-width="1.2"/>'
        f'<text x="{w / 2:.1f}" y="{h / 2 + 4:.1f}" text-anchor="middle" font-family="Segoe UI,sans-serif" font-size="11" font-weight="700" fill="#f4d06f">♠</text>'
        f"</g>"
    )


def _render_card_placeholder(x: int, y: int, w: int = 58, h: int = 82) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" '
        f'fill="#0b3d28" fill-opacity="0.45" stroke="#3b8f66" stroke-width="1.4" stroke-dasharray="4 4"/>'
    )


def _render_dealer_button(cx: int, cy: int) -> str:
    return (
        f'<g transform="translate({cx},{cy})">'
        f'<circle r="11" fill="#f4d06f" stroke="#7c5800" stroke-width="1.6"/>'
        f'<text y="4" text-anchor="middle" font-family="Segoe UI,sans-serif" font-size="11" font-weight="800" fill="#3a2800">D</text>'
        f"</g>"
    )


def render_table_svg(state: dict[str, Any]) -> str:
    """Render current Texas Hold'em state as a self-contained 880x500 SVG."""
    parts: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 500" width="880" height="500" role="img" aria-label="Texas Holdem Poker Table">',
        "<defs>",
        '<linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#0d1117"/>'
        '<stop offset="100%" stop-color="#161b22"/>'
        "</linearGradient>",
        '<linearGradient id="railGrad" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#5a351e"/>'
        '<stop offset="50%" stop-color="#3b2111"/>'
        '<stop offset="100%" stop-color="#4e2c17"/>'
        "</linearGradient>",
        '<radialGradient id="feltGrad" cx="50%" cy="48%" r="58%">'
        '<stop offset="0%" stop-color="#1d7a4c"/>'
        '<stop offset="70%" stop-color="#125836"/>'
        '<stop offset="100%" stop-color="#0b3b24"/>'
        "</radialGradient>",
        '<filter id="cardShadow" x="-15%" y="-15%" width="140%" height="140%">'
        '<feDropShadow dx="0" dy="3" stdDeviation="2.5" flood-color="#000000" flood-opacity="0.45"/>'
        "</filter>",
        '<pattern id="cardBackPattern" width="10" height="10" patternUnits="userSpaceOnUse">'
        '<rect width="10" height="10" fill="#8c1d18"/>'
        '<path d="M5 0 L10 5 L5 10 L0 5 Z" fill="#a82721" stroke="#c9933b" stroke-width="0.4"/>'
        "</pattern>",
        "</defs>",
        # Background
        '<rect width="880" height="500" rx="14" fill="url(#bgGrad)"/>',
        # Top header bar
        f'<text x="34" y="27" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="700" fill="#e6edf3">'
        f"♠ TEXAS HOLD&apos;EM • MATCH #{state['match_id']} • HAND #{state['hand_id']}"
        f"</text>",
        f'<text x="846" y="27" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11" fill="#8b949e">'
        f"BLINDS 10/20 • FAIR: {escape(state['fair_commit'][:10])}…"
        f"</text>",
        # Table rail & felt
        '<rect x="30" y="42" width="820" height="422" rx="205" fill="url(#railGrad)" stroke="#c99a3e" stroke-width="2.5"/>',
        '<rect x="48" y="58" width="784" height="390" rx="188" fill="url(#feltGrad)" stroke="#082818" stroke-width="3"/>',
        '<rect x="76" y="84" width="728" height="338" rx="162" fill="none" stroke="#f4d06f" stroke-opacity="0.22" stroke-width="1.5"/>',
    ]

    # Top seat: Dealer Bot
    bot_cards = state.get("dealer_cards_revealed")
    parts.append(
        '<g transform="translate(130,78)">'
        '<rect width="224" height="58" rx="12" fill="#0d1117" fill-opacity="0.78" stroke="#30363d" stroke-width="1.2"/>'
        '<text x="14" y="24" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="700" fill="#f0f6fc">🤖 DEALER BOT</text>'
        f'<text x="14" y="44" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="700" fill="#f4d06f">Stack: {state["bot_stack"]}</text>'
        "</g>"
    )
    if state["button"] == "bot":
        parts.append(_render_dealer_button(362, 107))

    if bot_cards:
        parts.append(_render_card_face(378, 72, bot_cards[0]))
        parts.append(_render_card_face(444, 72, bot_cards[1]))
    else:
        parts.append(_render_card_back(378, 72))
        parts.append(_render_card_back(444, 72))

    # Bot right-side badge (bet or showdown hand)
    bot_right_lines: list[str] = []
    if state["bot_bet"] > 0 and state["status"] == "playing":
        bot_right_lines.append(f"Bet: {state['bot_bet']}")
    elif state.get("last_result") and state["last_result"].get("bot_hand_name"):
        bot_right_lines.append(state["last_result"]["bot_hand_name"])
    else:
        bot_right_lines.append("Hidden Hole Cards")
    if state.get("last_bot_action"):
        bot_right_lines.append(state["last_bot_action"])

    parts.append(
        '<g transform="translate(520,78)">'
        '<rect width="230" height="58" rx="12" fill="#0d1117" fill-opacity="0.65" stroke="#30363d" stroke-width="1"/>'
        f'<text x="14" y="25" font-family="Segoe UI,system-ui,sans-serif" font-size="12" font-weight="700" fill="#7ee787">{escape(bot_right_lines[0][:28])}</text>'
        + (
            f'<text x="14" y="44" font-family="Segoe UI,system-ui,sans-serif" font-size="11" fill="#c9d1d9">{escape(bot_right_lines[1][:32])}</text>'
            if len(bot_right_lines) > 1
            else ""
        )
        + "</g>"
    )

    # Center: Street & Pot pills
    street_text = STREET_LABEL.get(state["street"], state["street"].upper())
    parts.append(
        '<g transform="translate(290,174)">'
        '<rect width="120" height="26" rx="13" fill="#0d1117" fill-opacity="0.8" stroke="#3fb950" stroke-width="1.2"/>'
        f'<text x="60" y="17" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="12" font-weight="700" fill="#7ee787">{escape(street_text)}</text>'
        "</g>"
    )
    parts.append(
        '<g transform="translate(425,174)">'
        '<rect width="165" height="26" rx="13" fill="#2b2106" fill-opacity="0.92" stroke="#f4d06f" stroke-width="1.4"/>'
        f'<text x="82.5" y="17" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="800" fill="#f4d06f">POT: {state["pot"]}</text>'
        "</g>"
    )

    # Community board (5 slots)
    board = state.get("board", [])
    start_x = 275
    for idx in range(5):
        cx = start_x + idx * 68
        if idx < len(board):
            parts.append(_render_card_face(cx, 210, board[idx]))
        else:
            parts.append(_render_card_placeholder(cx, 210))

    # Middle banner (Winner or prompt)
    last_result = state.get("last_result")
    if last_result:
        winner = last_result["winner"]
        if winner == "player":
            bg, border, fg = "#133a24", "#3fb950", "#7ee787"
            prefix = "🏆 "
        elif winner == "bot":
            bg, border, fg = "#3d1418", "#f85149", "#ffa198"
            prefix = "🤖 "
        else:
            bg, border, fg = "#2b240b", "#d29922", "#f4d06f"
            prefix = "🤝 "
        banner_text = f"{prefix}{last_result['reason']} (+{last_result['amount']})"
        parts.append(
            f'<g transform="translate(175,302)">'
            f'<rect width="530" height="30" rx="15" fill="{bg}" stroke="{border}" stroke-width="1.5"/>'
            f'<text x="265" y="19" text-anchor="middle" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="700" fill="{fg}">{escape(banner_text[:68])}</text>'
            "</g>"
        )
    else:
        prompt = "Your turn! Pick an action below the table."
        parts.append(
            '<g transform="translate(240,304)">'
            '<rect width="400" height="26" rx="13" fill="#0d1117" fill-opacity="0.58" stroke="#30363d" stroke-width="1"/>'
            f'<text x="200" y="17" text-anchor="middle" font-family="Segoe UI,system-ui,sans-serif" font-size="12" fill="#e6edf3">{escape(prompt)}</text>'
            "</g>"
        )

    # Bottom seat: Challengers (Visitors)
    parts.append(
        '<g transform="translate(130,354)">'
        '<rect width="224" height="58" rx="12" fill="#0d1117" fill-opacity="0.78" stroke="#58a6ff" stroke-width="1.2"/>'
        '<text x="14" y="24" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="700" fill="#79c0ff">👥 CHALLENGERS (YOU)</text>'
        f'<text x="14" y="44" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="700" fill="#f4d06f">Stack: {state["player_stack"]}</text>'
        "</g>"
    )
    if state["button"] == "player":
        parts.append(_render_dealer_button(362, 383))

    p_cards = state.get("player_cards", [])
    if len(p_cards) == 2:
        parts.append(_render_card_face(378, 342, p_cards[0]))
        parts.append(_render_card_face(444, 342, p_cards[1]))

    # Player right-side badge (hand strength + current street bet)
    if len(p_cards) == 2 and len(board) >= 3:
        _, _, hand_label = evaluate_best(p_cards + board)
    elif len(p_cards) == 2:
        hand_label = describe_preflop(p_cards)
    else:
        hand_label = ""
    bet_line = (
        f"Bet: {state['player_bet']}"
        if state["player_bet"] > 0 and state["status"] == "playing"
        else ("Match Over" if state["status"] == "match_over" else "Ready")
    )
    parts.append(
        '<g transform="translate(520,354)">'
        '<rect width="230" height="58" rx="12" fill="#0d1117" fill-opacity="0.65" stroke="#30363d" stroke-width="1"/>'
        f'<text x="14" y="25" font-family="Segoe UI,system-ui,sans-serif" font-size="12" font-weight="700" fill="#79c0ff">{escape(hand_label[:28])}</text>'
        f'<text x="14" y="44" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11" fill="#c9d1d9">{escape(bet_line)}</text>'
        "</g>"
    )

    # Footer caption
    parts.append(
        '<text x="440" y="486" text-anchor="middle" font-family="Segoe UI,system-ui,sans-serif" font-size="11" fill="#8b949e">'
        "Play directly from this GitHub profile via Issues + GitHub Actions • Dealer cards AES-encrypted &amp; Provably Fair"
        "</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts)
