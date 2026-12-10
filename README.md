# jimyeon-closes

「지면 시그널」 페이지용 전 종목 종가 저장소.
평일 14:10 KST에 GitHub Actions가 공공데이터포털 **금융위원회_주식시세정보** API에서 직전 영업일들의 전 종목 종가를 받아 `closes/YYYY-MM-DD.json`으로 커밋한다.

- 이 API는 기준일 **다음 영업일 오후 1시 이후**에 데이터를 연다. 그래서 오늘 종가는 내일 오후에 들어온다.
- 당일 종가는 Claude 예약 작업이 마감시황 기사로 먼저 채운다. 다음 날 이 파일이 생기면 공식 값으로 덮어쓴다.
- 출처: 금융위원회 주식시세정보(공공데이터포털, 원천 한국거래소). 공공누리 4유형(출처표시·비상업·변경금지).

## 설정

1. data.go.kr에서 「금융위원회_주식시세정보」를 활용신청한다(자동승인). 마이페이지에서 **일반 인증키(Decoding)**를 복사한다.
2. 레포 Settings → Secrets and variables → Actions → **New repository secret**에 `DATA_GO_KR_KEY`를 추가한다.
3. 쓰지 않는 `KRX_ID`, `KRX_PW`는 지워도 된다.
4. Actions → **KRX closes** → Run workflow를 누르고 `2026-12-08 2026-12-09`를 넣어 확인한다.
   - 키 발급 직후에는 활성화까지 최대 1시간쯤 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`가 날 수 있다.

## 파일 형식

```json
{"date":"2026-12-09","source":"금융위원회 주식시세정보 (공공데이터포털 · 원천 한국거래소)",
 "fetchedAt":"2026-12-10 14:12 KST","rows":{"005930":[182400,-2.46]}}
```

`rows[종목코드] = [종가, 전일 대비 등락률(%)]`. 휴장일에는 파일이 생기지 않는다.

## 로컬 실행

```bash
pip install -r requirements.txt
DATA_GO_KR_KEY=... python scripts/fetch_closes.py 2026-12-09
```
