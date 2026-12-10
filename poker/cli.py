"""CLI entrypoint for initializing and updating the GitHub Profile Poker repo."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from poker.engine import apply_issue_command, new_match
from poker.render_readme import render_readme
from poker.render_svg import render_table_svg


def _load_secret(secret_file: str | None) -> str:
    if secret_file:
        return Path(secret_file).read_text(encoding="utf-8").strip()
    secret = os.environ.get("POKER_SECRET", "").strip()
    if not secret:
        raise RuntimeError("POKER_SECRET environment variable or --secret-file is required")
    return secret


def _write_artifacts(
    root: Path,
    state: dict[str, Any],
    history: dict[str, Any],
    repo_owner: str,
    repo_name: str,
) -> None:
    games_dir = root / "games"
    games_dir.mkdir(parents=True, exist_ok=True)

    # Remove stale table.*.svg files before writing the current one
    for old_svg in games_dir.glob("table.*.svg"):
        old_svg.unlink()

    svg_path = games_dir / f"table.{state['move_seq']}.svg"
    svg_path.write_text(render_table_svg(state), encoding="utf-8")

    (games_dir / "state.json").write_text(
        json.dumps(state, indent=2) + "\n",
        encoding="utf-8",
    )
    (games_dir / "history.json").write_text(
        json.dumps(history, indent=2) + "\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text(
        render_readme(state, history, repo_owner=repo_owner, repo_name=repo_name),
        encoding="utf-8",
    )


def _write_github_output(changed: bool, state_reason: str, comment: str) -> None:
    output_file = os.environ.get("GITHUB_OUTPUT")
    if not output_file:
        return
    delimiter = "POKER_EOF_9F3A7C"
    with open(output_file, "a", encoding="utf-8") as fh:
        fh.write(f"changed={'true' if changed else 'false'}\n")
        fh.write(f"state_reason={state_reason}\n")
        fh.write(f"comment<<{delimiter}\n{comment}\n{delimiter}\n")


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    secret = _load_secret(args.secret_file)
    state, history = new_match(secret=secret)
    _write_artifacts(root, state, history, args.owner, args.repo)
    print(f"Initialized Match #{state['match_id']} Hand #{state['hand_id']} (move_seq={state['move_seq']})")
    return 0


def cmd_play(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    secret = _load_secret(args.secret_file)

    issue_title = os.environ.get("ISSUE_TITLE", args.title or "")
    issue_number = int(os.environ.get("ISSUE_NUMBER", args.issue_number or "0"))
    issue_author = os.environ.get("ISSUE_AUTHOR", args.author or "visitor")
    repo_owner = os.environ.get("REPO_OWNER", args.owner)
    repo_name = os.environ.get("REPO_NAME", args.repo)

    state = json.loads((root / "games" / "state.json").read_text(encoding="utf-8"))
    history = json.loads((root / "games" / "history.json").read_text(encoding="utf-8"))

    new_state, new_history, changed, comment, state_reason = apply_issue_command(
        state=state,
        history=history,
        secret=secret,
        issue_title=issue_title,
        author=issue_author,
        issue_number=issue_number,
    )

    if changed:
        _write_artifacts(root, new_state, new_history, repo_owner, repo_name)

    _write_github_output(changed=changed, state_reason=state_reason, comment=comment)
    print(f"changed={changed} state_reason={state_reason} comment={comment}")
    return 0


def cmd_rerender(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    state = json.loads((root / "games" / "state.json").read_text(encoding="utf-8"))
    history = json.loads((root / "games" / "history.json").read_text(encoding="utf-8"))
    if args.bump:
        state["move_seq"] += 1
    _write_artifacts(root, state, history, args.owner, args.repo)
    print(f"Rerendered Match #{state['match_id']} Hand #{state['hand_id']} (move_seq={state['move_seq']})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="GitHub Profile Poker CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize Match #1 Hand #1")
    p_init.add_argument("--root", default=".", help="Repository root path")
    p_init.add_argument("--secret-file", default=None, help="Path to secret file")
    p_init.add_argument("--owner", default="ArchBWT", help="GitHub repo owner")
    p_init.add_argument("--repo", default="ArchBWT", help="GitHub repo name")
    p_init.set_defaults(func=cmd_init)

    p_play = sub.add_parser("play", help="Apply an issue move to the poker table")
    p_play.add_argument("--root", default=".", help="Repository root path")
    p_play.add_argument("--secret-file", default=None, help="Path to secret file")
    p_play.add_argument("--owner", default="ArchBWT", help="GitHub repo owner")
    p_play.add_argument("--repo", default="ArchBWT", help="GitHub repo name")
    p_play.add_argument("--title", default=None, help="Override ISSUE_TITLE")
    p_play.add_argument("--issue-number", default=None, help="Override ISSUE_NUMBER")
    p_play.add_argument("--author", default=None, help="Override ISSUE_AUTHOR")
    p_play.set_defaults(func=cmd_play)

    p_rerender = sub.add_parser("rerender", help="Re-render table SVG and README from current state")
    p_rerender.add_argument("--root", default=".", help="Repository root path")
    p_rerender.add_argument("--owner", default="ArchBWT", help="GitHub repo owner")
    p_rerender.add_argument("--repo", default="ArchBWT", help="GitHub repo name")
    p_rerender.add_argument("--bump", action="store_true", help="Increment move_seq to bust GitHub Camo cache")
    p_rerender.set_defaults(func=cmd_rerender)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
