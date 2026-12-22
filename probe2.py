"""Probe: which shops let an automated program read product pages, and what robots.txt allows."""
import gzip, json, re, time, urllib.robotparser
import requests

UA = "Mozilla/5.0 (compatible; deals-probe/0.1; personal price check)"
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept-Language": "pt-PT,pt;q=0.9"})
SHOPS = {
    "fnac": "https://www.fnac.pt",
    "darty": "https://www.darty.pt",
    "radiopopular": "https://www.radiopopular.pt",
    "pcdiga": "https://www.pcdiga.com",
    "kuantokusta": "https://www.kuantokusta.pt",
}
KNOWN = {
    "darty": "https://www.darty.pt/products/computador-portatil-hp-15-fc1018npx-15-6-amd-ryzen-5-7520u-8gb-512gb-ssd-0826581252801",
    "pcdiga": "https://www.pcdiga.com/imagem-e-som/monitores/monitores/monitor-aoc-gaming-25g4zr-fast-ips-w-led-24-5-fhd-16-9-260hz-oc-vesa-adaptive-sync-25g4zr-4038986143462",
}
MARKS = ["just a moment", "cf_chl", "captcha", "datadome", "perimeterx", "_incapsula", "akamai", "access denied", "px-captcha"]
out = {}

def get(url):
    try:
        r = S.get(url, timeout=30)
        body = r.content
        if body[:2] == b"\x1f\x8b":
            body = gzip.decompress(body)
        return r.status_code, body.decode("utf-8", "replace")
    except Exception as e:
        return "ERR", repr(e)

for name, base in SHOPS.items():
    info = {}
    st, robots = get(base + "/robots.txt")
    info["robots_status"] = st
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots.splitlines() if st == 200 else [])
    sitemaps = re.findall(r"(?im)^sitemap:\s*(\S+)", robots) if st == 200 else []
    info["sitemaps"] = sitemaps[:5]
    info["disallow_sample"] = re.findall(r"(?im)^disallow:\s*(\S+)", robots)[:25] if st == 200 else []
    url = KNOWN.get(name)
    # find a product URL from the sitemap(s)
    for sm in sitemaps[:3]:
        if url:
            break
        s2, xml = get(sm)
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
        if locs and all(l.endswith(".xml") or ".xml" in l for l in locs[:5]):
            kids = [l for l in locs if re.search(r"prod|product|artigo|item", l, re.I)] or locs
            s3, xml2 = get(kids[0])
            locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml2)
            info["child_sitemap"] = kids[0]
        info["sitemap_urls_seen"] = len(locs)
        cands = [l for l in locs if not l.endswith(".xml")]
        if cands:
            url = cands[len(cands) // 2]
    info["product_url"] = url
    if url:
        info["robots_allows_product"] = rp.can_fetch(UA, url)
        st, html = get(url)
        low = html.lower()
        info["product_status"] = st
        info["product_bytes"] = len(html)
        info["blocked_marks"] = [m for m in MARKS if m in low]
        info["ld_json"] = "application/ld+json" in low
        info["price_in_html"] = bool(re.search(r'"price"\s*:\s*"?\d', html)) or bool(re.search(r"\d+,\d\d\s*€|€\s*\d+,\d\d", html))
        info["stock_words"] = [w for w in ["instock", "outofstock", "em stock", "disponível", "esgotado", "levantamento", "loja"] if w in low][:7]
    out[name] = info
    time.sleep(2)

open("probe/shops.json", "w").write(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
