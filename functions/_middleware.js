// 예전 주소(rhea-listing.pages.dev)로 들어오면 같은 경로의 새 주소로 영구 이동(301)
const NEW_HOST = "listing.rhea-realty.com";

// 광고를 내린 매물번호 — 파일을 지워도 Cloudflare에 남은 사본이 한동안 열리므로 410(삭제됨)으로 막는다.
// 같은 번호를 다시 올릴 때는 여기서 빼야 한다.
const REMOVED = ["0553"];
// 매물이 빠져 없어진 지역 페이지 — 남은 사본 대신 항상 현재 배포본을 읽는다(매물이 다시 생기면 정상 표시).
const FRESH = ["/area/mapo"];

const GONE = `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>광고가 종료된 매물 | 레아부동산</title></head><body style="font-family:sans-serif;text-align:center;padding:120px 20px;color:#1b2a41"><p style="font-size:20px">광고가 종료된 매물입니다.</p><p><a href="/" style="color:#1b2a41">전체 매물 보기</a></p></body></html>`;

// 관리 화면에서 '게시 내림'한 매물번호 목록(build.py가 data/removed.json으로 만든다)
async function hiddenList(env, url) {
  try {
    const r = await env.ASSETS.fetch(new URL("/data/removed.json", url.origin));
    return r.ok ? await r.json() : [];
  } catch (e) {
    return [];
  }
}

export async function onRequest({ request, next, env }) {
  const url = new URL(request.url);
  if (url.hostname === "rhea-listing.pages.dev") {
    url.hostname = NEW_HOST;
    url.protocol = "https:";
    url.port = "";
    return Response.redirect(url.toString(), 301);
  }
  const m = url.pathname.match(/^\/(?:img\/)?(\d{4})(?:\/|$)/);
  if (m && (REMOVED.includes(m[1]) || (await hiddenList(env, url)).includes(m[1]))) {
    return new Response(GONE, {
      status: 410,
      headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Robots-Tag": "noindex" },
    });
  }
  if (FRESH.some((p) => url.pathname === p || url.pathname.startsWith(p + "/"))) {
    url.searchParams.set("_f", Date.now().toString());
    return next(new Request(url.toString(), request));
  }
  return next();
}
