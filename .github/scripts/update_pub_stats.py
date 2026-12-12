#!/usr/bin/env python3
"""Sync public pub.dev stats for nas_flutter_sdk and masked alt-account telemetry into Bento SVGs & index.html."""

from __future__ import annotations

import html as html_lib
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG_URL = "https://pub.dev/api/packages/nas_flutter_sdk"
SCORE_URL = "https://pub.dev/api/packages/nas_flutter_sdk/score"
HEADERS = {"User-Agent": "nas-profile-stats-updater/1.0"}


def fetch_json(url: str, retries: int = 3, delay: float = 1.5) -> dict:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as err:  # pragma: no cover - transient network errors
            last_err = err
            if attempt < retries:
                time.sleep(delay * attempt)
    raise RuntimeError(f"Failed to fetch {url} after {retries} attempts: {last_err}")


def replace_once(content: str, pattern: str, repl: str, label: str) -> str:
    updated, count = re.subn(pattern, repl, content, count=0)
    if count != 1:
        raise RuntimeError(f"Expected 1 match for {label}, got {count}")
    return updated


def parse_alt_stats(stats_svg_path: Path) -> dict[str, int]:
    """Parse Total Stars/Commits/PRs/Issues/Contributed to from github-profile-summary-cards SVG."""
    root = ET.parse(stats_svg_path).getroot()
    texts = [el for el in root.iter() if el.tag.endswith("text") and (el.text or "").strip()]

    labels = {}
    values = {}
    for el in texts:
        txt = (el.text or "").strip()
        x = el.attrib.get("x")
        y = el.attrib.get("y")
        if x == "21" and y:
            labels[y] = txt
        elif x == "130" and y:
            digits = re.sub(r"[^0-9]", "", txt)
            values[y] = int(digits) if digits else 0

    mapping = {
        "Total Stars:": "stars",
        "Total Commits:": "commits",
        "Total PRs:": "prs",
        "Total Issues:": "issues",
        "Contributed to:": "contrib",
    }
    result = {"stars": 0, "commits": 0, "prs": 0, "issues": 0, "contrib": 0}
    for y, label in labels.items():
        key = mapping.get(label)
        if key and y in values:
            result[key] = values[y]
    return result


def parse_alt_langs(langs_svg_path: Path) -> list[str]:
    """Parse top language names from github-profile-summary-cards repos-per-language SVG."""
    root = ET.parse(langs_svg_path).getroot()
    langs: list[str] = []
    for el in root.iter():
        if el.tag.endswith("text") and el.attrib.get("x") == "16.8":
            txt = (el.text or "").strip()
            if txt:
                langs.append(txt)
    return langs[:4]


