"""One-off probe: can GitHub's servers read Worten, and what does a product page hold?"""
import gzip, json, os, re, sys, time
import requests

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept-Language": "pt-PT,pt;q=0.9"})
OUT = "probe"
os.makedirs(OUT, exist_ok=True)
log = []

def get(url):
    t = time.time()
    try:
        r = S.get(url, timeout=30)
        log.append(f"{r.status_code} {len(r.content)}B {time.time()-t:.1f}s {url}")
        return r
    except Exception as e:
        log.append(f"ERR {e!r} {url}")
        return None

r = get("https://www.worten.pt/robots.txt")
idx = get("https://www.worten.pt/_/sitemap/sitemap_index_wortenpt.xml")
maps = re.findall(r"<loc>([^<]+)</loc>", idx.text) if idx is not None else []
log.append(f"sitemaps in index: {len(maps)}")
counts = {}
for u in maps[:3] + maps[len(maps)//2:len(maps)//2+2] + maps[-2:]:
    sm = get(u)
    if sm is None:
        continue
    body = sm.content
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    locs = re.findall(rb"<loc>([^<]+)</loc>", body)
    prod = [l.decode() for l in locs if b"/produtos/" in l]
    counts[u] = (len(locs), len(prod))
    with open(f"{OUT}/sample_urls.txt", "a") as f:
        f.write("\n".join(prod[:40]) + "\n")
log.append("sitemap counts (all, produtos): " + json.dumps(counts))

for i, u in enumerate([
    "https://www.worten.pt/produtos/portatil-hp-laptop-15-fc1022npx-15-6-amd-ryzen-5-7520u-ram-8-gb-256-gb-ssd-amd-radeon-610m-graphics-8900816",
    "https://www.worten.pt/produtos/portatil-hp-elitebook-840-g6-i5-8365u-16gb-512gb-ssd-bt-recondicionado-como-novo-mrkean-7720140620777",
]):
    p = get(u)
    if p is not None:
        open(f"{OUT}/product_{i}.html", "w").write(p.text)
        log.append(f"product {i}: ld+json={'application/ld+json' in p.text} next={'__NEXT_DATA__' in p.text} nuxt={'__NUXT__' in p.text} apollo={'APOLLO' in p.text}")
    time.sleep(1)

open(f"{OUT}/log.txt", "w").write("\n".join(log) + "\n")
print("\n".join(log))
