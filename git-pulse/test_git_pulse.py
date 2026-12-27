import unittest
from datetime import date

from git_pulse import (
    FIELD_SEP,
    compute_longest_streak,
    compute_stats,
    parse_commits,
    render_bar,
)


class TestGitPulse(unittest.TestCase):
    def test_parse_commits_handles_special_chars(self) -> None:
        raw = "\n".join(
            [
                FIELD_SEP.join(["aaa111", "Alice", "2026-03-01T14:20:00+00:00", "feat(cli): add | pipe support"]),
                FIELD_SEP.join(["bbb222", "Bob", "2026-03-02T09:05:00Z", "fix: handle empty repos"]),
            ]
        )
        commits = parse_commits(raw)
        self.assertEqual(len(commits), 2)
        self.assertEqual(commits[0].subject, "feat(cli): add | pipe support")
        self.assertEqual(commits[1].author, "Bob")

    def test_longest_streak_ignores_duplicate_days(self) -> None:
        days = [
            date(2026, 3, 1),
            date(2026, 3, 1),
            date(2026, 3, 2),
            date(2026, 3, 3),
            date(2026, 3, 6),
        ]
        self.assertEqual(compute_longest_streak(days), 3)

    def test_compute_stats_metrics(self) -> None:
        raw = "\n".join(
            [
                FIELD_SEP.join(["1", "Alice", "2026-03-02T10:00:00+00:00", "feat: initial"]),
                FIELD_SEP.join(["2", "Alice", "2026-03-03T10:30:00+00:00", "fix: bug"]),
                FIELD_SEP.join(["3", "Bob", "2026-03-04T15:00:00+00:00", "update readme"]),
            ]
        )
        stats = compute_stats(parse_commits(raw))
        self.assertEqual(stats["total_commits"], 3)
        self.assertEqual(stats["unique_authors"], 2)
        self.assertEqual(stats["longest_streak_days"], 3)
        self.assertEqual(stats["busiest_hour"], {"hour": 10, "commits": 2})
        self.assertEqual(stats["conventional_pct"], 66.7)
        self.assertEqual(stats["top_authors"][0]["name"], "Alice")

    def test_compute_stats_empty(self) -> None:
        stats = compute_stats([])
        self.assertEqual(stats["total_commits"], 0)
        self.assertEqual(stats["top_authors"], [])

    def test_render_bar(self) -> None:
        self.assertEqual(render_bar(0, 10), "")
        self.assertEqual(len(render_bar(5, 10, width=20)), 10)


if __name__ == "__main__":
    unittest.main()