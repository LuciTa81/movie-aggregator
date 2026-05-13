"""메가박스 현재 상영작 크롤러.

메가박스 PC 웹사이트는 영화 목록을 다음 JSON API로 제공한다.
    POST https://www.megabox.co.kr/on/oh/oha/Movie/selectMovieList.do

본 모듈은 위 API를 호출해 현재 상영중(`onairYn=Y`)인 영화 목록을
수집하고 통합 스키마로 정규화한다.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

import requests

from .common import normalize_record, retry_request

logger = logging.getLogger(__name__)

API_URL = "https://www.megabox.co.kr/on/oh/oha/Movie/selectMovieList.do"
IMG_BASE = "https://img.megabox.co.kr"
DETAIL_URL = "https://www.megabox.co.kr/movie-detail?rpmmovieNo={rpm_no}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ko-KR,ko;q=0.9",
    "Content-Type": "application/json;charset=UTF-8",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://www.megabox.co.kr/movie",
    "Origin": "https://www.megabox.co.kr",
}


def fetch_megabox(limit: int = 60) -> List[Dict[str, Any]]:
    """메가박스 현재 상영작을 가져와 통합 스키마로 반환한다."""
    payload = {
        "currentPage": "1",
        "recordCountPerPage": str(limit),
        "ifFlag": "Y",
        "onairYn": "Y",
        "specialYn": "N",
        "orderReference": "reserveRate",
    }

    def _do() -> requests.Response:
        return requests.post(API_URL, json=payload, headers=HEADERS, timeout=20)

    resp = retry_request(_do)
    resp.raise_for_status()
    data = resp.json()

    movies_raw = data.get("movieList") or []
    img_base = data.get("imgSvrUrl") or IMG_BASE

    results: List[Dict[str, Any]] = []
    for m in movies_raw:
        # 상영중(MSC01) 본편(prevAt='N')만 채택
        if m.get("movieStatCd") and m["movieStatCd"] != "MSC01":
            continue
        if m.get("prevAt") == "Y":
            continue

        title = (m.get("movieNm") or "").strip()
        if not title:
            continue

        poster_path = m.get("imgPathNm") or ""
        poster_url = f"{img_base}{poster_path}" if poster_path else ""

        rpm_no = m.get("rpstMovieNo") or m.get("movieNo")

        results.append(
            normalize_record(
                source="megabox",
                title=title,
                poster=poster_url,
                booking_rate=m.get("boxoBokdRt"),
                release_date=(m.get("rfilmDe") or "").replace(".", "-") or None,
                rating=m.get("admisClassNm"),
                rank=m.get("boxoRank"),
                detail_url=(
                    DETAIL_URL.format(rpm_no=rpm_no) if rpm_no else None
                ),
            )
        )

    logger.info("megabox: 수집 %d편", len(results))
    return results


if __name__ == "__main__":
    import json

    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    rows = fetch_megabox()
    print(json.dumps(rows[:3], ensure_ascii=False, indent=2))
    print(f"total: {len(rows)}")
