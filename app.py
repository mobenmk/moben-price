#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مقایسه قیمت هوشمند - اجرا:  price   یا   price "redmi a13" """
import os, re, sys, json, time, random, threading, subprocess, statistics
from urllib.parse import quote, urljoin
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import requests
from bs4 import BeautifulSoup

DIR = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~/.moben_price"); os.makedirs(HOME, exist_ok=True)
CACHE = os.path.join(HOME, "cache.json"); TTL = 3 * 3600

UAS = [
 "Mozilla/5.0 (Linux; Android 13; SM-A135F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
 "Mozilla/5.0 (Linux; Android 12; Redmi Note 11) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
 "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Mobile Safari/537.36",
 "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
]
FA = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬", "01234567890123456789,")
ACC = "قاب کاور گلس محافظ کابل شارژر هندزفری هدفون پایه کیف بند آداپتور برچسب اسکین پد ایرپاد".split()

def norm(s):
    s = (s or "").translate(FA).replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").lower()
    return re.sub(r"\s+", " ", s).strip()

# ---------- پارسر هر سایت (هر نوع جدا) ----------
def p_digikala(r, q):
    out = []
    for p in r.json().get("data", {}).get("products", []):
        try:
            price = p["default_variant"]["price"]["selling_price"] // 10  # ریال -> تومان
            out.append((p["title_fa"], price, "https://www.digikala.com" + p["url"]["uri"]))
        except Exception:
            pass
    return out

def p_torob(r, q):
    out = []
    for p in r.json().get("results", []):
        price = p.get("price") or 0
        u = p.get("web_client_absolute_url") or ""
        if price > 0:
            out.append((p.get("name1") or p.get("name2") or "", int(price), urljoin("https://torob.com", u)))
    return out

def _ld(d, out, base):
    if isinstance(d, list):
        for x in d: _ld(x, out, base)
    elif isinstance(d, dict):
        t = d.get("@type")
        if t == "Product" or (isinstance(t, list) and "Product" in t):
            o = d.get("offers") or {}
            o = o[0] if isinstance(o, list) and o else o
            pr = o.get("price") or o.get("lowPrice") if isinstance(o, dict) else None
            try:
                pr = int(float(str(pr).translate(FA).replace(",", "")))
                if isinstance(o, dict) and o.get("priceCurrency") == "IRR": pr //= 10
                out.append((d.get("name", ""), pr, urljoin(base, d.get("url") or base)))
            except Exception:
                pass
            return
        for v in d.values():
            if isinstance(v, (list, dict)): _ld(v, out, base)

