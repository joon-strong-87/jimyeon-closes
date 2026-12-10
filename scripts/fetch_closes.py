"""전 종목 종가를 날짜별 JSON으로 저장한다.

데이터: 공공데이터포털 「금융위원회_주식시세정보」 (원천: 한국거래소)
  - 기준일 다음 영업일 오후 1시 이후에 그날 데이터가 열린다.
  - 이용허락: 공공누리 4유형(출처표시·비상업·변경금지)

사용법:
    python scripts/fetch_closes.py                         # 최근 7영업일 중 파일이 없는 날
    python scripts/fetch_closes.py 2026-12-09 2026-12-10   # 지정한 날짜만 (있어도 다시 받음)

출력: closes/YYYY-MM-DD.json
    {"date": "...", "source": "...", "fetchedAt": "...",
     "rows": {"005930": [종가, 등락률%], ...}}

환경 변수 DATA_GO_KR_KEY 에 공공데이터포털 서비스키(일반 인증키)를 넣는다.
Decoding 키와 Encoding 키 어느 쪽을 넣어도 동작한다.
"""

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import unquote
from zoneinfo import ZoneInfo

import requests

KST = ZoneInfo("Asia/Seoul")
OUT = Path(__file__).resolve().parent.parent / "closes"
# 2026년 V2로 바뀜: 서비스 GetStockSecuritiesInfoService_V2, 오퍼레이션 getStockPriceInfo_V2.
# 새로 발급된 키는 V2 에만 등록된다. 앞에서부터 시도한다.
URLS = [
    "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V2/getStockPriceInfo_V2",
    "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V2/getStockPriceInfo",
    "https://apis.data.go.kr/1160100/service/GetStockSecuritiesInfoService/getStockPriceInfo",
]
URL = URLS[0]
SOURCE = "금융위원회 주식시세정보 (공공데이터포털 · 원천 한국거래소)"
PAGE = 1000


def recent_weekdays(today: dt.date, n: int) -> list[dt.date]:
    """today 이전(오늘 제외) 평일 n개. 오늘 데이터는 내일 오후에야 열린다."""
    days, d = [], today - dt.timedelta(days=1)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= dt.timedelta(days=1)
    return sorted(days)


def call(key: str, ymd: str, page: int) -> dict:
    params = {"serviceKey": key, "resultType": "json", "basDt": ymd,
              "numOfRows": PAGE, "pageNo": page}
    for attempt in range(3):
        try:
            r = requests.get(URL, params=params, timeout=60)
            if "NO_OPENAPI_SERVICE_ERROR" in r.text or "SERVICE_KEY_IS_NOT_REGISTERED" in r.text:
                raise PermissionError(r.text[:200])
            r.raise_for_status()
            return r.json()["response"]
        except PermissionError:
            raise
        except Exception as e:
            if attempt == 2:
                body = getattr(locals().get("r"), "text", "")[:300]
                raise RuntimeError(f"API 호출 실패: {e} {body}") from e
            time.sleep(3 * (attempt + 1))


def fetch(key: str, day: dt.date) -> bool:
    """day 의 전 종목 종가를 저장한다. 데이터가 없으면(휴장일·아직 미공개) False."""
    ymd = day.strftime("%Y%m%d")
    rows, page, total = {}, 1, None
    while True:
        res = call(key, ymd, page)
        code = res.get("header", {}).get("resultCode")
        if code != "00":
            raise RuntimeError(f"API 오류 {code}: {res.get('header', {}).get('resultMsg')}")
        body = res.get("body", {})
        total = int(body.get("totalCount") or 0)
        items = (body.get("items") or {}).get("item") or []
        if isinstance(items, dict):
            items = [items]
        for it in items:
            ticker = str(it.get("srtnCd", "")).strip()[-6:]
            try:
                close = int(str(it.get("clpr", "0")).replace(",", ""))
                chg = round(float(it.get("fltRt") or 0), 2)
            except ValueError:
                continue
            if ticker and close > 0:
                rows[ticker] = [close, chg]
        if page * PAGE >= total or not items:
            break
        page += 1

    if not rows:
        print(f"{day}: 데이터 없음 (휴장일이거나 아직 공개 전) — 건너뜀")
        return False

    OUT.mkdir(exist_ok=True)
    payload = {
        "date": day.isoformat(),
        "source": SOURCE,
        "fetchedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "rows": rows,
    }
    path = OUT / f"{day.isoformat()}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{day}: {len(rows)}개 종목 저장 → {path.name} (API totalCount {total})")
    return True


def main() -> int:
    key = os.getenv("DATA_GO_KR_KEY", "").strip()
    if not key:
        print("DATA_GO_KR_KEY 환경 변수가 없어요. 공공데이터포털 서비스키를 Secrets에 넣어 주세요.")
        return 1
    if "%" in key:  # Encoding 키를 넣은 경우 — requests 가 다시 인코딩하므로 풀어 준다
        key = unquote(key)

    if len(sys.argv) > 1:
        targets = [dt.date.fromisoformat(a) for a in sys.argv[1:]]
    else:
        today = dt.datetime.now(KST).date()
        targets = [d for d in recent_weekdays(today, 7)
                   if not (OUT / f"{d.isoformat()}.json").exists()]
        if not targets:
            print("최근 7영업일 파일이 모두 있어요.")

    global URL
    if targets:  # 쓸 수 있는 엔드포인트 고르기
        probe = targets[-1].strftime("%Y%m%d")
        for u in URLS:
            URL = u
            try:
                call(key, probe, 1)
                print(f"엔드포인트: {u}")
                break
            except Exception as e:
                print(f"엔드포인트 실패 {u}: {str(e)[:160]}")
        else:
            print("쓸 수 있는 엔드포인트가 없어요. 활용신청한 API가 '금융위원회_주식시세정보'인지, 키가 활성화됐는지 확인해 주세요.")
            return 1

    errors = 0
    for day in targets:
        try:
            fetch(key, day)
        except Exception as e:
            errors += 1
            print(f"{day}: 실패 — {e}")
    return 1 if targets and errors == len(targets) else 0


if __name__ == "__main__":
    sys.exit(main())
