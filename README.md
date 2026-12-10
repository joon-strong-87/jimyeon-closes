# jimyeon-closes

「지면 시그널」 페이지용 KRX 전 종목 종가 저장소.
평일 16:10 KST에 GitHub Actions가 pykrx로 그날 전 종목 종가를 받아 `closes/YYYY-MM-DD.json`으로 커밋한다.

## 설정

1. 이 저장소를 **public**으로 만든다. Claude가 `raw.githubusercontent.com`에서 읽어 간다. 종가는 공개 데이터다.
2. KRX 정보데이터시스템(data.krx.co.kr)에 무료 회원가입을 한다.
3. Settings → Secrets and variables → Actions에 `KRX_ID`와 `KRX_PW`를 추가한다.
4. Actions 탭 → **KRX closes** → Run workflow를 누르고 `2026-12-09 2026-12-10`을 넣어 한 번 돌려 확인한다.

## 파일 형식

```json
{"date":"2026-12-10","source":"KRX 정보데이터시스템 (pykrx)","fetchedAt":"2026-12-10 16:12 KST",
 "rows":{"005930":[186900,2.47], "042660":[..., ...]}}
```

`rows[종목코드] = [종가, 전일 대비 등락률(%)]`. 휴장일에는 파일이 생기지 않는다.

## 로컬 실행

```bash
pip install -r requirements.txt
KRX_ID=... KRX_PW=... python scripts/fetch_closes.py 2026-12-10
```
