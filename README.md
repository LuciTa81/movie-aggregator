# 오늘의 상영작 — CGV · 롯데시네마 · 메가박스 통합 보기

한국의 3대 영화관(CGV, 롯데시네마, 메가박스)의 **현재 상영작**을
한 페이지에서 비교해 볼 수 있는 정적 웹사이트와, 매일 자정(KST)에
자동으로 데이터를 갱신·배포하는 GitHub Actions 파이프라인입니다.

- **크롤러**: Python(`requests` + `BeautifulSoup`)
- **프론트엔드**: HTML / CSS / Vanilla JavaScript (정적 페이지)
- **자동화**: GitHub Actions Cron (매일 한 번)
- **호스팅**: GitHub Pages (무료)

> 결과 미리 보기 형태: 영화 카드 그리드 + 영화관별 필터 + 검색 + 정렬

---

## 1. 프로젝트 구조

```
movie-aggregator/
├─ crawler/                 # 크롤러 패키지
│  ├─ __init__.py
│  ├─ common.py             # 통합 스키마/재시도 유틸
│  ├─ cgv.py                # CGV (HTML 파싱, 차단 시 빈 결과)
│  ├─ lotte.py              # 롯데시네마 (LCWS JSON API)
│  ├─ megabox.py            # 메가박스 (selectMovieList.do JSON API)
│  └─ run.py                # 통합 실행: site/data/movies.json 생성
├─ site/                    # GitHub Pages로 배포되는 정적 사이트 루트
│  ├─ index.html
│  ├─ assets/
│  │  ├─ styles.css
│  │  └─ app.js
│  └─ data/
│     ├─ movies.json        # 워크플로우가 매일 갱신
│     └─ by_source.json
├─ .github/workflows/
│  └─ daily-build.yml       # Cron + Pages 배포 워크플로우
├─ requirements.txt
└─ README.md
```

데이터 스키마(요약):

```json
{
  "generated_at": "2026-05-13T00:00:00+09:00",
  "sources": [
    {"key": "cgv",     "label": "CGV",       "count": 0,  "status": "ok", "error": null},
    {"key": "lotte",   "label": "롯데시네마", "count": 38, "status": "ok", "error": null},
    {"key": "megabox", "label": "메가박스",  "count": 58, "status": "ok", "error": null}
  ],
  "movies": [
    {
      "source": "megabox",
      "title": "마이클",
      "poster": "https://img.megabox.co.kr/.../poster.jpg",
      "booking_rate": 43.0,
      "release_date": "2026-05-13",
      "rating": "12세이상관람가",
      "rank": 1,
      "detail_url": "https://www.megabox.co.kr/movie-detail?rpmmovieNo=..."
    }
  ]
}
```

---

## 2. 로컬에서 먼저 돌려보기

```bash
# 1) 의존성 설치
python -m pip install -r requirements.txt

# 2) 크롤링 → site/data/movies.json 생성
python -m crawler.run --out site/data

# 3) 정적 사이트 미리보기
python -m http.server 8080 --directory site
# → 브라우저에서 http://localhost:8080 접속
```

> **참고 — CGV에 대해:**
> CGV(www.cgv.co.kr)는 Cloudflare로 보호되어 있어 일부 해외 IP(예: 일부
> GitHub Actions Runner 리전)에서 요청이 차단될 수 있습니다. 본 프로젝트는
> CGV 수집이 실패해도 파이프라인이 멈추지 않도록 설계되어 있으며,
> 수집된 영화관(롯데시네마/메가박스)만으로도 페이지가 정상 동작합니다.
> CGV 데이터가 비어 있으면 사이트 상단에 "CGV: 데이터 없음" 안내가 표시됩니다.

---

## 3. GitHub 리포지토리에 올리고 GitHub Pages로 배포하기

> 처음 한 번만 설정하면, 이후로는 매일 자정(KST)에 자동으로 크롤링되어
> 페이지가 갱신됩니다.

### 3-1. 리포지토리 만들기

