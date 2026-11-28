"""Usage:
  python cli.py "بدي احجز ملعب بادل بكرا الساعة 7 المسا بالمزة، نحنا 4"
  python cli.py --serve [--port 8000]          # POST /message {"message": "..."}
  options: --now "2026-11-26 10:00" (fake 'current time'), --llm (use Anthropic API if ANTHROPIC_API_KEY is set)
"""
import argparse
import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

from fitcircle.data import DAMASCUS_TZ
from fitcircle.service import handle_message


def parse_now(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=DAMASCUS_TZ) if s else None


def serve(port, use_llm):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._send(200, {"ok": True})

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", 0))
                msg = json.loads(self.rfile.read(n))["message"]
                self._send(200, handle_message(msg, use_llm=use_llm))
            except Exception as e:
                self._send(400, {"error": str(e)})

    print(f"FitCircle assistant on http://localhost:{port}  (POST /message)")
    HTTPServer(("", port), H).serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("message", nargs="?")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--now")
    ap.add_argument("--llm", action="store_true")
    a = ap.parse_args()
    if a.serve:
        serve(a.port, a.llm)
    elif a.message:
        out = handle_message(a.message, parse_now(a.now), a.llm)
        print(json.dumps({k: out[k] for k in ("request", "assumptions", "status")}, ensure_ascii=False, indent=2))
        print("\nREPLY:\n" + out["reply"])
    else:
        ap.print_help()
