from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://www.chinacenter.at"
PAGE_MAP = {
    f"{BASE_URL}/": "index.html",
    f"{BASE_URL}/?page_id=852": "chinesisch-kurse.html",
    f"{BASE_URL}/?page_id=854": "spezielle-angebote.html",
    f"{BASE_URL}/?page_id=856": "ueber-uns.html",
    f"{BASE_URL}/?page_id=860": "kontakt.html",
    f"{BASE_URL}/?page_id=881": "galerie.html",
}
SKIP_PREFIXES = (
    f"{BASE_URL}/wp-admin/",
    f"{BASE_URL}/?feed=",
    f"{BASE_URL}/xmlrpc.php",
    f"{BASE_URL}/index.php?rest_route=",
)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)
MIRROR_CSS = '<link rel="stylesheet" href="/assets/mirror.css" media="all" />'
MIRROR_JS = '<script src="/assets/mirror.js" defer></script>'


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme:
        url = urljoin(BASE_URL + "/", url)
        parsed = urlparse(url)
    if parsed.netloc and parsed.netloc not in {"www.chinacenter.at", "chinacenter.at"}:
        return ""
    path = parsed.path or "/"
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{BASE_URL}{path}{query}"


def is_page_url(url: str) -> bool:
    return normalize_url(url) in PAGE_MAP


def should_skip(url: str) -> bool:
    normalized = normalize_url(url)
    if not normalized:
        return True
    parsed = urlparse(normalized)
    if parsed.path.endswith("/") and parsed.path != "/":
        return True
    return any(normalized.startswith(prefix) for prefix in SKIP_PREFIXES)


def local_asset_path(url: str, output_dir: Path) -> Path:
    parsed = urlparse(normalize_url(url))
    path = parsed.path or "/"
    if path.endswith("/"):
        path = f"{path}index.html"
    return output_dir / path.lstrip("/")


def css_urls(text: str, source_url: str) -> set[str]:
    found: set[str] = set()
    for match in re.findall(r"url\(([^)]+)\)", text, flags=re.I):
        candidate = match.strip(" '\"")
        if not candidate or candidate.startswith("data:"):
            continue
        found.add(normalize_url(urljoin(source_url, candidate)))
    for match in re.findall(r"@import\s+(?:url\()?['\"]?([^'\"\)]+)", text, flags=re.I):
        if not match or match.startswith("data:"):
            continue
        found.add(normalize_url(urljoin(source_url, match)))
    return {x for x in found if x}


def html_urls(html: str, source_url: str) -> set[str]:
    soup = BeautifulSoup(html, "html.parser")
    found: set[str] = set()

    attr_names = ("href", "src", "poster", "data-src")
    for tag in soup.find_all(True):
        for attr in attr_names:
            value = tag.get(attr)
            if not value:
                continue
            normalized = normalize_url(urljoin(source_url, value))
            if normalized:
                found.add(normalized)

        srcset = tag.get("srcset")
        if srcset:
            for item in srcset.split(","):
                part = item.strip().split(" ")[0]
                normalized = normalize_url(urljoin(source_url, part))
                if normalized:
                    found.add(normalized)

        style = tag.get("style")
        if style:
            found.update(css_urls(style, source_url))

    for style_tag in soup.find_all("style"):
        found.update(css_urls(style_tag.get_text("\n"), source_url))

    for match in re.findall(r"https?://(?:www\.)?chinacenter\.at[^\"'\s<>()]+", html, flags=re.I):
        normalized = normalize_url(match)
        if normalized:
            found.add(normalized)

    return found


def rewrite_html(html: str) -> str:
    replacements = {
        f"{BASE_URL}/?page_id=852": "/chinesisch-kurse.html",
        f"{BASE_URL}/?page_id=854": "/spezielle-angebote.html",
        f"{BASE_URL}/?page_id=856": "/ueber-uns.html",
        f"{BASE_URL}/?page_id=860": "/kontakt.html",
        f"{BASE_URL}/?page_id=881": "/galerie.html",
        "/?page_id=852": "/chinesisch-kurse.html",
        "/?page_id=854": "/spezielle-angebote.html",
        "/?page_id=856": "/ueber-uns.html",
        "/?page_id=860": "/kontakt.html",
        "/?page_id=881": "/galerie.html",
        f"{BASE_URL}/": "/",
        "https://chinacenter.at/": "/",
        "http://www.chinacenter.at/": "/",
        "http://chinacenter.at/": "/",
    }
    for old, new in replacements.items():
        html = html.replace(old, new)
    if MIRROR_CSS not in html and "</head>" in html:
        html = html.replace("</head>", f"    {MIRROR_CSS}\n</head>", 1)
    if MIRROR_JS not in html and "</body>" in html:
        html = html.replace("</body>", f"    {MIRROR_JS}\n</body>", 1)
    return html


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def download_binary(session: requests.Session, url: str, output_dir: Path) -> Path:
    target = local_asset_path(url, output_dir)
    if target.exists():
        return target

    response = session.get(url, timeout=60)
    response.raise_for_status()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(response.content)
    return target


def mirror_site(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    asset_queue: set[str] = set()
    seen_assets: set[str] = set()

    for page_url, filename in PAGE_MAP.items():
        response = session.get(page_url, timeout=60)
        response.raise_for_status()
        html = response.text
        write_text(output_dir / filename, rewrite_html(html))
        asset_queue.update(
            {
                url
                for url in html_urls(html, page_url)
                if url and not should_skip(url) and not is_page_url(url)
            }
        )

    while asset_queue:
        url = asset_queue.pop()
        normalized = normalize_url(url)
        if not normalized or normalized in seen_assets or is_page_url(normalized) or should_skip(normalized):
            continue
        seen_assets.add(normalized)

        target = download_binary(session, normalized, output_dir)
        if target.suffix.lower() == ".css":
            css_text = target.read_text(encoding="utf-8", errors="ignore")
            asset_queue.update(
                {
                    url
                    for url in css_urls(css_text, normalized)
                    if url and not should_skip(url) and not is_page_url(url)
                }
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mirror the public China Center site into static files.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Directory where the mirrored site should be written.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    mirror_site(args.output)


if __name__ == "__main__":
    main()
