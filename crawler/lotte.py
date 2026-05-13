"""롯데시네마 현재 상영작 크롤러.

롯데시네마는 다음 LCWS 게이트웨이 API를 통해 영화 목록을 제공한다.
    POST https://www.lottecinema.co.kr/LCWS/Movie/MovieData.aspx
    paramList = {"MethodName": "GetMovies", ...}

본 모듈은 상영중(`MoviePlayYN=Y`)인 영화 목록을 가져와 통합 스키마로
정규화한다.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List

import requests

from .common import normalize_record, retry_request

logger = logging.getLogger(__name__)

API_URL = "https://www.lottecinema.co.kr/LCWS/Movie/MovieData.aspx"
DETAIL_URL = "https://www.lottecinema.co.kr/NLCHS/Movie/MovieDetailView?movie={code}"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "ko-KR,ko;q=0.9",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Referer": "https://www.lottecinema.co.kr/NLCHS/Movie",
    "Origin": "https://www.lottecinema.co.kr",
}


def _parse_release(date_str: str) -> str:
    """롯데시네마 ReleaseDate('2026-05-13 오전 12:00:00') -> 'YYYY-MM-DD'."""
    if not date_str:
        return ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})", date_str.strip())
    return m.group(1) if m else ""


def fetch_lotte(limit: int = 100) -> List[Dict[str, Any]]:
    """롯데시네마 현재 상영작을 가져와 통합 스키마로 반환한다."""
    param = {
        "MethodName": "GetMovies",
        "channelType": "HO",
        "osType": "W",
        "osVersion": "Chrome",
        "multiLanguageID": "KR",
        "division": 1,         # 1=현재 상영작
        "moviePlayYN": "Y",    # 상영중
        "orderType": "1",      # 1=예매율순
        "blockSize": limit,
        "pageNo": 1,
    }
    data = {"paramList": json.dumps(param, ensure_ascii=False)}

    def _do() -> requests.Response:
        return requests.post(API_URL, data=data, headers=HEADERS, timeout=20)

    resp = retry_request(_do)
    resp.raise_for_status()
    payload = resp.json()

    items = (payload.get("Movies") or {}).get("Items") or []

    results: List[Dict[str, Any]] = []
    for idx, m in enumerate(items, start=1):
        if m.get("MoviePlayYN") != "Y":
            continue
        title = (m.get("MovieNameKR") or m.get("MovieNameUS") or "").strip()
        if not title:
            continue

        poster = (m.get("PosterURL") or "").strip()
        if poster.startswith("http://"):
            poster = "https://" + poster[len("http://") :]

        results.append(
            normalize_record(
                source="lotte",
                title=title,
                poster=poster,
                booking_rate=m.get("BookingRate") or m.get("ViewRate"),
                release_date=_parse_release(m.get("ReleaseDate") or ""),
                rating=m.get("ViewGradeNameUS") or m.get("ViewGradeNameKR"),
                rank=idx,  # 응답이 예매율순 정렬 -> 순서를 순위로 활용
                detail_url=DETAIL_URL.format(
                    code=m.get("RepresentationMovieCode") or ""
                ),
            )
        )

    logger.info("lotte: 수집 %d편", len(results))
    return results


if __name__ == "__main__":
    import json as _json

    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    rows = fetch_lotte()
    print(_json.dumps(rows[:3], ensure_ascii=False, indent=2))
    print(f"total: {len(rows)}")
