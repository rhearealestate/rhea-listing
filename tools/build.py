"""레아부동산 매물 사이트 생성기.

사용법: python3 tools/build.py <이미지 원본 루트 폴더>
listings.json을 읽어 index.html, 매물별 상세 페이지, sitemap.xml을 만든다.
"""
import html
import json
import re
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get("SITE_URL", "https://listing.rhea-realty.com")
TEL = "02-987-0077"
HOME = "https://rhea-realty.com"
# '비슷한 조건 매물 받기' 접수 주소(Cloudflare Worker). 비어 있으면 매수 상담 페이지로 연결
FORM_URL = os.environ.get("FORM_URL", "https://rhea-form.fpdk4553.workers.dev/")

# 지역별 매물 페이지 주소 (구 이름 → 영문 주소)
GU_SLUG = {"강북구": "gangbuk", "도봉구": "dobong", "노원구": "nowon", "성북구": "seongbuk",
           "종로구": "jongno", "성동구": "seongdong", "중구": "junggu", "동대문구": "dongdaemun",
           "마포구": "mapo", "용산구": "yongsan", "강남구": "gangnam", "서초구": "seocho",
           "의정부시": "uijeongbu"}

# 서울 밖 시·군 → 시도 이름 (여기 없으면 서울특별시로 표시)
SIDO = {"의정부시": "경기도"}

AGENT = {
    "@type": "RealEstateAgent",
    "@id": HOME + "/#agent",
    "name": "레아공인중개사사무소",
    "alternateName": "레아부동산",
    "url": HOME,
    "telephone": "+82-2-987-0077",
    "address": {"@type": "PostalAddress", "streetAddress": "솔매로45길 53, 1층",
                "addressLocality": "강북구", "addressRegion": "서울특별시", "addressCountry": "KR"},
    "areaServed": ["서울특별시 강북구", "서울특별시 도봉구", "서울특별시 노원구", "서울특별시 성북구", "서울특별시"],
}


def won(man):
    eok, rest = divmod(man, 10000)
    if eok and rest:
        return f"{eok:,}억 {rest:,}만"
    if eok:
        return f"{eok:,}억"
    return f"{rest:,}만"


def e(s):
    return html.escape(s, quote=True)


HEAD = """<!DOCTYPE html>
<html lang="ko"><head>
<meta charset="utf-8">
<meta name="naver-site-verification" content="e7fda14a9f965d7486c61e572f9298598e129c39" />
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="naver-site-verification" content="ebceab951bbf9e4ccd86d91d3157df28e4a3af1e">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="레아부동산">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700&family=Noto+Serif+KR:wght@600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css?v=11">
{ld}
</head><body>
<header class="top"><div class="wrap top-in">
<a class="brand" href="{home}">레아부동산</a>
<nav><a href="/">매물 보기</a><a href="/guide/">매매 가이드</a><a href="{home}/28">매수 상담</a><a href="{home}/15">매각·임대 의뢰</a><a class="tel" href="tel:{tel}">{tel}</a></nav>
</div></header>
"""

FOOT = """<footer class="foot"><div class="wrap">
<p class="fname">레아공인중개사사무소</p>
<p>대표(개업공인중개사) 길준희 · 중개사무소 등록번호 11305-2022-00106 · 사업자등록번호 833-01-02725</p>
<p>서울특별시 강북구 솔매로45길 53, 1층 (미아동) · <a href="tel:{tel}">{tel}</a></p>
<p class="copy"><a href="{home}">레아부동산 홈페이지</a> · <a href="{home}/?mode=privacy"><b>개인정보처리방침</b></a></p>
</div></footer>
<a class="callbar" href="tel:{tel}">전화 문의 {tel}</a>
</body></html>
"""