def sync_alt_accounts(html_text: str) -> tuple[str, str]:
    alt1 = parse_alt_stats(ROOT / "assets" / "alt-1-stats.svg")
    alt2 = parse_alt_stats(ROOT / "assets" / "alt-2-stats.svg")
    alt1_langs = parse_alt_langs(ROOT / "assets" / "alt-1-langs.svg")
    alt2_langs = parse_alt_langs(ROOT / "assets" / "alt-2-langs.svg")

    alt1_langs_svg = html_lib.escape("  •  ".join(alt1_langs) or "—")
    alt2_langs_svg = html_lib.escape("  •  ".join(alt2_langs) or "—")
    alt1_langs_html = html_lib.escape(" • ".join(alt1_langs) or "—").replace("•", "&bull;")
    alt2_langs_html = html_lib.escape(" • ".join(alt2_langs) or "—").replace("•", "&bull;")

    tot_commits = alt1["commits"] + alt2["commits"]
    tot_stars = alt1["stars"] + alt2["stars"]
    tot_prs = alt1["prs"] + alt2["prs"]
    tot_issues = alt1["issues"] + alt2["issues"]

    # Update assets/multi-account-bento.svg
    ma_path = ROOT / "assets" / "multi-account-bento.svg"
    ma_svg = ma_path.read_text(encoding="utf-8")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt1-commits"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt1['commits']}\2", "ma alt1-commits")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt1-stars"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt1['stars']}\2", "ma alt1-stars")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt1-prs-issues"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt1['prs']} / {alt1['issues']}\2", "ma alt1-prs-issues")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt1-contrib"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt1['contrib']}\2", "ma alt1-contrib")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt1-langs"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt1_langs_svg}\2", "ma alt1-langs")

    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt2-commits"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt2['commits']}\2", "ma alt2-commits")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt2-stars"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt2['stars']}\2", "ma alt2-stars")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt2-prs-issues"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt2['prs']} / {alt2['issues']}\2", "ma alt2-prs-issues")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt2-contrib"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt2['contrib']}\2", "ma alt2-contrib")
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt2-langs"[^>]*>)[^<]*(</text>)', rf"\g<1>{alt2_langs_svg}\2", "ma alt2-langs")

    combined_svg = f"Combined Secondary Footprint: {tot_commits} Commits  •  {tot_stars} Stars  •  {tot_prs} PRs  •  {tot_issues} Issues"
    ma_svg = replace_once(ma_svg, r'(<text\b[^>]*\bid="alt-combined-summary"[^>]*>)[^<]*(</text>)', rf"\g<1>{combined_svg}\2", "ma alt-combined-summary")
    ma_path.write_text(ma_svg, encoding="utf-8")

    # Update index.html masked account Bento cards
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt1-commits"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt1['commits']}\2", "html html-alt1-commits")
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt1-stars"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt1['stars']}\2", "html html-alt1-stars")
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt1-prs-issues"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt1['prs']} / {alt1['issues']}\2", "html html-alt1-prs-issues")
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt1-contrib"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt1['contrib']}\2", "html html-alt1-contrib")
    html_text = replace_once(html_text, r'(<span\b[^>]*\bid="html-alt1-langs"[^>]*>)[^<]*(</span>)', rf"\g<1>{alt1_langs_html}\2", "html html-alt1-langs")

    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt2-commits"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt2['commits']}\2", "html html-alt2-commits")
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt2-stars"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt2['stars']}\2", "html html-alt2-stars")
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt2-prs-issues"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt2['prs']} / {alt2['issues']}\2", "html html-alt2-prs-issues")
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt2-contrib"[^>]*>)[^<]*(</div>)', rf"\g<1>{alt2['contrib']}\2", "html html-alt2-contrib")
    html_text = replace_once(html_text, r'(<span\b[^>]*\bid="html-alt2-langs"[^>]*>)[^<]*(</span>)', rf"\g<1>{alt2_langs_html}\2", "html html-alt2-langs")

    combined_html = f"Combined Secondary Footprint: {tot_commits} Commits &bull; {tot_stars} Stars &bull; {tot_prs} PRs &bull; {tot_issues} Issues &bull; Auto-Synced Nightly"
    html_text = replace_once(html_text, r'(<div\b[^>]*\bid="html-alt-combined"[^>]*>)[^<]*(</div>)', rf"\g<1>\n          {combined_html}\n        \2", "html html-alt-combined")

    summary = f"Synced masked accounts: {tot_commits} commits, {tot_stars} stars, {tot_prs} PRs, {tot_issues} issues."
    return html_text, summary


