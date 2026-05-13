"""크롤러 공통 유틸리티.

세 영화관 응답을 동일한 통합 스키마(`normalize_record`)로 변환하기 위한
헬퍼와, 일시적 네트워크 오류에 대비한 간단한 재시도 함수를 제공한다.
"""

from __future__ import annotations

import logging
import re
import time
from typing import Any, Callable, Dict, Optional

import requests

logger = logging.getLogger(__name__)


def normalize_record(
    *,
    source: str,
    title: str,
    poster: str = "",
    booking_rate: Optional[float] = None,
    release_date: Optional[str] = None,
    rating: Optional[str] = None,
    rank: Optional[int] = None,
    detail_url: Optional[str] = None,
) -> Dict[str, Any]:
    """세 영화관 데이터를 통합하기 위한 공통 스키마로 정규화한다."""
    # 개봉일을 가능한 한 ISO(YYYY-MM-DD) 형태로 표준화한다.
    iso_date = _to_iso_date(release_date) if release_date else None

    # 예매율은 0~100 범위의 부동소수로 정규화 (None은 미상)
    rate: Optional[float] = None
    if booking_rate is not None:
        try:
            rate = round(float(booking_rate), 2)
        except (TypeError, ValueError):
            rate = None

    return {
        "source": source,
        "title": title.strip(),
        "poster": poster or "",
        "booking_rate": rate,
        "release_date": iso_date,
        "rating": (rating or "").strip() or None,
        "rank": int(rank) if rank not in (None, "") else None,
        "detail_url": detail_url,
    }


_DATE_PATTERNS = [
    re.compile(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})"),
    re.compile(r"(\d{4})(\d{2})(\d{2})"),
]


def _to_iso_date(value: str) -> Optional[str]:
    """다양한 표기의 날짜 문자열을 YYYY-MM-DD 로 표준화한다."""
    if not value:
        return None
    text = value.strip()
    for pat in _DATE_PATTERNS:
        m = pat.search(text)
        if m:
            y, mo, d = m.groups()
            return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return None


def retry_request(
    func: Callable[[], requests.Response],
    *,
    retries: int = 3,
    backoff: float = 1.5,
) -> requests.Response:
    """간단한 지수 백오프 재시도 래퍼."""
    last_exc: Optional[BaseException] = None
    for attempt in range(1, retries + 1):
        try:
            resp = func()
            if resp.status_code >= 500:
                raise requests.HTTPError(f"{resp.status_code} {resp.reason}")
            return resp
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            wait = backoff ** attempt
            logger.warning(
                "요청 실패(시도 %d/%d): %s -> %.1fs 후 재시도",
                attempt,
                retries,
                exc,
                wait,
            )
            time.sleep(wait)
    assert last_exc is not None
    raise last_exc
