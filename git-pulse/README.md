# git-pulse

A zero-dependency Python CLI tool that summarizes any Git repository's commit activity, streaks, busiest hours, contributors, and Conventional Commit adoption directly in your terminal.

## Features

- **Zero dependencies** — uses only the Python 3.9+ standard library and `git`.
- **Visual breakdown** — weekday activity bar chart and top contributor bars.
- **Commit insights** — longest commit streak, peak coding hour, and Conventional Commit percentage.
- **Script-friendly** — pass `--json` to pipe stats into `jq` or CI jobs.

## Installation

```bash
git clone [https://github.com/YOUR_USERNAME/git-pulse.git](https://github.com/YOUR_USERNAME/git-pulse.git)
cd git-pulse
pip install -e .