def main() -> None:
    pkg = fetch_json(PKG_URL)
    score = fetch_json(SCORE_URL)

    version = str(pkg["latest"]["version"]).strip()
    version_count = len(pkg.get("versions", []))
    granted = int(score["grantedPoints"])
    max_pts = int(score["maxPoints"])
    downloads_30d = int(score.get("downloadCount30Days") or 0)
    platforms = [
        tag for tag in score.get("tags", [])
        if isinstance(tag, str) and tag.startswith("platform:")
    ]
    platform_count = len(platforms) or 5

    downloads_fmt = f"{downloads_30d:,}+"
    bar_px = max(4, min(172, round(172 * granted / max_pts))) if max_pts > 0 else 0
    bar_pct = round((granted / max_pts) * 100, 2) if max_pts > 0 else 0
    bar_pct_str = f"{bar_pct:g}%"

    # 1. Update assets/nas-flutter-sdk-card.svg
    sdk_svg_path = ROOT / "assets" / "nas-flutter-sdk-card.svg"
    sdk_svg = sdk_svg_path.read_text(encoding="utf-8")
    sdk_svg = replace_once(sdk_svg, r'(<text\b[^>]*\bid="pub-version"[^>]*>)[^<]*(</text>)', rf"\g<1>v{version}\2", "sdk-svg pub-version")
    sdk_svg = replace_once(sdk_svg, r'(<text\b[^>]*\bid="pub-points-granted"[^>]*>)[^<]*(</text>)', rf"\g<1>{granted}\2", "sdk-svg pub-points-granted")
    sdk_svg = replace_once(sdk_svg, r'(<text\b[^>]*\bid="pub-points-max"[^>]*>)[^<]*(</text>)', rf"\g<1>/ {max_pts}\2", "sdk-svg pub-points-max")
    sdk_svg = replace_once(sdk_svg, r'(<rect\b[^>]*\bid="pub-points-bar"[^>]*\bwidth=")[^"]*(")', rf"\g<1>{bar_px}\2", "sdk-svg pub-points-bar")
    sdk_svg = replace_once(sdk_svg, r'(<text\b[^>]*\bid="pub-downloads-30d"[^>]*>)[^<]*(</text>)', rf"\g<1>{downloads_fmt}\2", "sdk-svg pub-downloads-30d")
    sdk_svg = replace_once(sdk_svg, r'(<text\b[^>]*\bid="pub-releases"[^>]*>)[^<]*(</text>)', rf"\g<1>{version_count} releases since Nov 2026\2", "sdk-svg pub-releases")
    sdk_svg = replace_once(sdk_svg, r'(<text\b[^>]*\bid="pub-platform-count"[^>]*>)[^<]*(</text>)', rf"\g<1>{platform_count} Targets\2", "sdk-svg pub-platform-count")
    sdk_svg_path.write_text(sdk_svg, encoding="utf-8")

    # 2. Update assets/hero-banner.svg
    hero_svg_path = ROOT / "assets" / "hero-banner.svg"
    hero_svg = hero_svg_path.read_text(encoding="utf-8")
    hero_svg = replace_once(hero_svg, r'(<text\b[^>]*\bid="hero-sdk-summary"[^>]*>)[^<]*(</text>)', rf"\g<1>nas_flutter_sdk ({granted}/{max_pts})\2", "hero-svg hero-sdk-summary")
    hero_svg_path.write_text(hero_svg, encoding="utf-8")

    # 3. Update index.html (pub.dev + masked account Bento cards)
    html_path = ROOT / "index.html"
    html = html_path.read_text(encoding="utf-8")
    html = replace_once(html, r'(<div\b[^>]*\bid="hero-pub-points"[^>]*>)[^<]*(</div>)', rf"\g<1>{granted} / {max_pts}\2", "html hero-pub-points")
    html = replace_once(html, r'(<div\b[^>]*\bid="hero-pub-downloads"[^>]*>)[^<]*(</div>)', rf"\g<1>{downloads_fmt}\2", "html hero-pub-downloads")
    html = replace_once(html, r'(<div\b[^>]*\bid="hero-pub-platforms"[^>]*>)[^<]*(</div>)', rf"\g<1>{platform_count} Platforms\2", "html hero-pub-platforms")
    html = replace_once(html, r'(\bid="sdk-version-pill"\s+data-sdk-version=")[^"]*(")', rf"\g<1>{version}\2", "html sdk-version-pill")
    html = replace_once(html, r'(<span\b[^>]*\bid="sdk-version-text"[^>]*>)[^<]*(</span>)', rf"\g<1>v{version} &bull; PUB.DEV\2", "html sdk-version-text")
    html = replace_once(html, r'(<span\b[^>]*\bid="sdk-points-granted"[^>]*>)[^<]*(</span>)', rf"\g<1>{granted}\2", "html sdk-points-granted")
    html = replace_once(html, r'(<span\b[^>]*\bid="sdk-points-max"[^>]*>)[^<]*(</span>)', rf"\g<1>/ {max_pts}\2", "html sdk-points-max")
    html = replace_once(html, r'(<div\b[^>]*\bid="sdk-points-bar"[^>]*\bstyle="width:)[^;"]*(;?")', rf"\g<1>{bar_pct_str}\2", "html sdk-points-bar")
    html = replace_once(html, r'(<div\b[^>]*\bid="sdk-downloads-30d"[^>]*>)[^<]*(</div>)', rf"\g<1>{downloads_fmt}\2", "html sdk-downloads-30d")
    html = replace_once(html, r'(<div\b[^>]*\bid="sdk-releases-sub"[^>]*>)[^<]*(</div>)', rf"\g<1>{version_count} releases since Nov 2026\2", "html sdk-releases-sub")
    html = replace_once(html, r'(<div\b[^>]*\bid="sdk-platform-count"[^>]*>)[^<]*(</div>)', rf"\g<1>{platform_count} Targets\2", "html sdk-platform-count")

    html, alt_summary = sync_alt_accounts(html)
    html_path.write_text(html, encoding="utf-8")

    print(
        f"Synced nas_flutter_sdk v{version}: {granted}/{max_pts} pts, "
        f"{downloads_fmt} downloads/30d, {version_count} releases, {platform_count} platforms."
    )
    print(alt_summary)


if __name__ == "__main__":
    main()