def page_head(title, desc, url, image, ld=None):
    graph = [AGENT] + (ld or [])
    block = '<script type="application/ld+json">' + json.dumps(
        {"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    return HEAD.format(title=e(title), desc=e(desc), url=url, image=image, home=HOME, tel=TEL, ld=block)


def gu_dong(area):
    parts = area.split()
    gu = parts[0]
    if gu not in GU_SLUG:
        sys.exit(f"GU_SLUG에 없는 구: {gu} (build.py에 추가 필요)")
    return gu, (parts[1] if len(parts) > 1 else "")


def crumbs(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(items, 1)]}


CTA = f"""<section class="cta2 list"><div class="cta2-in">
<div><h2>원하는 조건의 건물을 찾고 계신가요</h2><p>지역·용도·예산을 남기시면 공개 전 매물까지 선별해 먼저 안내합니다.</p><a href="{HOME}/28">매수 조건 등록</a></div>
<div><h2>건물 매각을 검토 중이신가요</h2><p>실거래·주변 시세를 바탕으로 매각가와 매각 전략을 무료로 검토해 드립니다.</p><a href="{HOME}/15">매각 상담 신청</a></div>
</div></section>"""


def similar(it):
    if not FORM_URL:
        return f'''<a class="btn2" href="{HOME}/28">비슷한 조건 매물 받기</a>
<p class="dnote">조건을 남기시면 공개 전 매물까지 대표 공인중개사가 직접 선별해 안내합니다.</p>'''
    gu, dong = gu_dong(it["area"])
    return f'''<button type="button" class="btn2" data-sim>비슷한 조건 매물 받기</button>
<p class="dnote">이름과 연락처만 남기시면 이 매물과 비슷한 조건의 건물을 찾아 안내해 드립니다.</p>
<div class="sim" id="sim" hidden><div class="sim-box" role="dialog" aria-modal="true" aria-labelledby="simt">
<button type="button" class="sim-x" data-close aria-label="닫기">×</button>
<form id="simf" data-url="{FORM_URL}" data-no="{it['no']}" data-title="{e(it['title'])}" data-area="{e(it['area'])}" data-price="{won(it['price'])}원">
<p class="sim-t" id="simt">비슷한 조건 매물 받기</p>
<p class="sim-s">매물번호 {it['no']} · {e(gu)} {e(dong)} · {won(it['price'])}원<br>이 매물과 비슷한 조건의 건물을 대표 공인중개사가 직접 찾아 안내해 드립니다.</p>
<label>이름<input name="name" required maxlength="30" autocomplete="name"></label>
<label>연락처<input name="phone" required maxlength="20" inputmode="tel" autocomplete="tel" placeholder="010-0000-0000"></label>
<input name="website" class="sim-hp" tabindex="-1" autocomplete="off">
<div class="sim-pv"><p>수집·이용 목적: 비슷한 조건 매물 안내 신청의 접수 및 회신</p><p>수집 항목: 이름, 연락처</p><p><b>보유 기간: 안내 종료일로부터 1년</b> (삭제 요청 시 지체 없이 파기)</p><p>동의를 거부할 권리가 있으며, 거부하시면 신청이 접수되지 않습니다.</p><p><a href="{HOME}/?mode=privacy" target="_blank" rel="noopener">개인정보처리방침 보기</a></p></div>
<label class="sim-ag"><input type="checkbox" name="agree" required> <span>[필수] 개인정보 수집·이용에 동의합니다.</span></label>
<label class="sim-ag"><input type="checkbox" name="ad"> <span>[선택] 새 매물 안내(광고성 정보)를 문자·카카오톡으로 받는 데 동의합니다. 동의하지 않아도 신청할 수 있고, {TEL}로 언제든 철회할 수 있습니다.</span></label>
<button type="submit" class="sim-go">받기</button>
<p class="sim-msg" aria-live="polite"></p>
</form></div></div>
<script>
(function(){{var m=document.getElementById("sim"),f=document.getElementById("simf"),msg=f.querySelector(".sim-msg");
document.querySelector("[data-sim]").onclick=function(){{m.hidden=false;f.name.focus();}};
m.addEventListener("click",function(ev){{if(ev.target===m||ev.target.hasAttribute("data-close"))m.hidden=true;}});
document.addEventListener("keydown",function(ev){{if(ev.key==="Escape")m.hidden=true;}});
f.onsubmit=function(ev){{ev.preventDefault();var b=f.querySelector(".sim-go");b.disabled=true;msg.textContent="보내는 중입니다…";
fetch(f.dataset.url,{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify({{name:f.name.value,phone:f.phone.value,website:f.website.value,agree:f.agree.checked,no:f.dataset.no,title:"[새 매물 안내 수신: "+(f.ad.checked?"동의":"미동의")+"] "+f.dataset.title,area:f.dataset.area,price:f.dataset.price,url:location.href}})}})
.then(function(r){{return r.json().catch(function(){{return{{ok:false}}}})}}).then(function(j){{if(j.ok){{f.innerHTML='<p class="sim-t">접수되었습니다</p><p class="sim-s">비슷한 조건의 매물을 확인해 연락드리겠습니다.<br>급하신 문의는 02-987-0077로 전화 주세요.</p><button type="button" class="sim-go" data-close>닫기</button>';}}else{{msg.textContent=j.msg||"접수되지 않았습니다. 02-987-0077로 연락 부탁드립니다.";b.disabled=false;}}}})
.catch(function(){{msg.textContent="접수되지 않았습니다. 02-987-0077로 연락 부탁드립니다.";b.disabled=false;}});}};}})();
</script>'''


def section(sec):
    """상세 이미지 대신 쓰는 텍스트 섹션 (검색엔진이 읽을 수 있도록)."""
    h = '<section class="ds">'
    if sec.get("en"):
        h += f'<p class="ds-en">{e(sec["en"])}</p>'
    h += f'<h2>{e(sec["h"])}</h2>'
    if sec.get("sub"):
        h += f'<p class="ds-sub">{e(sec["sub"])}</p>'
    if sec.get("stats"):
        h += '<div class="ds-stats">' + "".join(
            f'<div><b>{e(a)}</b><span>{e(b)}</span></div>' for a, b in sec["stats"]) + "</div>"
    if sec.get("rows"):
        h += '<table class="ds-tb"><tbody>' + "".join(
            f'<tr><th scope="row">{e(k)}</th><td>{e(v)}</td></tr>' for k, v in sec["rows"]) + "</tbody></table>"
    if sec.get("floors"):
        h += '<ul class="ds-fl">' + "".join(
            f'<li><b>{e(f)}</b><span class="u">{e(u)}</span><span class="a">{e(a)}</span>'
            + (f'<em class="{"own" if ("매도인" in st or "즉시" in st or "근생" in st) else ""}">{e(st)}</em>' if st else "") + "</li>"
            for f, u, a, st in sec["floors"]) + "</ul>"
    if sec.get("box"):
        h += '<div class="ds-box">' + "".join(f"<p>{e(x)}</p>" for x in sec["box"]) + "</div>"
    if sec.get("subh"):
        h += f'<h3>{e(sec["subh"])}</h3>'
    if sec.get("cards"):
        h += '<div class="ds-cards">' + "".join(
            f'<div><p class="ds-en">{e(t)}</p><h3>{e(hh)}</h3><p>{e(d)}</p></div>' for t, hh, d in sec["cards"]) + "</div>"
    if sec.get("notes"):
        h += '<ul class="ds-note">' + "".join(f"<li>※ {e(x)}</li>" for x in sec["notes"]) + "</ul>"
    return h + "</section>"


def card(it):
    return f"""<a class="card" href="/{it['no']}/">
<div class="thumb"><img src="{it['imgs'][0]}" alt="{e(it['title'])}" loading="lazy"></div>
<div class="cbody"><p class="cno">매물번호 {it['no']} · {e(it['area'])}</p>
<p class="cprice">{won(it['price'])}<span>원</span></p>
<p class="ctitle">{e(it['title'])}</p>
<p class="csub">{e(it['sub'])}</p></div></a>"""


# 구별 소개 (교통·주요 도로 등 변하지 않는 사실만)
GU_INFO = {
    "강북구": "지하철 4호선(미아·미아사거리·수유역)과 우이신설선이 지나고, 도봉로·삼양로·솔샘로를 따라 근린생활시설 건물이 이어지는 지역입니다.",
    "도봉구": "지하철 1호선·4호선(창동·쌍문·방학·도봉역 등)이 지나고, 도봉로와 노해로를 따라 근린생활시설 건물과 상가주택이 이어지는 지역입니다.",
    "성북구": "지하철 4호선·6호선과 우이신설선이 지나는 지역으로, 역 주변 대로변과 주거지 사이에 근린생활시설 건물이 분포합니다.",
    "성동구": "지하철 2·3·5호선과 수인분당선이 지나는 지역으로, 성수동·금호동 등 주거지와 상업지가 섞인 동네에 근린생활시설 건물이 분포합니다.",
    "종로구": "서울 도심 업무·상업지역으로, 종로 대로변을 따라 중대형 업무용 빌딩이 이어지는 지역입니다.",
    "의정부시": "경기 북부 중심 도시로, 경전철과 1호선 역세권을 중심으로 상가 건물이 분포합니다.",
}

LAND_RE = re.compile(r"(?:대지|토지)\s*([\d,]+(?:\.\d+)?)㎡")


def land_m2(it):
    for s in it.get("summary", []) + [it.get("sub", "")]:
        m = LAND_RE.search(s)
        if m:
            return float(m.group(1).replace(",", ""))
    return None


def area_summary(gu, items, guides):
    rows = []
    for dong in dict.fromkeys(gu_dong(it["area"])[1] or "기타" for it in items):
        its = [it for it in items if (gu_dong(it["area"])[1] or "기타") == dong]
        ps = sorted(it["price"] for it in its)
        rng = won(ps[0]) if len(ps) == 1 else f"{won(ps[0])}~{won(ps[-1])}"
        links = " · ".join(f'<a href="/{it["no"]}/">{it["no"]}</a>' for it in its)
        rows.append(f"<tr><td>{e(dong)}</td><td>{len(its)}건</td><td>{rng}원</td><td>{links}</td></tr>")
    per = [it["price"] / (land_m2(it) / 3.3058) for it in items if land_m2(it) and it.get("type") != "구분상가"]
    per_txt = ""
    if len(per) >= 2:
        per_txt = f"<p>대지면적이 표시된 매물 {len(per)}건의 호가 기준 대지 3.3㎡당 금액은 {won(round(min(per)))}~{won(round(max(per)))}원입니다. 실거래가가 아닌 매도인 제시 가격 기준이며 건물값이 포함된 금액입니다.</p>"
    rel = [g for g in guides if gu in g["title"] + g["desc"] or any(dg in g["title"] for dg in (gu_dong(it["area"])[1] for it in items) if dg)]
    rel_txt = ""
    if rel:
        rel_txt = "<h2>함께 보면 좋은 지역 자료</h2><ul>" + "".join(f'<li><a href="/guide/{g["slug"]}/">{e(g["h1"])}</a></li>' for g in rel) + "</ul>"
    info = GU_INFO.get(gu, "")
    return f"""<section class="wrap guide area-sum"><article>
<h2>{gu} 건물 매매 매물 요약</h2>
{f"<p>{e(info)}</p>" if info else ""}
<p>레아부동산이 현재 중개하는 {gu} 매물은 {len(items)}건입니다. 동별 매물과 매매가 범위는 아래와 같습니다.</p>
<div class="gtable"><table><thead><tr><th>동</th><th>매물 수</th><th>매매가 범위</th><th>매물번호</th></tr></thead><tbody>
{''.join(rows)}
</tbody></table></div>
{per_txt}
{rel_txt}
</article></section>
"""


def area_nav(groups, current=None):
    links = [f'<a href="/"{" class=on" if current is None else ""}>전체</a>']
    for gu, items in groups.items():
        cls = " class=on" if gu == current else ""
        links.append(f'<a href="/area/{GU_SLUG[gu]}/"{cls}>{gu} <span>{len(items)}</span></a>')
    return '<nav class="areas" aria-label="지역별 매물">' + "".join(links) + "</nav>"


def item_list(items):
    return {"@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": i, "url": f"{SITE}/{it['no']}/", "name": it["title"]}
        for i, it in enumerate(items, 1)]}


