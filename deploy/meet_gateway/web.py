import http.server, re, hashlib,base64,os,urllib.parse
from pathlib import Path
PAGE=Path("/app/index.html").read_bytes()
HASHES=["'sha256-"+base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode()+"'" for m in re.finditer(rb"<script(?:\s[^>]*)?>(.*?)</script>",PAGE,re.I|re.S)]
CSP="default-src 'none'; script-src 'self' 'wasm-unsafe-eval' "+" ".join(HASHES)+"; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; connect-src 'self' https://openrouter.ai https://api.deepseek.com https://api.typesafe.ai; img-src 'self' data: blob:; media-src 'self' blob: data:; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self';"
class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def serve(self,head=False):
        path=urllib.parse.urlsplit(self.path).path
        if not path.startswith("/codecompass/") or path.startswith("/codecompass/api/"):
            self.send_error(404);return
        self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(PAGE)))
        self.send_header("Content-Security-Policy",CSP);self.send_header("Permissions-Policy","camera=(), microphone=(), display-capture=(), geolocation=()")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY");self.send_header("Referrer-Policy","no-referrer");self.send_header("Cache-Control","no-cache")
        self.end_headers()
        if not head:self.wfile.write(PAGE)
    def do_GET(self):self.serve()
    def do_HEAD(self):self.serve(True)
http.server.ThreadingHTTPServer(("0.0.0.0",8080),Web).serve_forever()
