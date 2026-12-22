"""검색엔진에 새로 생기거나 바뀐 페이지 주소를 알린다(IndexNow).

사용법: python3 tools/indexnow.py <이전 커밋> [--dry-run]
- 공용 접수처(api.indexnow.org)로 보내면 네이버·빙 등 참여 검색엔진에 함께 공유된다. 구글은 참여하지 않는다.
- 이전 커밋이 없거나 'all'이면 사이트맵 전체를 보낸다. 인증 파일이 새로 생긴 경우도 전체를 보낸다.
- 내려간 매물 주소도 보내서 검색엔진이 삭제를 알게 한다.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "listing.rhea-realty.com"
SITE = "https://" + HOST
ENDPOINT = "https://api.indexnow.org/indexnow"
UA = {"User-Agent": "Mozilla/5.0 (compatible; rhea-listing-indexnow)"}


def find_key():
    for f in sorted(os.listdir(ROOT)):
        if re.fullmatch(r"[0-9a-f]{32}\.txt", f):
            return f[:-4]
    sys.exit("인증 파일(<키>.txt)이 없습니다.")


def sitemap_urls():
    return re.findall(r"<loc>(.*?)</loc>", open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read())


def changed_urls(before, key):
    if not before or before == "all" or set(before) == {"0"}:
        return sitemap_urls()
    r = subprocess.run(["git", "diff", "--no-renames", "--name-status", before, "HEAD"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        return sitemap_urls()
    urls = []
    for line in r.stdout.splitlines():
        status, path = line.split("\t", 1)
        if path == key + ".txt" and status == "A":
            return sitemap_urls()
        if path == "index.html":
            urls.append(SITE + "/")
        elif re.fullmatch(r"(\d{4}|(area|guide)(/[^/]+)?)/index\.html", path):
            urls.append(f"{SITE}/{path[:-len('index.html')]}")
    return urls


def live(path):
    req = urllib.request.Request(f"{SITE}/{path}?v={int(time.time())}", headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def wait_deploy(key, minutes=10):
    """Cloudflare 배포가 끝나 인증 파일과 목록이 최신이 될 때까지 기다린다."""
    files = [key + ".txt", "sitemap.xml", "data/listings.json"]
    want = {f: open(os.path.join(ROOT, f), "rb").read().strip() for f in files}
    end = time.time() + minutes * 60
    time.sleep(60)
    while time.time() < end:
        try:
            if all(live(f).strip() == want[f] for f in files):
                return True
            print("배포 대기 중")
        except (urllib.error.URLError, TimeoutError) as ex:
            print("배포 대기 중:", ex)
        time.sleep(20)
    return False


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    key = find_key()
    urls = changed_urls(args[0] if args else "all", key)
    print(f"알릴 주소 {len(urls)}개")
    print("\n".join(urls))
    if not urls or "--dry-run" in sys.argv:
        return
    if not wait_deploy(key):
        print("::warning::배포 확인이 안 돼 이번 알림은 보내지 않았습니다.")
        return
    body = json.dumps({"host": HOST, "key": key, "keyLocation": f"{SITE}/{key}.txt", "urlList": urls}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={**UA, "Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("접수 완료: 응답", r.status)
    except urllib.error.HTTPError as ex:
        print(f"::warning::접수 실패: 응답 {ex.code} {ex.read()[:300]!r}")
    except (urllib.error.URLError, TimeoutError) as ex:
        print("::warning::접수 실패:", ex)


if __name__ == "__main__":
    main()
