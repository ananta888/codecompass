import http.server, re, hashlib,base64,os,urllib.parse,shutil
from pathlib import Path
PAGE_PATH=Path("/app/index.html")
GZIP_PATH=Path("/app/index.html.gz")
PAGE=PAGE_PATH.read_bytes()
HASHES=["'sha256-"+base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode()+"'" for m in re.finditer(rb"<script(?:\s[^>]*)?>(.*?)</script>",PAGE,re.I|re.S)]
CSP="default-src 'none'; script-src 'self' 'wasm-unsafe-eval' "+" ".join(HASHES)+"; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; connect-src 'self' blob: https://openrouter.ai https://api.deepseek.com https://api.typesafe.ai; img-src 'self' data: blob:; media-src 'self' blob: data:; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-src 'self' https://keycloak.ananta.de; frame-ancestors 'none'; form-action 'self';"
del PAGE
class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def serve(self,head=False):
        path=urllib.parse.urlsplit(self.path).path
        if not path.startswith("/codecompass/") or path.startswith("/codecompass/api/"):
            self.send_error(404);return
        if path.startswith("/codecompass/wiki/"):
            m=re.fullmatch(r"/codecompass/wiki/current/(manifest\.json|part-[0-9]{5}\.json)",path)
            if not m:self.send_error(404);return
            root=Path(os.environ.get("CC_WIKI_ROOT","/app/wiki")).resolve()
            f=(root/m.group(1)).resolve()
            if f.parent!=root or not f.is_file():self.send_error(404);return
            self.send_response(200);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(f.stat().st_size));self.send_header("Cache-Control","no-cache");self.send_header("X-Content-Type-Options","nosniff");self.end_headers()
            if not head:
                with f.open("rb") as stream:shutil.copyfileobj(stream,self.wfile,65536)
            return
        compressed=GZIP_PATH.is_file() and "gzip" in self.headers.get("Accept-Encoding","").lower()
        path=GZIP_PATH if compressed else PAGE_PATH
        self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(path.stat().st_size))
        self.send_header("Vary","Accept-Encoding")
        if compressed:self.send_header("Content-Encoding","gzip")
        self.send_header("Content-Security-Policy",CSP);self.send_header("Permissions-Policy","camera=(), microphone=(), display-capture=(), geolocation=()")
        self.send_header("X-Content-Type-Options","nosniff");self.send_header("X-Frame-Options","DENY");self.send_header("Referrer-Policy","no-referrer");self.send_header("Cache-Control","no-cache")
        self.end_headers()
        if not head:
            with path.open("rb") as f:shutil.copyfileobj(f,self.wfile,65536)
    def do_GET(self):self.serve()
    def do_HEAD(self):self.serve(True)
http.server.ThreadingHTTPServer(("0.0.0.0",8080),Web).serve_forever()
