#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اجرا: ghimat   |   آپدیت: ghimat update"""
import os, sys, json, subprocess
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import requests

DIR = os.path.dirname(os.path.abspath(__file__))
S = requests.Session()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, body, ct):
        b = body.encode("utf-8"); self.send_response(200)
        self.send_header("Content-Type", ct + "; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/proxy":
            q = parse_qs(u.query)
            try:
                url = q.get("url", [""])[0]
                if not url.startswith(("http://", "https://")): raise ValueError("bad")
                r = S.get(url, headers=json.loads(q.get("h", ["{}"])[0]), timeout=20)
                res = {"status": r.status_code, "data": r.text}
            except Exception as e:
                res = {"status": 0, "data": "", "error": type(e).__name__}
            self.out(json.dumps(res, ensure_ascii=False), "application/json")
        else:
            self.out(open(os.path.join(DIR, "index.html"), encoding="utf-8").read(), "text/html")

def main():
    if sys.argv[1:2] == ["update"]:
        subprocess.call(["git", "-C", DIR, "pull"]); return
    port = 8080
    while True:
        try: srv = ThreadingHTTPServer(("127.0.0.1", port), H); break
        except OSError: port += 1
    url = f"http://127.0.0.1:{port}"
    print("برنامه بالا اومد. اگه خودش باز نشد این آدرس رو توی کروم بزن:\n" + url + "\nبرای خروج: Ctrl+C")
    try: subprocess.Popen(["termux-open-url", url], stderr=subprocess.DEVNULL)
    except Exception: pass
    srv.serve_forever()

if __name__ == "__main__":
    main()