1. [GitHub](https://github.com/new)에서 새 리포지토리를 만듭니다.
   - 이름 예시: `movie-aggregator`
   - **Public** 으로 만드세요. (Private은 GitHub Pages에 유료 플랜이 필요합니다.)
   - "Add README", "Add .gitignore" 등은 모두 체크하지 않은 빈 리포지토리로 생성합니다.

### 3-2. 코드 업로드

로컬 터미널에서:

```bash
cd movie-aggregator
git init
git add .
git commit -m "init: 3대 영화관 통합 상영작 사이트"
git branch -M main
git remote add origin https://github.com/<YOUR-GH-USERNAME>/movie-aggregator.git
git push -u origin main
```

웹 UI로 올리는 경우: 리포지토리 페이지 → **Add file → Upload files** 로
`movie-aggregator` 폴더의 모든 내용을 끌어다 놓고 커밋합니다.

### 3-3. GitHub Pages 활성화 (Source: GitHub Actions)

1. 리포지토리 페이지 → **Settings** 탭 → 좌측 메뉴 **Pages** 진입
2. **Build and deployment** 섹션의
   **Source** 드롭다운에서 **`GitHub Actions`** 를 선택합니다.
   (Branch가 아니라 **GitHub Actions** 입니다. 이 옵션을 선택하면 본 워크플로우의
   `actions/deploy-pages` 가 자동으로 사이트를 배포합니다.)
3. 별도 저장 버튼 없이 선택만 하면 됩니다.

### 3-4. Actions 실행 권한 확인

1. **Settings → Actions → General** 진입
2. **Actions permissions** 가
   `Allow all actions and reusable workflows`(또는 동등 옵션)으로
   설정되어 있는지 확인합니다.
3. 아래쪽 **Workflow permissions** 에서
   - `Read and write permissions` 선택,
   - `Allow GitHub Actions to create and approve pull requests` 는 선택 불필요.
4. **Save** 클릭.

> 워크플로우 자체에서 `permissions: contents: read / pages: write / id-token: write`
> 를 명시하고 있으므로 추가 토큰 설정은 필요 없습니다.

### 3-5. 첫 배포 실행하기

자정까지 기다리지 않고 즉시 배포해 보려면:

1. 리포지토리 → **Actions** 탭 진입
2. 좌측 워크플로우 목록에서 **`daily-crawl-and-deploy`** 선택
3. 우측의 **`Run workflow`** 버튼 → 브랜치 `main` 선택 → **Run workflow** 클릭
4. 1~2분 후 두 잡(`build`, `deploy`)이 모두 ✅ 가 되면 배포 완료

배포된 페이지 URL은 다음 형태입니다:

```
https://<YOUR-GH-USERNAME>.github.io/movie-aggregator/
```

(Settings → Pages 화면 상단에도 확정된 URL이 표시됩니다.)

### 3-6. 자동 갱신 확인

`.github/workflows/daily-build.yml` 의 트리거는 다음과 같습니다.

| 트리거                  | 시점                                        |
| ----------------------- | ------------------------------------------- |
| `schedule`              | **매일 15:00 UTC = 한국시간 다음 날 자정**  |
| `workflow_dispatch`     | Actions 탭에서 수동 실행                    |
| `push` (main, 일부 경로)| 코드/스타일/워크플로우 변경 시 즉시 재배포  |

> **중요 — Cron의 한국 자정:** GitHub Actions의 cron 식은 UTC를 사용합니다.
> 따라서 “한국 시간(KST) 자정 0시” 는 `0 15 * * *` (전날 15:00 UTC)로
> 표기되어 있습니다.

---

## 4. 자주 묻는 질문 (FAQ)

**Q1. 크롤러를 매시간/주 1회 등 주기를 바꾸려면?**
`.github/workflows/daily-build.yml` 의 `cron` 값을 원하는 식으로 수정하면 됩니다.
예: 6시간마다 = `0 */6 * * *` (UTC 기준).

**Q2. 사이트가 빈 페이지로만 보입니다.**
첫 배포 직후 `site/data/movies.json` 이 아직 갱신되지 않은 경우입니다.
Actions 탭에서 `Run workflow` 로 한 번 직접 실행하면 됩니다.

**Q3. CGV 카드가 안 보입니다.**
CGV는 Cloudflare로 보호되며, GitHub Actions Runner의 IP가 차단되는 경우
수집되지 않을 수 있습니다. 페이지 상단 상태바에서 “CGV: 데이터 없음”으로
표시되며, 다른 영화관 데이터는 정상 노출됩니다. 자체 서버(국내 IP)에서
크롤링하여 결과 JSON만 커밋하는 방법도 가능합니다.

**Q4. 영화관 사이트 구조가 바뀌면?**
- 메가박스: `crawler/megabox.py` — `selectMovieList.do` 응답의 키 이름 점검
- 롯데시네마: `crawler/lotte.py` — `MethodName=GetMovies` 파라미터/응답 점검
- CGV: `crawler/cgv.py` — `.sect-movie-chart ol > li` CSS 셀렉터 점검

**Q5. 다른 도메인(커스텀 도메인)에 띄우고 싶습니다.**
`site/` 안에 `CNAME` 파일을 추가하고(예: `movies.example.com` 한 줄),
DNS에서 GitHub Pages로 CNAME을 잡아주면 됩니다. (Settings → Pages → Custom domain)

---

## 5. 라이선스 및 책임

이 프로젝트는 학습/개인용 데모입니다. 수집된 영화 정보(포스터, 제목,
예매율 등)의 저작권은 **각 영화관 및 배급사**에 있으며, 상업적 재배포에는
사용할 수 없습니다. 각 영화관 사이트의 `robots.txt` 와 이용약관을 준수해
주세요.

코드 부분은 MIT License 하에 자유롭게 사용·수정 가능합니다.