PRICE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{5,})\s*(تومان|ریال)")
def p_html(r, q):
    soup = BeautifulSoup(r.text, "html.parser"); out = []
    for s in soup.find_all("script", type="application/ld+json"):
        try: _ld(json.loads(s.string or ""), out, r.url)
        except Exception: pass
    if out: return out
    seen = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(r.url, a["href"])
        if href in seen: continue
        node = a
        for _ in range(5):
            node = node.parent
            if node is None or node.name in ("body", "html"): node = None; break
            ms = PRICE.findall(norm(node.get_text(" ")))
            if ms: break
        if node is None: continue
        prices = []
        for num, unit in ms:
            v = int(num.replace(",", ""))
            prices.append(v // 10 if unit == "ریال" else v)
        prices = [x for x in prices if x >= 10000]
        if not prices: continue
        title = ""
        for c in [h.get_text(" ", strip=True) for h in node.find_all(["h2", "h3", "h4"])] + \
                 [a.get("title", ""), a.get_text(" ", strip=True)] + [i.get("alt", "") for i in node.find_all("img")]:
            if len(c) > len(title) and len(c) < 200: title = c
        if len(title) < 6: continue
        seen.add(href); out.append((title, min(prices), href))
    return out

KINDS = {"digikala": p_digikala, "torob": p_torob, "html": p_html}
WOO = "/?s={q}&post_type=product"
SITES = [
 {"name": "دیجی‌کالا", "home": "https://www.digikala.com", "url": "https://api.digikala.com/v1/search/?q={q}", "kind": "digikala"},
 {"name": "ترب", "home": "https://torob.com", "url": "https://api.torob.com/v4/base-product/search/?page=0&sort=popularity&size=24&query={q}&q={q}&source=next", "kind": "torob"},
 {"name": "ایمالز", "home": "https://emalls.ir", "url": "https://emalls.ir/جستجو~q~{q}", "kind": "html"},
 {"name": "تکنولایف", "home": "https://www.technolife.com", "url": "https://www.technolife.com/product/list/search?query={q}", "kind": "html"},
 {"name": "آوانید", "home": "https://avanid.com", "url": "https://avanid.com" + WOO, "kind": "html"},
 {"name": "گوشی‌شاپ", "home": "https://gooshishop.com", "url": "https://gooshishop.com/search?q={q}", "kind": "html"},
 {"name": "استپ موبایل", "home": "https://stepmobile.ir", "url": "https://stepmobile.ir" + WOO, "kind": "html"},
 {"name": "جیتل", "home": "https://jetel.ir", "url": "https://jetel.ir" + WOO, "kind": "html"},
 {"name": "کالاوما", "home": "https://kalaoma.com", "url": "https://kalaoma.com" + WOO, "kind": "html"},
 {"name": "تکنوسان", "home": "https://technosun.ir", "url": "https://technosun.ir" + WOO, "kind": "html"},
 {"name": "فرفره", "home": "https://farfareh.com", "url": "https://farfareh.com" + WOO, "kind": "html"},
 {"name": "موبونیو", "home": "https://mobonio.com", "url": "https://mobonio.com" + WOO, "kind": "html"},
]

# ---------- هوش: فیلتر ربط به جستجو ----------
def relevant(title, q):
    t, qq = norm(title), norm(q)
    if not (all(w in t or w in t.replace(" ", "") for w in qq.split()) or qq.replace(" ", "") in t.replace(" ", "")):
        return False
    if any(w in t for w in ACC) and not any(w in qq for w in ACC):
        return False
    return True

STATE = {"msg": "", "done": True, "results": [], "report": []}

def load():
    try: return json.load(open(CACHE, encoding="utf-8"))
    except Exception: return {}

def search(q, n=5, force=False):
    key, cache = norm(q), load()
    if not force and key in cache and time.time() - cache[key]["t"] < TTL:
        STATE.update(done=True, msg="از حافظه (کمتر از ۳ ساعت پیش)", results=cache[key]["r"], report=cache[key]["rep"]); return
    STATE.update(done=False, results=[], report=[])
    found, report = [], []
    for i, s in enumerate(SITES):
        STATE["msg"] = f"در حال بررسی {s['name']} ({i + 1}/{len(SITES)}) ..."
        time.sleep(random.uniform(1.0, 3.0))  # مکث انسانی
        try:
            se = requests.Session()
            se.headers.update({"User-Agent": random.choice(UAS), "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
                               "Accept": "application/json, text/plain, */*" if s["kind"] != "html" else "text/html,application/xhtml+xml,*/*;q=0.8"})
            if s["kind"] == "html":
                se.get(s["home"], timeout=15); time.sleep(random.uniform(0.8, 2.0))  # اول صفحه‌ی اصلی، بعد جستجو
            r = se.get(s["url"].format(q=quote(q)), headers={"Referer": s["home"] + "/"}, timeout=20)
            r.raise_for_status()
            items = [(t, p, u) for t, p, u in KINDS[s["kind"]](r, q) if relevant(t, q)]
            report.append(f"{s['name']}: {len(items)} نتیجه")
            for t, p, u in items: found.append({"site": s["name"], "title": t, "price": p, "url": u})
        except Exception as e:
            report.append(f"{s['name']}: خطا ({type(e).__name__})")
    if len(found) >= 4:  # حذف قیمت‌های پرت (مثلاً قاب که قاطی شده)
        med = statistics.median(x["price"] for x in found)
        if not any(w in norm(q) for w in ACC): found = [x for x in found if x["price"] >= med * 0.4]
    best = {}
    for x in found:
        if x["site"] not in best or x["price"] < best[x["site"]]["price"]: best[x["site"]] = x
    res = sorted(best.values(), key=lambda x: x["price"])[:n]
    cache[key] = {"t": time.time(), "r": res, "rep": report}
    try: json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass
    STATE.update(done=True, msg="تموم شد", results=res, report=report)

PAGE = """<!doctype html><html lang=fa dir=rtl><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>مقایسه قیمت</title><style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;color:#eee;font-family:system-ui,Tahoma,sans-serif;padding:18px;background:radial-gradient(circle at 15% 0,#0b3d2b 0,#050505 55%) fixed}
.g{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-radius:22px;padding:16px;margin:12px auto;max-width:560px}
h1{text-align:center;font-size:20px;margin:8px 0}input,button{font:inherit;border-radius:14px;border:1px solid rgba(255,255,255,.18);padding:13px;width:100%;background:rgba(0,0,0,.45);color:#fff}
button{background:#1fd17a;color:#04140c;font-weight:700;margin-top:10px;border:0}.p{color:#1fd17a;font-size:19px;font-weight:700}.s{opacity:.7;font-size:13px}a{color:#9ff;text-decoration:none}
</style><h1>🛒 مقایسه‌ی هوشمند قیمت</h1><div class=g><input id=q placeholder="مثلاً: Redmi A13 یا قاب گوشی سامسونگ"><button onclick=go()>جستجو</button></div>
<div class=g id=st style=display:none></div><div id=out></div><script>
const $=i=>document.getElementById(i);async function go(){const q=$('q').value.trim();if(!q)return;$('out').innerHTML='';$('st').style.display='block';$('st').textContent='شروع شد...';
await fetch('/api/search?q='+encodeURIComponent(q));const t=setInterval(async()=>{const d=await (await fetch('/api/status')).json();$('st').textContent=d.msg;
if(d.done){clearInterval(t);$('out').innerHTML=d.results.length?d.results.map((x,i)=>`<div class=g><div class=s>#${i+1} · ${x.site}</div><div>${x.title}</div><div class=p>${x.price.toLocaleString('fa-IR')} تومان</div><a href="${x.url}" target=_blank>رفتن به سایت ↗</a></div>`).join(''):'<div class=g>چیزی پیدا نشد.</div>';
$('out').innerHTML+='<div class="g s">'+d.report.join('<br>')+'</div>'}},800)}</script>"""

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ct):
        b = body.encode("utf-8"); self.send_response(200); self.send_header("Content-Type", ct + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith("/api/search"):
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(self.path).query).get("q", [""])[0]
            if q and STATE["done"]:
                STATE.update(done=False, msg="شروع شد...", results=[], report=[]); threading.Thread(target=search, args=(q,), daemon=True).start()
            self.send("{}", "application/json")
        elif self.path.startswith("/api/status"): self.send(json.dumps(STATE, ensure_ascii=False), "application/json")
        else: self.send(PAGE, "text/html")

def main():
    a = sys.argv[1:]
    if a and a[0] == "update":
        subprocess.call(["git", "-C", DIR, "pull"]); return
    if a:
        search(" ".join(a), force=True)
        for i, x in enumerate(STATE["results"], 1): print(f"{i}) {x['price']:,} تومان | {x['site']}\n   {x['title']}\n   {x['url']}")
        print("\n" + "\n".join(STATE["report"])); return
    port = 8080
    while True:
        try: srv = ThreadingHTTPServer(("127.0.0.1", port), H); break
        except OSError: port += 1
    url = f"http://127.0.0.1:{port}"
    print("برنامه بالا اومد. اگه خودش باز نشد این آدرس رو توی مرورگر بزن:\n" + url + "\nبرای خروج: Ctrl+C")
    try: subprocess.Popen(["termux-open-url", url], stderr=subprocess.DEVNULL)
    except Exception: pass
    srv.serve_forever()

if __name__ == "__main__":
    main()
