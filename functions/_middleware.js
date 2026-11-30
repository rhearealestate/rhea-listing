// 예전 주소(rhea-listing.pages.dev)로 들어오면 같은 경로의 새 주소로 영구 이동(301)
const NEW_HOST = "listing.rhea-realty.com";

export async function onRequest({ request, next }) {
  const url = new URL(request.url);
  if (url.hostname === "rhea-listing.pages.dev") {
    url.hostname = NEW_HOST;
    url.protocol = "https:";
    url.port = "";
    return Response.redirect(url.toString(), 301);
  }
  return next();
}
