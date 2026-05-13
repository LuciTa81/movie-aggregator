"""세 영화관 크롤러를 순차적으로 실행해 통합 JSON을 생성한다.

산출물
    site/data/movies.json   {generated_at, sources, movies}
    site/data/by_source.json {cgv: [...], lotte: [...], megabox: [...]}

각 영화관 크롤러는 try/except 로 격리되어 한 곳이 실패해도 나머지 결과를
정상적으로 저장한다.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List

from .cgv import fetch_cgv
from .lotte import fetch_lotte
from .megabox import fetch_megabox

logger = logging.getLogger("crawler")

# Asia/Seoul (UTC+9) 시간대로 타임스탬프 생성
KST = timezone(timedelta(hours=9))

SOURCES = [
    ("cgv", "CGV", fetch_cgv),
    ("lotte", "롯데시네마", fetch_lotte),
    ("megabox", "메가박스", fetch_megabox),
]


def collect_all() -> Dict[str, Any]:
    by_source: Dict[str, List[Dict[str, Any]]] = {}
    sources_meta: List[Dict[str, Any]] = []
    all_movies: List[Dict[str, Any]] = []

    for key, label, fn in SOURCES:
        try:
            rows = fn()
            status = "ok"
            error = None
        except Exception as exc:  # noqa: BLE001
            logger.exception("%s 수집 실패: %s", key, exc)
            rows = []
            status = "error"
            error = f"{type(exc).__name__}: {exc}"

        by_source[key] = rows
        all_movies.extend(rows)
        sources_meta.append(
            {
                "key": key,
                "label": label,
                "count": len(rows),
                "status": status,
                "error": error,
            }
        )

    return {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "sources": sources_meta,
        "movies": all_movies,
        "by_source": by_source,
    }


def write_outputs(data: Dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    movies_payload = {
        "generated_at": data["generated_at"],
        "sources": data["sources"],
        "movies": data["movies"],
    }
    (out_dir / "movies.json").write_text(
        json.dumps(movies_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    (out_dir / "by_source.json").write_text(
        json.dumps(
            {
                "generated_at": data["generated_at"],
                "data": data["by_source"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    logger.info(
        "저장 완료: %s (총 %d편, 소스 %d개)",
        out_dir,
        len(data["movies"]),
        len(data["sources"]),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="3대 영화관 통합 크롤러")
    parser.add_argument(
        "--out",
        default=os.environ.get("CRAWLER_OUT", "site/data"),
        help="JSON 저장 디렉터리 (기본: site/data)",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="DEBUG 로그 출력"
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    data = collect_all()
    write_outputs(data, Path(args.out))

    # 모든 소스가 실패하면 비정상 종료 (워크플로우에서 감지 가능)
    if not data["movies"]:
        logger.error("모든 소스 수집에 실패했습니다.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
