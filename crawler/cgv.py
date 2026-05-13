"""CGV 현재 상영작 크롤러.

CGV(www.cgv.co.kr)는 별도의 공개 JSON API를 제공하지 않으며 Cloudflare로
보호되어 있어 일부 해외 IP에서 접근이 차단된다. 본 모듈은 다음 두 단계로
동작한다.

1. PC 사이트의 영화 목록 페이지 HTML(`/movies/?lt=1&ft=0`)을 BeautifulSoup
   으로 파싱하여 포스터, 제목, 예매율, 개봉일을 추출한다.
2. Cloudflare 차단(국가 차단, 챌린지 등)으로 본문을 받지 못한 경우에는
   빈 리스트를 반환하여 전체 파이프라인이 중단되지 않도록 한다.

GitHub Actions Runner 환경(미국 IP)에서도 차단될 수 있으므로,
워크플로우는 부분 실패를 허용하도록 설계되어 있다.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup

from .common import normalize_record, retry_request

logger = logging.getLogger(__name__)

LIST_URL = "https://www.cgv.co.kr/movies/?lt=1&ft=0"
DETAIL_URL = "https://www.cgv.co.kr/movies/detail-view/?midx={idx}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
    "Referer": "https://www.cgv.co.kr/",
}

_RATE_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
_DATE_RE = re.compile(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})")


def _looks_blocked(html: str) -> bool:
    """Cloudflare 차단/챌린지 페이지 여부 판정."""
    if not html:
        return True
    lowered = html.lower()
    keywords = ("cloudflare", "errorpage", "mets01081", "cf-ray", "challenge")
    return any(k in lowered for k in keywords) and "sect-movie-chart" not in lowered


def _extract_rate(text: str) -> Optional[float]:
    if not text:
        return None
    m = _RATE_RE.search(text)
    return float(m.group(1)) if m else None


def _extract_date(text: str) -> Optional[str]:
    if not text:
        return None
    m = _DATE_RE.search(text)
    if not m:
        return None
    y, mo, d = m.groups()
    return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"


def fetch_cgv(limit: int = 60) -> List[Dict[str, Any]]:
    """CGV 현재 상영작을 가져와 통합 스키마로 반환한다.

    Cloudflare 차단으로 본문 접근이 불가능하면 빈 리스트를 반환한다.
    """
    def _do() -> requests.Response:
        return requests.get(LIST_URL, headers=HEADERS, timeout=20)

    try:
        resp = retry_request(_do)
        html = resp.text if resp.ok else ""
    except Exception as exc:  # noqa: BLE001
        logger.warning("cgv: 요청 실패 - %s", exc)
        return []

    if _looks_blocked(html):
        logger.warning(
            "cgv: Cloudflare 차단 또는 비정상 응답으로 빈 결과를 반환합니다."
        )
        return []

    soup = BeautifulSoup(html, "html.parser")
    # CGV는 .sect-movie-chart > ol > li 구조에 영화 카드가 들어 있다.
    items = soup.select(".sect-movie-chart ol > li")
    if not items:
        # 페이지 구조 변경 가능성 대비: 일반 카드 클래스도 시도
        items = soup.select("li.dvd")

    results: List[Dict[str, Any]] = []
    for li in items[:limit]:
        title_el = li.select_one("strong.title") or li.select_one(".title")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        if not title:
            continue

        # 포스터
        poster = ""
        img = li.select_one(".box-image img, a.thumb img, img")
        if img:
            poster = img.get("src") or img.get("data-src") or ""
            if poster.startswith("//"):
                poster = "https:" + poster

        # 예매율
        rate = None
        rate_el = li.select_one(".percent, .rate, .score, .txt-info")
        if rate_el:
            rate = _extract_rate(rate_el.get_text(" ", strip=True))
        if rate is None:
            rate = _extract_rate(li.get_text(" ", strip=True))

        # 개봉일
        rdate = None
        date_el = li.select_one(".txt-info, .date, .info")
        if date_el:
            rdate = _extract_date(date_el.get_text(" ", strip=True))
        if rdate is None:
            rdate = _extract_date(li.get_text(" ", strip=True))

        # 순위
        rank = None
        rank_el = li.select_one(".rank, em.rank")
        if rank_el:
            try:
                rank = int(re.sub(r"[^\d]", "", rank_el.get_text()))
            except ValueError:
                rank = None

        # 상세 URL
        link = li.select_one("a")
        detail = None
        if link and link.get("href"):
            href = link["href"]
            if href.startswith("/"):
                detail = "https://www.cgv.co.kr" + href
            else:
                detail = href

        results.append(
            normalize_record(
                source="cgv",
                title=title,
                poster=poster,
                booking_rate=rate,
                release_date=rdate,
                rank=rank,
                detail_url=detail,
            )
        )

    logger.info("cgv: 수집 %d편", len(results))
    return results


if __name__ == "__main__":
    import json

    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    rows = fetch_cgv()
    print(json.dumps(rows[:3], ensure_ascii=False, indent=2))
    print(f"total: {len(rows)}")
