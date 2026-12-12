#!/usr/bin/env python3
"""Sync public pub.dev stats for nas_flutter_sdk into Bento SVGs and index.html."""

from __future__ import annotations

import json
import re
import time
import urllib.request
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

    # 3. Update index.html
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
    html_path.write_text(html, encoding="utf-8")

    print(
        f"Synced nas_flutter_sdk v{version}: {granted}/{max_pts} pts, "
        f"{downloads_fmt} downloads/30d, {version_count} releases, {platform_count} platforms."
    )


if __name__ == "__main__":
    main()
