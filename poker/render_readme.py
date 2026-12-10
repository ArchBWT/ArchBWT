"""README.md renderer for interactive GitHub Profile Texas Hold'em Poker."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from poker.engine import get_valid_actions

SUIT_EMOJI = {"s": "♠", "h": "♥", "d": "♦", "c": "♣"}


def _fmt_card(card: str) -> str:
    rank = "10" if card[0] == "T" else card[0]
    return f"`{rank}{SUIT_EMOJI[card[1]]}`"


def _fmt_cards(cards: list[str]) -> str:
    return " ".join(_fmt_card(c) for c in cards) if cards else "—"


def _issue_link(repo_owner: str, repo_name: str, issue_title: str, description: str) -> str:
    body = (
        "Just click **Create** (or **Submit new issue**) — no need to edit anything!\n\n"
        f"> Action: `{issue_title}` ({description})\n"
        "> Your move will update the table in ~15–30 seconds."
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
    """Render the full GitHub profile README.md."""
    move_seq = state["move_seq"]
    img_url = (
        f"https://raw.githubusercontent.com/{repo_owner}/{repo_name}/main/games/table.{move_seq}.svg"
    )
    actions = get_valid_actions(state)

    lines: list[str] = [
        "# 🃏 GitHub Profile Poker — Texas Hold'em vs Dealer Bot",
        "",
        (
            f"Welcome to my profile! Visitors team up as **Challengers** against an AI **Dealer Bot** "
            f"in **No-Limit Texas Hold'em** (Blinds `10/20`, starting stacks `1,000`). "
            f"**Match #{state['match_id']} • Hand #{state['hand_id']}** is live — click any action below to play!"
        ),
        "",
        '<p align="center">',
        f'  <img src="{img_url}" width="840" alt="Texas Hold\'em Poker Table" />',
        "</p>",
        "",
    ]

    # Status callout
    if state["status"] == "match_over" and state.get("last_result"):
        res = state["last_result"]
        lines.append(
            f"> 🏆 **Match #{state['match_id']} Complete!** {res['reason']} "
            f"(Pot: `{res['amount']}`). Final stacks — Challengers: `{state['player_stack']}`, Dealer Bot: `{state['bot_stack']}`."
        )
    elif state["status"] == "hand_over" and state.get("last_result"):
        res = state["last_result"]
        lines.append(
            f"> 🎴 **Hand #{state['hand_id']} Result:** {res['reason']} "
            f"(Pot: `{res['amount']}`). Stacks — Challengers: `{state['player_stack']}`, Dealer Bot: `{state['bot_stack']}`."
        )
    else:
        bot_note = f" | 🤖 *{state['last_bot_action']}*" if state.get("last_bot_action") else ""
        lines.append(
            f"> 🎯 **Your Cards:** {_fmt_cards(state['player_cards'])} | "
            f"**Board:** {_fmt_cards(state['board'])} | "
            f"**Pot:** `{state['pot']}` | "
            f"**Stacks:** You `{state['player_stack']}` vs Bot `{state['bot_stack']}`{bot_note}"
        )
    lines.append("")

    # Action choices table
    lines.extend(
        [
            "### 🎮 Make Your Move *(click a choice, then hit Submit Issue)*",
            "",
            "| Action | Details |",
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
            f"<details open>",
            f"<summary><b>📋 Hand #{state['hand_id']} Action Log</b></summary>",
            "",
            "| Time | Actor | Street | Action | Issue |",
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
            actor_cell = "🤖 **Dealer Bot**"
        else:
            actor_cell = f"🃏 *{actor}*"
        issue_cell = (
            f"[#{entry['issue_number']}](https://github.com/{repo_owner}/{repo_name}/issues/{entry['issue_number']})"
            if entry.get("issue_number")
            else "—"
        )
        lines.append(
            f"| {entry['time']} | {actor_cell} | `{entry['street']}` | {entry['text']} | {issue_cell} |"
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
            f"<summary><b>🏆 Challenger Leaderboard ({len(lb)} players)</b></summary>",
            "",
        ]
    )
    if sorted_lb:
        lines.extend(
            [
                "| Rank | Player | Moves | Hands Won | Chips Won |",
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
        lines.append("*No player moves recorded yet — make the first move above!*")
    lines.extend(["", "</details>", ""])

    # Recent Hands & Matches
    recent_hands = history.get("recent_hands", [])
    matches = history.get("matches", [])
    lines.extend(
        [
            "<details>",
            f"<summary><b>📜 Recent Hands &amp; Match History ({len(recent_hands)} hands, {len(matches)} finished matches)</b></summary>",
            "",
        ]
    )
    if matches:
        lines.append("#### Completed Matches")
        for m in matches[:10]:
            who = "🏆 Challengers" if m["winner"] == "player" else "🤖 Dealer Bot"
            lines.append(
                f"- **Match #{m['match_id']}**: {who} won in {m['hands_played']} hands ({m['finished_at']})"
            )
        lines.append("")
    if recent_hands:
        lines.extend(
            [
                "#### Recent Hands",
                "| Match / Hand | Winner | Pot | Outcome | Finished By |",
                "| :---: | :---: | :---: | :--- | :---: |",
            ]
        )
        for h in recent_hands[:15]:
            win_badge = "👥 Challengers" if h["winner"] == "player" else ("🤖 Bot" if h["winner"] == "bot" else "🤝 Split")
            by = f"[{h['finished_by']}](https://github.com/{h['finished_by']})" if h.get("finished_by") else "—"
            lines.append(
                f"| M#{h['match_id']} H#{h['hand_id']} | {win_badge} | `{h['pot']}` | {h['reason']} | {by} |"
            )
    else:
        lines.append("*No completed hands yet.*")
    lines.extend(["", "</details>", ""])

    # Provably Fair verification
    lines.extend(
        [
            "<details>",
            "<summary><b>🔒 Provably Fair Verification</b></summary>",
            "",
            "Dealer Bot's hole cards and the undealt deck are encrypted in `games/state.json` using `POKER_SECRET` in GitHub Actions Secrets, so nobody can peek mid-hand.",
            "",
            f"- **Current Hand #{state['hand_id']} SHA-256 Commit:** `{state['fair_commit']}`",
        ]
    )
    if state.get("dealer_cards_revealed") and state.get("fair_salt_revealed"):
        revealed = ",".join(state["dealer_cards_revealed"])
        salt = state["fair_salt_revealed"]
        lines.extend(
            [
                f"- **Revealed Dealer Cards:** `{revealed}`",
                f"- **Revealed Salt:** `{salt}`",
                f"- **Verify locally:** `printf '%s' '{revealed}|{salt}' | sha256sum`",
            ]
        )
    else:
        lines.append("- *Dealer cards and salt are revealed automatically whenever a hand reaches Showdown.*")
        # Also show last showdown reveal if available in recent_hands
        for h in recent_hands:
            if h.get("dealer_cards") and h.get("fair_salt"):
                revealed = ",".join(h["dealer_cards"])
                lines.extend(
                    [
                        "",
                        f"**Last Showdown (M#{h['match_id']} H#{h['hand_id']}):**",
                        f"- Commit: `{h['fair_commit']}`",
                        f"- Cards: `{revealed}` | Salt: `{h['fair_salt']}`",
                        f"- Verify: `printf '%s' '{revealed}|{h['fair_salt']}' | sha256sum`",
                    ]
                )
                break
    lines.extend(["", "</details>", ""])

    return "\n".join(lines)
