"""Casino-noir SVG poker table renderer for «Покерный стол в корпе TalArc»."""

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
    "preflop": "ПРЕФЛОП",
    "flop": "ФЛОП",
    "turn": "ТЁРН",
    "river": "РИВЕР",
    "showdown": "ШОУДАУН",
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
        f'<rect width="{w}" height="{h}" rx="7" fill="#fdfcf8" stroke="#d4c7a5" stroke-width="1.2" filter="url(#cardShadow)"/>'
        f'<text x="6" y="17" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="{rank_font}" font-weight="700" fill="{color}">{escape(rank)}</text>'
        f'<text x="6" y="30" font-family="Segoe UI Symbol,Apple Symbols,sans-serif" font-size="13" fill="{color}">{suit}</text>'
        f'<text x="{w / 2:.1f}" y="{h / 2 + 11:.1f}" text-anchor="middle" font-family="Segoe UI Symbol,Apple Symbols,sans-serif" font-size="30" fill="{color}">{suit}</text>'
        f'<text x="{w - 6}" y="{h - 7}" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="{rank_font}" font-weight="700" fill="{color}">{escape(rank)}</text>'
        f"</g>"
    )


def _render_card_back(x: int, y: int, w: int = 58, h: int = 82) -> str:
    return (
        f'<g transform="translate({x},{y})">'
        f'<rect width="{w}" height="{h}" rx="7" fill="#fdfcf8" stroke="#d4c7a5" stroke-width="1.2" filter="url(#cardShadow)"/>'
        f'<rect x="4" y="4" width="{w - 8}" height="{h - 8}" rx="4" fill="url(#cardBackPattern)" stroke="#e6c15a" stroke-width="1"/>'
        f'<circle cx="{w / 2:.1f}" cy="{h / 2:.1f}" r="12" fill="#6b1414" stroke="#e6c15a" stroke-width="1.3"/>'
        f'<text x="{w / 2:.1f}" y="{h / 2 + 4:.1f}" text-anchor="middle" font-family="Georgia,serif" font-size="12" font-weight="800" fill="#f5d77a">T</text>'
        f"</g>"
    )


def _render_card_placeholder(x: int, y: int, w: int = 58, h: int = 82) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" '
        f'fill="#0a3824" fill-opacity="0.45" stroke="#d4af37" stroke-opacity="0.32" stroke-width="1.3" stroke-dasharray="4 4"/>'
    )


def _render_dealer_button(cx: int, cy: int) -> str:
    return (
        f'<g transform="translate({cx},{cy})">'
        f'<circle r="11" fill="#f4d06f" stroke="#7c5800" stroke-width="1.6"/>'
        f'<text y="4" text-anchor="middle" font-family="Segoe UI,sans-serif" font-size="11" font-weight="800" fill="#3a2800">Д</text>'
        f"</g>"
    )


def _render_chip_stack(cx: int, cy: int, color: str = "#d4af37") -> str:
    return (
        f'<g transform="translate({cx},{cy})">'
        f'<ellipse cx="0" cy="4" rx="9" ry="4" fill="#161b22" stroke="{color}" stroke-width="1.2"/>'
        f'<ellipse cx="0" cy="0" rx="9" ry="4" fill="#21262d" stroke="{color}" stroke-width="1.2"/>'
        f'<ellipse cx="0" cy="-4" rx="9" ry="4" fill="{color}" stroke="#fff3c4" stroke-width="0.9"/>'
        f"</g>"
    )


