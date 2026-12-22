# 레아부동산 매물 사이트

- 매물 데이터: `tools/listings.json`
- 페이지 생성: `python3 tools/build.py <이미지 원본 폴더>`
- 배포: Cloudflare Pages (빌드 명령 없음, 출력 폴더 `/`)

## 매물 추가 시
- listings.json 항목에 `date`(게시일, YYYY-MM-DD)를 넣을 것. 사이트맵 수정일로 쓰임

## 표시·광고
매물 추가·수정 전 `tools/표시광고_체크리스트.md` 항목을 모두 점검할 것.

## 주소
- 매물 사이트: https://listing.rhea-realty.com (Cloudflare Pages 사용자 지정 도메인)
- 예전 주소 rhea-listing.pages.dev 접속은 `functions/_middleware.js`가 새 주소로 301 이동
- 홈페이지(아임웹): https://rhea-realty.com

## 관리 화면 (/admin/) · 자동 빌드
- 대표가 Claude 없이 쓰는 비상용 관리 화면: https://listing.rhea-realty.com/admin/ (GitHub 접근 키로 로그인)
  - 할 수 있는 것: 게시 내림·다시 게시(`"hidden": true`), 매매가 변경, 제목·한 줄 설명·요약 수정, 상세 섹션 숨김(`sections[].hidden`)
  - 물건 개요(OVERVIEW)·매물 정보(INFORMATION) 섹션은 명시사항이라 숨길 수 없음
  - 가격을 바꾸면 문장 속 옛 가격은 자동 치환, 평당가·수익률 같은 계산 섹션은 숨김 처리되고 `price_review_from`(옛 가격)이 남는다
- `tools/` 아래가 바뀌면 GitHub Actions(`.github/workflows/build.yml`)가 build.py를 돌려 생성 파일을 자동 커밋 → Cloudflare 배포
- 게시 내림 매물은 페이지·목록·사이트맵에서 빠지고 410 처리(`data/removed.json`), 사진(img/번호)은 다시 게시용으로 남긴다

## Claude 작업 전 확인
- 작업 전 반드시 최신본을 받을 것(대표가 관리 화면에서 고쳤을 수 있음)
- `price_review_from`이 있는 매물 = 대표가 가격을 바꾼 매물. 계산 수치(평당가·수익률·실투자금 등)를 새 가격으로 고치고, 숨겨진 섹션의 `hidden`과 `price_review_from`을 지운 뒤 표시광고 체크리스트 점검

## 검색엔진 자동 알림 (IndexNow)
- 자동 빌드가 끝나면 `tools/indexnow.py`가 바뀐 페이지 주소를 공용 접수처(api.indexnow.org)로 보낸다 → 네이버·빙 등에 공유(구글 제외)
- 루트의 `<32자리 키>.txt`는 인증 파일이므로 지우지 말 것
- 전체 주소를 다시 보내려면 GitHub Actions에서 '매물 사이트 자동 빌드'를 수동 실행
- 접수 결과는 Actions의 notify 작업 기록에서 확인(접수는 검색 등록을 보장하지 않음)
