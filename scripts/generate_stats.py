#!/usr/bin/env python3
"""Generate minimalist Mythos-themed GitHub contribution & stats SVGs.

Uses only the Python standard library. Reads `GH_STATS_TOKEN` (or `GITHUB_TOKEN`)
from the environment — never hardcode secrets.
With a fine-grained/classic PAT that has `read:user` + `repo` scope, GitHub's
GraphQL `contributionsCollection` returns both public and private contributions.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "MrTobar04")
GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 5, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
            }
          }
        }
      }
    }
  }
}
"""

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0B1B2B",
        "surface": "#13293D",
        "border": "#1E3A52",
        "text_primary": "#F8F7F4",
        "text_secondary": "#A3B1BF",
        "accent": "#D4AF6A",
        "track": "#1E3A52",
        "bar_muted": "#5B9CE6",
    },
    "light": {
        "bg": "#FFFFFF",
        "surface": "#F8F7F4",
        "border": "#E6E3DC",
        "text_primary": "#0B1B2B",
        "text_secondary": "#5C6773",
        "accent": "#B88E44",
        "accent_text": "#9E7630",
        "track": "#E6E3DC",
        "bar_muted": "#1D5B9B",
    },
}


def fetch_github_stats(token: str, login: str) -> dict[str, Any]:
    payload = json.dumps({"query": QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        GITHUB_GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "MrTobar04-profile-stats",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")
    return data["data"]["user"]


def compute_metrics(user: dict[str, Any]) -> dict[str, Any]:
    contrib = user["contributionsCollection"]
    total_contrib = int(contrib["contributionCalendar"]["totalContributions"])
    private_contrib = int(contrib["restrictedContributionsCount"])
    public_contrib = max(0, total_contrib - private_contrib)
    commits = int(contrib["totalCommitContributions"])
    prs = int(contrib["totalPullRequestContributions"])
    issues = int(contrib["totalIssueContributions"])

    repos = user["repositories"]
    repo_count = int(repos["totalCount"])
    stars = sum(int(node["stargazerCount"]) for node in repos["nodes"] if node)

    lang_sizes: dict[str, int] = {}
    for node in repos["nodes"]:
        if not node:
            continue
        for edge in node["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_sizes[name] = lang_sizes.get(name, 0) + int(edge["size"])

    total_bytes = sum(lang_sizes.values()) or 1
    top_langs = sorted(lang_sizes.items(), key=lambda kv: kv[1], reverse=True)[:4]
    lang_list = [
        (name, round((size / total_bytes) * 100, 1)) for name, size in top_langs
    ]

    return {
        "total_contributions": total_contrib,
        "public_contributions": public_contrib,
        "private_contributions": private_contrib,
        "commits": commits,
        "prs": prs,
        "issues": issues,
        "repos": repo_count,
        "stars": stars,
        "top_langs": lang_list,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d UTC"),
    }


def render_svg(metrics: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    accent_text = t.get("accent_text", t["accent"])
    total = metrics["total_contributions"]
    pub = metrics["public_contributions"]
    priv = metrics["private_contributions"]
    pub_pct = (pub / total * 100) if total > 0 else 0
    bar_width = 330
    pub_w = max(0, min(bar_width, round(bar_width * pub_pct / 100)))

    lang_rows = []
    for idx, (lang, pct) in enumerate(metrics["top_langs"]):
        y = 92 + idx * 34
        fill = t["accent"] if idx == 0 else t["bar_muted"]
        w = max(4, round(240 * min(pct, 100) / 100))
        lang_rows.append(
            f'  <text x="452" y="{y}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, \'Segoe UI\', sans-serif" font-size="13" fill="{t["text_primary"]}">{lang}</text>\n'
            f'  <text x="796" y="{y}" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" fill="{t["text_secondary"]}">{pct:.1f}%</text>\n'
            f'  <rect x="452" y="{y + 8}" width="344" height="6" rx="3" fill="{t["track"]}"/>\n'
            f'  <rect x="452" y="{y + 8}" width="{round(w * 344 / 240)}" height="6" rx="3" fill="{fill}"/>'
        )
    langs_svg = "\n".join(lang_rows)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="252" viewBox="0 0 840 252" fill="none" role="img" aria-label="GitHub Stats — {GITHUB_USERNAME}">
  <rect width="840" height="252" rx="12" fill="{t['bg']}"/>
  <rect x="0.5" y="0.5" width="839" height="251" rx="11.5" stroke="{t['border']}"/>

  <!-- Left panel: Contributions -->
  <text x="44" y="42" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" letter-spacing="0.08em" fill="{accent_text}">CONTRIBUTIONS (LAST 12M)</text>
  <text x="44" y="88" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="40" font-weight="600" fill="{t['text_primary']}">{total:,}</text>
  <text x="44" y="114" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="13" fill="{t['text_secondary']}">Public {pub:,}  ·  Private {priv:,}</text>

  <rect x="44" y="128" width="{bar_width}" height="8" rx="4" fill="{t['track']}"/>
  <rect x="44" y="128" width="{pub_w}" height="8" rx="4" fill="{t['accent']}"/>

  <!-- Secondary metrics -->
  <rect x="44" y="156" width="102" height="60" rx="8" fill="{t['surface']}" stroke="{t['border']}"/>
  <text x="60" y="182" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="20" font-weight="600" fill="{t['text_primary']}">{metrics['commits']:,}</text>
  <text x="60" y="202" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="11" fill="{t['text_secondary']}">Commits</text>

  <rect x="158" y="156" width="102" height="60" rx="8" fill="{t['surface']}" stroke="{t['border']}"/>
  <text x="174" y="182" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="20" font-weight="600" fill="{t['text_primary']}">{metrics['prs']:,}</text>
  <text x="174" y="202" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="11" fill="{t['text_secondary']}">Pull Requests</text>

  <rect x="272" y="156" width="102" height="60" rx="8" fill="{t['surface']}" stroke="{t['border']}"/>
  <text x="288" y="182" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="20" font-weight="600" fill="{t['text_primary']}">{metrics['repos']:,}</text>
  <text x="288" y="202" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="11" fill="{t['text_secondary']}">Repos</text>

  <!-- Vertical divider -->
  <line x1="416" y1="36" x2="416" y2="216" stroke="{t['border']}" stroke-width="1"/>

  <!-- Right panel: Languages -->
  <text x="452" y="42" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11" letter-spacing="0.08em" fill="{accent_text}">TOP LANGUAGES</text>
{langs_svg}

  <text x="796" y="232" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10" fill="{t['text_secondary']}">Updated {metrics['updated_at']}</text>
</svg>
"""


def main() -> int:
    token = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Error: set GH_STATS_TOKEN or GITHUB_TOKEN environment variable.", file=sys.stderr)
        return 1

    try:
        user = fetch_github_stats(token, GITHUB_USERNAME)
    except urllib.error.HTTPError as exc:
        print(f"HTTP error {exc.code}: {exc.reason}", file=sys.stderr)
        return 1

    metrics = compute_metrics(user)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        out_path = ASSETS_DIR / f"stats-{theme}.svg"
        out_path.write_text(render_svg(metrics, theme), encoding="utf-8")
        print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
