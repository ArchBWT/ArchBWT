"""Russian README.md renderer for «Покерный стол в корпе TalArc»."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from poker.engine import get_valid_actions

SUIT_EMOJI = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}

STREET_RU = {
    "preflop": "Префлоп",
    "flop": "Флоп",
    "turn": "Тёрн",
    "river": "Ривер",
    "showdown": "Шоудаун",
}


def _fmt_card(card: str) -> str:
    rank = "10" if card[0] == "T" else card[0]
    return f"`{rank}{SUIT_EMOJI[card[1]]}`"


def _fmt_cards(cards: list[str]) -> str:
    return " ".join(_fmt_card(c) for c in cards) if cards else "—"


def _issue_link(repo_owner: str, repo_name: str, issue_title: str, description: str) -> str:
    body = (
        "Просто нажми **Create** (или **Submit new issue**) — редактировать ничего не нужно!\n\n"
        f"> Ход: `{issue_title}` ({description})\n"
        "> Стол обновится автоматически примерно за 15–30 секунд."
    )
    return (
        f"https://github.com/{repo_owner}/{repo_name}/issues/new"
        f"?title={quote(issue_title, safe='')}&body={quote(body, safe='')}"
    )


def render_readme(
    state: dict[str, Any],
    history: dict[str, Any],
    repo_owner: str = "ArchBWT",
    repo_name: str = "ArchBWT",
) -> str:
    """Render the Russian GitHub profile README.md for TalArc Poker Table."""
    move_seq = state["move_seq"]
    img_url = (
        f"https://raw.githubusercontent.com/{repo_owner}/{repo_name}/main/games/table.{move_seq}.svg"
    )
    actions = get_valid_actions(state)

    lines: list[str] = [
        "# ♠️ Покерный стол в корпе TalArc",
        "",
        (
            f"Все гости профиля играют одной командой (**Гости корпы**) против нашего **Крупье TalArc** "
            f"(блайнды `10/20`, стартовые стеки `1 000`). "
            f"Сейчас идёт **Матч #{state['match_id']} • Раздача #{state['hand_id']}** — выбирай ход в таблице ниже и жми Submit!"
        ),
        "",
        '<p align="center">',
        f'  <img src="{img_url}" width="840" alt="Покерный стол в корпе TalArc" />',
        "</p>",
        "",
    ]

    # Status callout
    if state["status"] == "match_over" and state.get("last_result"):
        res = state["last_result"]
        lines.append(
            f"> 🏆 **Матч #{state['match_id']} завершён!** {res['reason']} "
            f"(банк: `{res['amount']}`). Итоговые стеки — Гости корпы: `{state['player_stack']}`, Крупье TalArc: `{state['bot_stack']}`."
        )
    elif state["status"] == "hand_over" and state.get("last_result"):
        res = state["last_result"]
        lines.append(
            f"> 🎴 **Итог раздачи #{state['hand_id']}:** {res['reason']} "
            f"(банк: `{res['amount']}`). Стеки — Гости корпы: `{state['player_stack']}`, Крупье TalArc: `{state['bot_stack']}`."
        )
    else:
        bot_note = f" | 🤖 *{state['last_bot_action']}*" if state.get("last_bot_action") else ""
        lines.append(
            f"> ⛀⛁ **Твои карты:** {_fmt_cards(state['player_cards'])} | "
            f"**Борд:** {_fmt_cards(state['board'])} | "
            f"**Банк:** `{state['pot']}` | "
            f"**Стеки:** Вы `{state['player_stack']}` vs Крупье `{state['bot_stack']}`{bot_note}"
        )
    lines.append("")

    # Action choices table
    lines.extend(
        [
            "### ⛀⛁ Твой ход *(выбрасывай карты давай)*",
            "",
            "| Действие | Описание |",
            "| :--- | :--- |",
        ]
    )
    for act in actions:
        url = _issue_link(repo_owner, repo_name, act["issue_title"], act["description"])
        lines.append(f"| [**{act['label']}**]({url}) | {act['description']} |")
    lines.append("")

    # Current hand action log
    lines.extend(
        [
            "---",
            "",
            "<details open>",
            f"<summary><b>📋 Хроника раздачи #{state['hand_id']}</b></summary>",
            "",
            "| Время | Участник | Улица | Действие | Issue |",
            "| :---: | :--- | :---: | :--- | :---: |",
        ]
    )
    for entry in reversed(state.get("hand_log", [])):
        actor = entry["actor"]
        if entry["actor_type"] == "player":
            actor_cell = (
                f'<img src="https://github.com/{actor}.png?size=16" width="16" alt="" /> '
                f"**[{actor}](https://github.com/{actor})**"
            )
        elif entry["actor_type"] == "bot":
            actor_cell = "🤖 **Крупье TalArc**"
        else:
            actor_cell = f"🃏 *{actor}*"
        street_ru = STREET_RU.get(entry["street"], entry["street"])
        issue_cell = (
            f"[#{entry['issue_number']}](https://github.com/{repo_owner}/{repo_name}/issues/{entry['issue_number']})"
            if entry.get("issue_number")
            else "—"
        )
        lines.append(
            f"| {entry['time']} | {actor_cell} | `{street_ru}` | {entry['text']} | {issue_cell} |"
        )
    lines.extend(["", "</details>", ""])

    # Leaderboard
    lb = history.get("leaderboard", {})
    sorted_lb = sorted(
        lb.items(),
        key=lambda item: (item[1]["hands_won"], item[1]["chips_won"], item[1]["moves"]),
        reverse=True,
    )[:15]
    lines.extend(
        [
            "<details>",
            f"<summary><b>🏆 MVP TalArc ({len(lb)} игроков)</b></summary>",
            "",
        ]
    )
    if sorted_lb:
        lines.extend(
            [
                "| Место | Игрок | Ходов | Побед | Фишек |",
                "| :---: | :--- | :---: | :---: | :---: |",
            ]
        )
        for idx, (username, stats) in enumerate(sorted_lb, start=1):
            user_cell = (
                f'<img src="https://github.com/{username}.png?size=16" width="16" alt="" /> '
                f"**[{username}](https://github.com/{username})**"
            )
            lines.append(
                f"| {idx} | {user_cell} | {stats['moves']} | {stats['hands_won']} | {stats['chips_won']} |"
            )
    else:
        lines.append("*Пока никто не заходил за стол — сделай первый ход выше!*")
    lines.extend(["", "</details>", ""])

    # Recent Hands & Matches
    recent_hands = history.get("recent_hands", [])
    matches = history.get("matches", [])
    lines.extend(
        [
            "<details>",
            f"<summary><b>📜 Архив раздач и матчей ({len(recent_hands)} раздач, {len(matches)} матчей)</b></summary>",
            "",
        ]
    )
    if matches:
        lines.append("#### Завершённые матчи")
        for m in matches[:10]:
            who = "🏆 Гости корпы" if m["winner"] == "player" else "🤖 Крупье TalArc"
            lines.append(
                f"- **Матч #{m['match_id']}**: {who} победил за {m['hands_played']} раздач ({m['finished_at']})"
            )
        lines.append("")
    if recent_hands:
        lines.extend(
            [
                "#### Последние раздачи",
                "| Матч / Раздача | Победитель | Банк | Итог | Завершил |",
                "| :---: | :---: | :---: | :--- | :---: |",
            ]
        )
        for h in recent_hands[:15]:
            win_badge = (
                "👥 Гости"
                if h["winner"] == "player"
                else ("🤖 Крупье" if h["winner"] == "bot" else "🤝 Делёж")
            )
            by = f"[{h['finished_by']}](https://github.com/{h['finished_by']})" if h.get("finished_by") else "—"
            lines.append(
                f"| М#{h['match_id']} Р#{h['hand_id']} | {win_badge} | `{h['pot']}` | {h['reason']} | {by} |"
            )
    else:
        lines.append("*Завершённых раздач пока нет — текущая партия в самом разгаре.*")
    lines.extend(["", "</details>", ""])

    # Provably Fair verification
    lines.extend(
        [
            "<details>",
            "<summary><b>🔒 Проверка честности (Provably Fair)</b></summary>",
            "",
            "Карты крупье и оставшаяся колода зашифрованы в `games/state.json` ключом `POKER_SECRET` из GitHub Actions Secrets — подсмотреть их до вскрытия невозможно.",
            "",
            f"- **SHA-256 хэш раздачи #{state['hand_id']}:** `{state['fair_commit']}`",
        ]
    )
    if state.get("dealer_cards_revealed") and state.get("fair_salt_revealed"):
        revealed = ",".join(state["dealer_cards_revealed"])
        salt = state["fair_salt_revealed"]
        lines.extend(
            [
                f"- **Вскрытые карты крупье:** `{revealed}`",
                f"- **Раскрытая соль (salt):** `{salt}`",
                f"- **Проверить локально:** `printf '%s' '{revealed}|{salt}' | sha256sum`",
            ]
        )
    else:
        lines.append("- *Карты крупье и соль автоматически раскрываются, когда раздача доходит до шоудауна.*")
        for h in recent_hands:
            if h.get("dealer_cards") and h.get("fair_salt"):
                revealed = ",".join(h["dealer_cards"])
                lines.extend(
                    [
                        "",
                        f"**Последний шоудаун (М#{h['match_id']} Р#{h['hand_id']}):**",
                        f"- Хэш: `{h['fair_commit']}`",
                        f"- Карты: `{revealed}` | Соль: `{h['fair_salt']}`",
                        f"- Проверка: `printf '%s' '{revealed}|{h['fair_salt']}' | sha256sum`",
                    ]
                )
                break
    lines.extend(
        [
            "",
            "</details>",
            "",
            '<p align="center">',
            "  <b>꧁ঔৣ☬✞𝕿𝖆𝖑𝕬𝖗𝖈✞☬ঔৣ꧂</b>",
            "</p>",
            "",
        ]
    )

    return "\n".join(lines)
