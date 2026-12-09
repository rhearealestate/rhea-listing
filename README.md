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
