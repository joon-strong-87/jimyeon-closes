"""KRX 전 종목 종가를 날짜별 JSON으로 저장한다.

사용법:
    python scripts/fetch_closes.py                # 오늘(KST) + 최근 5영업일 중 빠진 날
    python scripts/fetch_closes.py 2026-12-08 2026-12-09   # 지정한 날짜만

출력: closes/YYYY-MM-DD.json
    {"date": "...", "source": "...", "fetchedAt": "...",
     "rows": {"005930": [종가, 등락률%], ...}}

KRX 정보데이터시스템은 로그인이 필요하다. 환경 변수 KRX_ID, KRX_PW 를 설정한다
(GitHub Actions 에서는 저장소 Secrets 로 넘긴다).
"""

import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from pykrx import stock

KST = ZoneInfo("Asia/Seoul")
OUT = Path(__file__).resolve().parent.parent / "closes"
SOURCE = "KRX 정보데이터시스템 (pykrx)"


def recent_weekdays(today: dt.date, n: int) -> list[dt.date]:
    days, d = [], today
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= dt.timedelta(days=1)
    return sorted(days)


def fetch(day: dt.date) -> bool:
    """day 의 전 종목 종가를 저장한다. 휴장일이면 False."""
    ymd = day.strftime("%Y%m%d")
    df = stock.get_market_ohlcv_by_ticker(ymd, market="ALL")
    if df is None or df.empty or (df[["시가", "고가", "저가", "종가"]] == 0).all(axis=None):
        print(f"{day}: 휴장일이거나 데이터 없음 — 건너뜀")
        return False

    rows = {}
    for ticker, r in df.iterrows():
        close = int(r["종가"])
        if close <= 0:
            continue
        rows[str(ticker)] = [close, round(float(r.get("등락률", 0.0)), 2)]

    OUT.mkdir(exist_ok=True)
    payload = {
        "date": day.isoformat(),
        "source": SOURCE,
        "fetchedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "rows": rows,
    }
    path = OUT / f"{day.isoformat()}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{day}: {len(rows)}개 종목 저장 → {path.name}")
    return True


def main() -> int:
    if not (os.getenv("KRX_ID") and os.getenv("KRX_PW")):
        print("KRX_ID / KRX_PW 환경 변수가 없어요. KRX 정보데이터시스템 로그인 정보가 필요해요.")
        return 1

    if len(sys.argv) > 1:
        targets = [dt.date.fromisoformat(a) for a in sys.argv[1:]]
    else:
        today = dt.datetime.now(KST).date()
        # 오늘은 항상 다시 받고, 최근 5영업일 중 파일이 없는 날은 채운다
        targets = [d for d in recent_weekdays(today, 5)
                   if d == today or not (OUT / f"{d.isoformat()}.json").exists()]

    failed = 0
    for day in targets:
        try:
            fetch(day)
        except Exception as e:  # 한 날짜가 실패해도 나머지는 계속
            failed += 1
            print(f"{day}: 실패 — {e}")
    return 1 if failed == len(targets) and targets else 0


if __name__ == "__main__":
    sys.exit(main())
