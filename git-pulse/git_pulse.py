from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

FIELD_SEP = "\x1f"
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CONVENTIONAL_RE = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([^)]+\))?!?: "
)


@dataclass(frozen=True)
class Commit:
    sha: str
    author: str
    timestamp: datetime
    subject: str


def parse_iso_datetime(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def fetch_git_log(repo_path: Path, since: str | None = None, limit: int | None = None) -> str:
    cmd = [
        "git",
        "-C",
        str(repo_path),
        "log",
        f"--format=%H%x1f%an%x1f%aI%x1f%s",
    ]
    if since:
        cmd.append(f"--since={since}")
    if limit is not None:
        cmd.extend(["-n", str(limit)])

    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        err = result.stderr.strip() or "Failed to read git history."
        raise RuntimeError(err)
    return result.stdout


def parse_commits(raw_log: str) -> list[Commit]:
    commits: list[Commit] = []
    for line in raw_log.splitlines():
        if not line.strip():
            continue
        parts = line.split(FIELD_SEP, 3)
        if len(parts) != 4:
            continue
        sha, author, iso_ts, subject = parts
        commits.append(
            Commit(
                sha=sha,
                author=author,
                timestamp=parse_iso_datetime(iso_ts),
                subject=subject,
            )
        )
    return commits


def compute_longest_streak(dates: list[date]) -> int:
    if not dates:
        return 0
    unique_days = sorted(set(dates))
    longest = current = 1
    for prev, curr in zip(unique_days, unique_days[1:]):
        if (curr - prev).days == 1:
            current += 1
            longest = max(longest, current)
        else:
            current = 1
    return longest


def compute_stats(commits: list[Commit], top_n: int = 5) -> dict[str, Any]:
    if not commits:
        return {
            "total_commits": 0,
            "unique_authors": 0,
            "first_commit_date": None,
            "latest_commit_date": None,
            "longest_streak_days": 0,
            "busiest_hour": None,
            "conventional_pct": 0.0,
            "avg_subject_length": 0.0,
            "by_weekday": {day: 0 for day in DAYS},
            "top_authors": [],
        }

    authors = Counter(c.author for c in commits)
    weekdays = Counter(DAYS[c.timestamp.weekday()] for c in commits)
    hours = Counter(c.timestamp.hour for c in commits)
    commit_dates = [c.timestamp.date() for c in commits]

    conventional_hits = sum(1 for c in commits if CONVENTIONAL_RE.match(c.subject))
    avg_len = sum(len(c.subject) for c in commits) / len(commits)
    busiest_hour, busiest_hour_count = hours.most_common(1)[0]

    return {
        "total_commits": len(commits),
        "unique_authors": len(authors),
        "first_commit_date": min(commit_dates).isoformat(),
        "latest_commit_date": max(commit_dates).isoformat(),
        "longest_streak_days": compute_longest_streak(commit_dates),
        "busiest_hour": {"hour": busiest_hour, "commits": busiest_hour_count},
        "conventional_pct": round((conventional_hits / len(commits)) * 100, 1),
        "avg_subject_length": round(avg_len, 1),
        "by_weekday": {day: weekdays.get(day, 0) for day in DAYS},
        "top_authors": [
            {
                "name": name,
                "commits": count,
                "pct": round((count / len(commits)) * 100, 1),
            }
            for name, count in authors.most_common(top_n)
        ],
    }


def render_bar(value: int, maximum: int, width: int = 24) -> str:
    if maximum <= 0 or value <= 0:
        return ""
    filled = max(1, round((value / maximum) * width))
    return "█" * filled


def format_report(stats: dict[str, Any], repo_name: str) -> str:
    if stats["total_commits"] == 0:
        return f"git-pulse :: {repo_name}\nNo commits matched the current filter."

    busiest = stats["busiest_hour"]
    lines = [
        f"git-pulse :: {repo_name}",
        "=" * 52,
        f"Commits:             {stats['total_commits']}",
        f"Contributors:        {stats['unique_authors']}",
        f"Date range:          {stats['first_commit_date']} -> {stats['latest_commit_date']}",
        f"Longest streak:      {stats['longest_streak_days']} day(s)",
        f"Busiest hour:        {busiest['hour']:02d}:00 ({busiest['commits']} commits)",
        f"Conventional msgs:   {stats['conventional_pct']}%",
        f"Avg subject length:  {stats['avg_subject_length']} chars",
        "",
        "Activity by Day",
        "-" * 52,
    ]

    max_day = max(stats["by_weekday"].values(), default=0)
    for day in DAYS:
        count = stats["by_weekday"][day]
        bar = render_bar(count, max_day)
        lines.append(f"  {day} | {bar:<24} {count}")

    lines.extend(["", "Top Contributors", "-" * 52])
    max_author = max((a["commits"] for a in stats["top_authors"]), default=0)
    for author in stats["top_authors"]:
        bar = render_bar(author["commits"], max_author, width=16)
        name = author["name"][:20]
        lines.append(
            f"  {name:<20} | {bar:<16} {author['commits']} ({author['pct']}%)"
        )

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="git-pulse",
        description="Zero-dependency Git repository activity and health summary.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to the Git repository (default: current directory).",
    )
    parser.add_argument(
        "--since",
        help='Only include commits after a date/relative time (e.g., "30 days ago").',
    )
    parser.add_argument(
        "-n",
        "--limit",
        type=int,
        help="Maximum number of recent commits to analyze.",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=5,
        help="Number of top contributors to display (default: 5).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_path = Path(args.path).resolve()

    try:
        raw_log = fetch_git_log(repo_path, since=args.since, limit=args.limit)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    commits = parse_commits(raw_log)
    stats = compute_stats(commits, top_n=args.top)

    if args.json:
        print(json.dumps(stats, indent=2))
    else:
        print(format_report(stats, repo_path.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())