def foot():
    return FOOT.format(home=HOME, tel=TEL)


def build(src_root):
    all_items = json.load(open(os.path.join(ROOT, "tools", "listings.json"), encoding="utf-8"))
    # "hidden": true 인 매물은 게시 내림 — 페이지·목록·사이트맵에서 빼고, 사진(img/번호)은 다시 올릴 때를 위해 남긴다.
    hidden = [it["no"] for it in all_items if it.get("hidden")]
    data = [it for it in all_items if not it.get("hidden")]
    for no in hidden:
        shutil.rmtree(os.path.join(ROOT, no), ignore_errors=True)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    json.dump(hidden, open(os.path.join(ROOT, "data", "removed.json"), "w", encoding="utf-8"))
    for item in data:
        no = item["no"]
        out_dir = os.path.join(ROOT, "img", no)
        os.makedirs(out_dir, exist_ok=True)
        imgs = []
        for i, f in enumerate(item["files"]):
            src = os.path.normpath(os.path.join(src_root, item["src"], f))
            dst_name = f"{i:02d}.jpg"
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(out_dir, dst_name))
            elif not os.path.exists(os.path.join(out_dir, dst_name)):
                sys.exit(f"missing image: {src}")
            imgs.append(f"/img/{no}/{dst_name}")
        item["imgs"] = imgs

    groups = {}
    for it in data:
        groups.setdefault(gu_dong(it["area"])[0], []).append(it)
    gu_names = "·".join(g.replace("구", "") for g in groups if g not in SIDO)
    out_names = "".join("·" + SIDO[g].replace("도", "") + " " + g.replace("시", "") for g in groups if g in SIDO)

    index = page_head("빌딩·꼬마빌딩·건물 매매 매물 | 레아부동산 (강북·도봉·노원·성북)",
                      f"레아부동산이 중개하는 서울 {gu_names}{out_names} 빌딩·꼬마빌딩·상가주택·근생건물 매매 매물 {len(data)}건. 매물별 대지·연면적·층수·매매가와 현장 사진을 확인하세요.",
                      SITE + "/", SITE + data[0]["imgs"][0],
                      [crumbs([("레아부동산", HOME), ("매물 보기", SITE + "/")]), item_list(data)])
    index += f"""<section class="hero"><div class="wrap">
<h1>매물 보기</h1>
<p class="lead">레아부동산이 중개하는 건물 매매 매물입니다. 상세 조건과 현장 안내는 전화로 문의해 주세요.</p>
</div></section>
<main class="wrap">{area_nav(groups)}<p class="count">총 {len(data)}건</p><div class="grid">
{''.join(card(it) for it in data)}
</div>{CTA}</main>
"""
    index += foot()
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(index)

    pub_guides = [g for g in json.load(open(os.path.join(ROOT, "tools", "guides", "guides.json"), encoding="utf-8")) if not g.get("draft")]
    today = __import__("datetime").date.today().isoformat()
    lastmod = {SITE + "/": max(it.get("date", today) for it in data)}
    # 지역(구)별 매물 페이지
    area_urls = []
    shutil.rmtree(os.path.join(ROOT, "area"), ignore_errors=True)
    for gu, items in groups.items():
        url = f"{SITE}/area/{GU_SLUG[gu]}/"
        area_urls.append(url)
        lastmod[url] = max(it.get("date", today) for it in items)
        dongs = list(dict.fromkeys(gu_dong(it["area"])[1] for it in items if gu_dong(it["area"])[1]))
        dong_txt = "·".join(dongs)
        p = page_head(f"{gu} 빌딩·건물 매매 매물 {len(items)}건 | 레아부동산",
                      f"{SIDO.get(gu, '서울').replace('경기도', '경기')} {gu}({dong_txt}) 빌딩·꼬마빌딩·근생건물·상가주택 매매 매물 {len(items)}건. 레아공인중개사사무소가 중개하는 매물의 매매가·대지·연면적을 확인하세요.",
                      url, SITE + items[0]["imgs"][0],
                      [crumbs([("레아부동산", HOME), ("매물 보기", SITE + "/"), (gu, url)]), item_list(items)])
        p += f"""<section class="hero"><div class="wrap">
<h1>{gu} 건물 매매</h1>
<p class="lead">{e(dong_txt)} 일대 빌딩·건물 매매 매물 {len(items)}건입니다. 상세 조건과 현장 안내는 전화로 문의해 주세요.</p>
</div></section>
<main class="wrap">{area_nav(groups, gu)}<p class="count">{gu} {len(items)}건</p><div class="grid">
{''.join(card(it) for it in items)}
</div></main>
{area_summary(gu, items, pub_guides)}<div class="wrap">{CTA}</div>
"""
        p += foot()
        d = os.path.join(ROOT, "area", GU_SLUG[gu])
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(p)

    for it in data:
        d = os.path.join(ROOT, it["no"])
        os.makedirs(d, exist_ok=True)
        url = f"{SITE}/{it['no']}/"
        gu, dong = gu_dong(it["area"])
        gu_url = f"{SITE}/area/{GU_SLUG[gu]}/"
        listing = {
            "@type": "RealEstateListing",
            "@id": url + "#listing",
            "url": url,
            "name": it["title"],
            "description": it["seo_desc"],
            "image": [SITE + x for x in it["imgs"][:1]],
            "identifier": it["no"],
            "offers": {"@type": "Offer", "price": it["price"] * 10000, "priceCurrency": "KRW",
                       "businessFunction": "http://purl.org/goodrelations/v1#Sell",
                       "offeredBy": {"@id": HOME + "/#agent"}},
            "contentLocation": {"@type": "Place", "address": {"@type": "PostalAddress", "addressRegion": SIDO.get(gu, "서울특별시"),
                                "addressLocality": gu, "streetAddress": dong, "addressCountry": "KR"}},
        }
        p = page_head(it["seo_title"] + " · 레아부동산", it["seo_desc"] + f" 레아공인중개사사무소 {TEL}", url, SITE + it["imgs"][0],
                      [listing, crumbs([("레아부동산", HOME), ("매물 보기", SITE + "/"), (gu, gu_url), (it["title"], url)])])
        lines = "".join(f"<li>{e(s)}</li>" for s in it["summary"])
        if it.get("sections"):
            details = '<div class="dtext">' + "".join(section(x) for x in it["sections"] if not x.get("hidden")) + "</div>"
        else:
            details = '<div class="dimgs">' + "".join(f'<img src="{s}" alt="{e(it["title"])} 상세 {i}" loading="lazy">' for i, s in enumerate(it["imgs"][1:], 1)) + "</div>"
        p += f"""<main class="wrap detail">
<nav class="crumb" aria-label="현재 위치"><a href="/">매물 보기</a> › <a href="/area/{GU_SLUG[gu]}/">{gu}</a> › <span>매물번호 {it['no']}</span></nav>
<div class="dtop">
<div class="dimg"><img src="{it['imgs'][0]}" alt="{e(it.get('alt') or it['title'] + ' 외관')}"></div>
<div class="dinfo">
<p class="cno">매물번호 {it['no']} · 매매</p>
<h1>{e(it['title'])}</h1>
<p class="dsub">{e(it['sub'])}</p>
<p class="dprice">{won(it['price'])}<span>원</span></p>
<ul class="sum">{lines}</ul>
<a class="btn" href="tel:{TEL}">전화 문의하기 {TEL}</a>
{similar(it)}
</div></div>
<section class="intro"><h2>매물 소개</h2><p>{e(it['seo_desc'])}</p></section>
{details}
<section class="cta2"><div class="cta2-in">
<div><h2>원하는 조건의 건물을 찾고 계신가요</h2><p>지역·용도·예산을 남기시면 공개 전 매물까지 선별해 먼저 안내합니다.</p><a href="{HOME}/28">매수 조건 등록</a></div>
<div><h2>건물 매각을 검토 중이신가요</h2><p>실거래·주변 시세를 바탕으로 매각가와 매각 전략을 무료로 검토해 드립니다.</p><a href="{HOME}/15">매각 상담 신청</a></div>
</div></section>
<p class="more"><a class="back bottom" href="/area/{GU_SLUG[gu]}/">{gu} 다른 매물 보기</a> · <a class="back bottom" href="/">전체 매물 목록</a></p>
</main>
"""
        p += foot()
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(p)

    # 아임웹 메인 '신규 매물' 칸이 읽어 가는 목록 데이터 (최신 등록순)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    feed = [{"no": it["no"], "title": it["title"], "sub": it["sub"], "area": it["area"],
             "price": won(it["price"]) + "원", "thumb": SITE + it["imgs"][0],
             "url": f"{SITE}/{it['no']}/"} for it in data]
    json.dump({"site": SITE + "/", "items": feed}, open(os.path.join(ROOT, "data", "listings.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    open(os.path.join(ROOT, "_headers"), "w", encoding="utf-8").write(
        "/data/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: public, max-age=300\n")

    # 매매 가이드
    all_guides = json.load(open(os.path.join(ROOT, "tools", "guides", "guides.json"), encoding="utf-8"))
    # draft: true 인 글은 /draft/<slug>/ 에만 만들고 목록·사이트맵에서 빼며 검색 제외(noindex) 처리 — 대표 확인용
    guides = [g for g in all_guides if not g.get("draft")]
    drafts = [g for g in all_guides if g.get("draft")]
    gdir = os.path.join(ROOT, "guide")
    shutil.rmtree(gdir, ignore_errors=True)
    guide_urls = [SITE + "/guide/"]
    og = SITE + data[0]["imgs"][0]
    gl = "".join(f'<a class="gcard" href="/guide/{g["slug"]}/"><h2>{e(g["h1"])}</h2><p>{e(g["lead"])}</p><span>읽어보기 →</span></a>' for g in guides)
    gi = page_head("꼬마빌딩·건물 매매 가이드 | 레아부동산", "꼬마빌딩·근생건물 매도와 매수 과정에서 확인할 서류, 가격, 임대차, 세금과 비용을 정리한 레아부동산 매매 가이드입니다.",
                   SITE + "/guide/", og, [crumbs([("레아부동산", HOME), ("매매 가이드", SITE + "/guide/")])])
    gi += f"""<section class="hero"><div class="wrap"><h1>매매 가이드</h1>
<p class="lead">건물을 사고팔 때 계약 전에 확인해야 할 내용을 정리했습니다.</p></div></section>
<main class="wrap"><div class="glist">{gl}</div>{CTA}</main>
""" + foot()
    os.makedirs(gdir, exist_ok=True)
    open(os.path.join(gdir, "index.html"), "w", encoding="utf-8").write(gi)
    for g in guides:
        url = f"{SITE}/guide/{g['slug']}/"
        guide_urls.append(url)
        body = open(os.path.join(ROOT, "tools", "guides", g["file"]), encoding="utf-8").read()
        art = {"@type": "Article", "headline": g["h1"], "description": g["desc"], "datePublished": g["date"],
               "dateModified": g["date"], "url": url, "inLanguage": "ko",
               "author": {"@type": "Person", "name": "길준희", "jobTitle": "개업공인중개사"},
               "publisher": {"@id": HOME + "/#agent"}, "mainEntityOfPage": url}
        gp = page_head(g["title"] + " · 레아부동산", g["desc"], url, og,
                       [art, crumbs([("레아부동산", HOME), ("매매 가이드", SITE + "/guide/"), (g["h1"], url)])])
        gp += f"""<main class="wrap guide">
<nav class="crumb" aria-label="현재 위치"><a href="/guide/">매매 가이드</a> › <span>{e(g['h1'])}</span></nav>
<article><h1>{e(g['h1'])}</h1><p class="glead">{e(g['lead'])}</p>
<p class="gmeta">레아공인중개사사무소 대표 공인중개사 길준희 · {g['date'].replace('-', '.')}</p>
<div class="gbody">{body}</div></article>
{CTA}
</main>
""" + foot()
        os.makedirs(os.path.join(gdir, g["slug"]), exist_ok=True)
        open(os.path.join(gdir, g["slug"], "index.html"), "w", encoding="utf-8").write(gp)

    ddir = os.path.join(ROOT, "draft")
    shutil.rmtree(ddir, ignore_errors=True)
    for g in drafts:
        body = open(os.path.join(ROOT, "tools", "guides", g["file"]), encoding="utf-8").read()
        url = f"{SITE}/draft/{g['slug']}/"
        gp = page_head("[검토용 초안] " + g["title"], g["desc"], url, og).replace(
            "<meta name=\"viewport\"", "<meta name=\"robots\" content=\"noindex,nofollow\">\n<meta name=\"viewport\"", 1)
        gp += f"""<main class="wrap guide">
<p class="gmeta" style="border:0;color:#a8885a">검토용 초안 · 공개 목록에 노출되지 않는 페이지입니다</p>
<article><h1>{e(g['h1'])}</h1><p class="glead">{e(g['lead'])}</p>
<p class="gmeta">레아공인중개사사무소 대표 공인중개사 길준희 · {g['date'].replace('-', '.')}</p>
<div class="gbody">{body}</div></article>
{CTA}
</main>
""" + foot()
        os.makedirs(os.path.join(ddir, g["slug"]), exist_ok=True)
        open(os.path.join(ddir, g["slug"], "index.html"), "w", encoding="utf-8").write(gp)

    urls = [SITE + "/"] + area_urls + guide_urls + [f"{SITE}/{it['no']}/" for it in data]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for it in data:
        lastmod[f"{SITE}/{it['no']}/"] = it.get("date", today)
    for g in guides:
        lastmod[f"{SITE}/guide/{g['slug']}/"] = g.get("date", today)
    if guides:
        lastmod[SITE + "/guide/"] = max(g.get("date", today) for g in guides)
    sm += "".join(f"<url><loc>{u}</loc>" + (f"<lastmod>{lastmod[u]}</lastmod>" if u in lastmod else "") + "</url>\n" for u in urls) + "</urlset>\n"
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write(sm)
    open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8").write(f"User-agent: *\nAllow: /\nDisallow: /admin/\nSitemap: {SITE}/sitemap.xml\n")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ".")