def render_table_svg(state: dict[str, Any]) -> str:
    """Render current Texas Hold'em state as a bespoke 880x500 TalArc SVG table."""
    parts: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 500" width="880" height="500" role="img" aria-label="Покерный стол в корпе TalArc">',
        "<defs>",
        '<linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#080b11"/>'
        '<stop offset="100%" stop-color="#111826"/>'
        "</linearGradient>",
        '<linearGradient id="railGrad" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#5c311a"/>'
        '<stop offset="50%" stop-color="#33190c"/>'
        '<stop offset="100%" stop-color="#4e2915"/>'
        "</linearGradient>",
        '<radialGradient id="feltGrad" cx="50%" cy="48%" r="58%">'
        '<stop offset="0%" stop-color="#1e7c4d"/>'
        '<stop offset="68%" stop-color="#115434"/>'
        '<stop offset="100%" stop-color="#093620"/>'
        "</radialGradient>",
        '<filter id="cardShadow" x="-15%" y="-15%" width="140%" height="140%">'
        '<feDropShadow dx="0" dy="3" stdDeviation="2.5" flood-color="#000000" flood-opacity="0.5"/>'
        "</filter>",
        '<pattern id="cardBackPattern" width="10" height="10" patternUnits="userSpaceOnUse">'
        '<rect width="10" height="10" fill="#6b1414"/>'
        '<path d="M5 0 L10 5 L5 10 L0 5 Z" fill="#8d1e1e" stroke="#d4af37" stroke-width="0.45"/>'
        "</pattern>",
        "</defs>",
        # Obsidian background + Art-Deco brass corner accents
        '<rect width="880" height="500" rx="14" fill="url(#bgGrad)"/>',
        '<path d="M14 34 V14 H34 M846 14 H866 V34 M14 466 V486 H34 M846 486 H866 V466" fill="none" stroke="#c99a3e" stroke-opacity="0.45" stroke-width="1.6"/>',
        # Top header bar
        f'<text x="38" y="27" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="800" fill="#f0f6fc">'
        f"♠ ПОКЕРНЫЙ СТОЛ В КОРПЕ TALARC • МАТЧ #{state['match_id']} • РАЗДАЧА #{state['hand_id']}"
        f"</text>",
        f'<text x="842" y="27" text-anchor="end" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11" fill="#8b949e">'
        f"БЛАЙНДЫ 10/20 • ХЭШ: {escape(state['fair_commit'][:10])}…"
        f"</text>",
        # Table rail & felt
        '<rect x="30" y="42" width="820" height="422" rx="205" fill="url(#railGrad)" stroke="#d4af37" stroke-width="2.5"/>',
        '<rect x="48" y="58" width="784" height="390" rx="188" fill="url(#feltGrad)" stroke="#072215" stroke-width="3"/>',
        '<rect x="74" y="82" width="732" height="342" rx="164" fill="none" stroke="#f4d06f" stroke-opacity="0.26" stroke-width="1.5"/>',
        # TalArc Corp felt watermark crest
        '<g opacity="0.11" transform="translate(440,252)">'
        '<polygon points="0,-62 72,0 0,62 -72,0" fill="none" stroke="#f5d77a" stroke-width="2"/>'
        '<text y="-4" text-anchor="middle" font-family="Georgia,serif" font-size="22" font-weight="800" letter-spacing="4" fill="#f5d77a">TALARC</text>'
        '<text y="16" text-anchor="middle" font-family="Segoe UI,sans-serif" font-size="9" font-weight="700" letter-spacing="2.5" fill="#f5d77a">CORPORATE LOUNGE</text>'
        "</g>",
    ]

    # Top seat: Крупье TalArc
    bot_cards = state.get("dealer_cards_revealed")
    parts.append(
        '<g transform="translate(116,78)">'
        '<rect width="238" height="58" rx="12" fill="#0d1117" fill-opacity="0.82" stroke="#d4af37" stroke-opacity="0.45" stroke-width="1.2"/>'
        '<text x="14" y="24" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="700" fill="#f0f6fc">🤖 КРУПЬЕ TALARC</text>'
        f'<text x="14" y="44" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="700" fill="#f4d06f">Стек: {state["bot_stack"]}</text>'
        "</g>"
    )
    parts.append(_render_chip_stack(332, 112, "#d4af37"))
    if state["button"] == "bot":
        parts.append(_render_dealer_button(364, 107))

    if bot_cards:
        parts.append(_render_card_face(378, 72, bot_cards[0]))
        parts.append(_render_card_face(444, 72, bot_cards[1]))
    else:
        parts.append(_render_card_back(378, 72))
        parts.append(_render_card_back(444, 72))

    # Bot right-side badge
    bot_right_lines: list[str] = []
    if state["bot_bet"] > 0 and state["status"] == "playing":
        bot_right_lines.append(f"Ставка: {state['bot_bet']}")
    elif state.get("last_result") and state["last_result"].get("bot_hand_name"):
        bot_right_lines.append(state["last_result"]["bot_hand_name"])
    else:
        bot_right_lines.append("Карты скрыты")
    if state.get("last_bot_action"):
        bot_right_lines.append(state["last_bot_action"])

    parts.append(
        '<g transform="translate(526,78)">'
        '<rect width="238" height="58" rx="12" fill="#0d1117" fill-opacity="0.7" stroke="#30363d" stroke-width="1"/>'
        f'<text x="14" y="24" font-family="Segoe UI,system-ui,sans-serif" font-size="12" font-weight="700" fill="#7ee787">{escape(bot_right_lines[0][:30])}</text>'
        + (
            f'<text x="14" y="44" font-family="Segoe UI,system-ui,sans-serif" font-size="11" fill="#c9d1d9">{escape(bot_right_lines[1][:34])}</text>'
            if len(bot_right_lines) > 1
            else ""
        )
        + "</g>"
    )

    # Center: Street & Pot pills
    street_text = STREET_LABEL.get(state["street"], state["street"].upper())
    parts.append(
        '<g transform="translate(285,174)">'
        '<rect width="128" height="26" rx="13" fill="#0d1117" fill-opacity="0.82" stroke="#3fb950" stroke-width="1.2"/>'
        f'<text x="64" y="17" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="12" font-weight="700" fill="#7ee787">{escape(street_text)}</text>'
        "</g>"
    )
    parts.append(
        '<g transform="translate(427,174)">'
        '<rect width="168" height="26" rx="13" fill="#2b2106" fill-opacity="0.94" stroke="#f4d06f" stroke-width="1.4"/>'
        f'<text x="84" y="17" text-anchor="middle" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="800" fill="#f4d06f">БАНК: {state["pot"]}</text>'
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
            f'<g transform="translate(165,302)">'
            f'<rect width="550" height="30" rx="15" fill="{bg}" stroke="{border}" stroke-width="1.5"/>'
            f'<text x="275" y="19" text-anchor="middle" font-family="Segoe UI,system-ui,sans-serif" font-size="12.5" font-weight="700" fill="{fg}">{escape(banner_text[:70])}</text>'
            "</g>"
        )
    else:
        prompt = "Твой ход — выбери действие под столом"
        parts.append(
            '<g transform="translate(230,304)">'
            '<rect width="420" height="26" rx="13" fill="#0d1117" fill-opacity="0.62" stroke="#30363d" stroke-width="1"/>'
            f'<text x="210" y="17" text-anchor="middle" font-family="Segoe UI,system-ui,sans-serif" font-size="12" fill="#e6edf3">{escape(prompt)}</text>'
            "</g>"
        )

    # Bottom seat: Гости корпы (Вы)
    parts.append(
        '<g transform="translate(116,354)">'
        '<rect width="238" height="58" rx="12" fill="#0d1117" fill-opacity="0.82" stroke="#58a6ff" stroke-width="1.2"/>'
        '<text x="14" y="24" font-family="Segoe UI,system-ui,sans-serif" font-size="13" font-weight="700" fill="#79c0ff">👥 ГОСТИ КОРПЫ (ВЫ)</text>'
        f'<text x="14" y="44" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="13" font-weight="700" fill="#f4d06f">Стек: {state["player_stack"]}</text>'
        "</g>"
    )
    parts.append(_render_chip_stack(332, 388, "#58a6ff"))
    if state["button"] == "player":
        parts.append(_render_dealer_button(364, 383))

    p_cards = state.get("player_cards", [])
    if len(p_cards) == 2:
        parts.append(_render_card_face(378, 342, p_cards[0]))
        parts.append(_render_card_face(444, 342, p_cards[1]))

    # Player right-side badge
    if len(p_cards) == 2 and len(board) >= 3:
        _, _, hand_label = evaluate_best(p_cards + board)
    elif len(p_cards) == 2:
        hand_label = describe_preflop(p_cards)
    else:
        hand_label = ""
    bet_line = (
        f"Ставка: {state['player_bet']}"
        if state["player_bet"] > 0 and state["status"] == "playing"
        else ("Матч завершён" if state["status"] == "match_over" else "Ждём раздачу")
    )
    parts.append(
        '<g transform="translate(526,354)">'
        '<rect width="238" height="58" rx="12" fill="#0d1117" fill-opacity="0.7" stroke="#30363d" stroke-width="1"/>'
        f'<text x="14" y="24" font-family="Segoe UI,system-ui,sans-serif" font-size="12" font-weight="700" fill="#79c0ff">{escape(hand_label[:30])}</text>'
        f'<text x="14" y="44" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11" fill="#c9d1d9">{escape(bet_line)}</text>'
        "</g>"
    )

    # Footer caption
    parts.append(
        '<text x="440" y="486" text-anchor="middle" font-family="Segoe UI,system-ui,sans-serif" font-size="11" fill="#8b949e">'
        "Покерный стол в корпе TalArc • Техасский холдем • Карты крупье зашифрованы (Provably Fair)"
        "</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts)
