#!/usr/bin/env python3
"""Small, server-side CodeCompass BFF. No local inference and no paid fallback."""
import base64, datetime, hashlib, hmac, http.cookies, http.server, json, os, secrets, sqlite3, threading, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ORIGIN = "https://webrtc.ananta.de"
PREFIX = "/codecompass/api"
ISSUER = "https://keycloak.ananta.de/realms/ananta"
CLIENT = "codecompass-browser"
AUDIENCE = "codecompass-api"
CALLBACK = ORIGIN + PREFIX + "/auth/callback"
MODEL = "fish-audio/s3-pro:free"
VOICES = {"a569d5af70c04cc1a8228ed3116de8a9","88b185f908c04ebea8b6ff642c8fea82","baec97cc8d8044099a24bddb3ddacbd3"}
ROLES = {"guest","user","teacher","premium","admin"}
DATA = Path(os.environ.get("CC_DATA_DIR","/data"))
SECRET_DIR = Path(os.environ.get("CC_SECRET_DIR","/run/cc-secrets"))
DEFAULTS = {"fish_enabled":False,"factor":5,"user_requests":20,"group_requests":50,"global_requests":100,"user_chars":6000,"group_chars":20000,"global_chars":40000,"user_parallel":1,"group_parallel":2,"global_parallel":3,"daily_microusd":1000000,"monthly_microusd":10000000,"user_daily_microusd":100000,"group_daily_microusd":300000}
MAX_BODY = 16384
LOCK = threading.RLock()
PENDING = {}
SESSIONS = {}
REQUEST_LIMIT = threading.BoundedSemaphore(12)

class APIError(Exception):
    def __init__(self,status,code): self.status=status; self.code=code

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
HTTP=urllib.request.build_opener(NoRedirect)
def upstream(url, *, data=None, headers=None, timeout=12, max_bytes=1024*1024):
    req=urllib.request.Request(url,data=data,headers=headers or {})
    try:
        with HTTP.open(req,timeout=timeout) as r:
            body=r.read(max_bytes+1)
            if len(body)>max_bytes: raise APIError(502,"upstream_response_too_large")
            return body,r.headers.get_content_type()
    except urllib.error.HTTPError as e:
        if e.code in (401,403,429): raise APIError(e.code,"upstream_unavailable")
        raise APIError(502,"upstream_unavailable")
    except (OSError,ValueError):
        raise APIError(502,"upstream_unavailable")

def secret(name):
    try:
        s=(SECRET_DIR/name).read_text().strip()
        if not s or len(s)>4096 or any(c.isspace() for c in s): return None
        return s
    except OSError: return None

def cfg():
    p=DATA/"config.json"
    if not p.exists(): return dict(DEFAULTS)
    return validate_config(json.loads(p.read_text()))

def validate_config(c):
    if not isinstance(c,dict) or set(c)!=set(DEFAULTS): raise APIError(422,"invalid_config")
    if type(c["fish_enabled"]) is not bool: raise APIError(422,"invalid_config")
    for k,v in c.items():
        if k=="fish_enabled":continue
        if type(v) is not int or v<0 or v>1000000000:raise APIError(422,"invalid_config")
    if not 1<=c["factor"]<=20:raise APIError(422,"invalid_config")
    if any(c[x]>8 for x in ("user_parallel","group_parallel","global_parallel")):raise APIError(422,"invalid_config")
    # Owner-authorized fixed ceilings are never enlarged by a web request.
    if c["daily_microusd"]>1000000 or c["monthly_microusd"]>10000000:raise APIError(422,"owner_budget_ceiling")
    if c["user_daily_microusd"]>c["daily_microusd"] or c["group_daily_microusd"]>c["daily_microusd"]:raise APIError(422,"invalid_cost_limit")
    return c

def db():
    conn=sqlite3.connect(DATA/"gateway.sqlite3",timeout=8,isolation_level=None)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init():
    DATA.mkdir(parents=True,exist_ok=True)
    with db() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS usage(id TEXT PRIMARY KEY, day TEXT NOT NULL, month TEXT NOT NULL, subject TEXT NOT NULL, chars INTEGER NOT NULL, reserved INTEGER NOT NULL, active_until REAL NOT NULL, provider TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS usage_groups(id TEXT NOT NULL, group_id TEXT NOT NULL, PRIMARY KEY(id,group_id));
        CREATE TABLE IF NOT EXISTS profiles(subject TEXT NOT NULL, dataset TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(subject,dataset));""")
        c.execute("CREATE INDEX IF NOT EXISTS usage_day_subject ON usage(day,subject)")
        c.execute("CREATE INDEX IF NOT EXISTS usage_month ON usage(month)")
        c.execute("CREATE INDEX IF NOT EXISTS usage_group_idx ON usage_groups(group_id,id)")

def groups_for(claim):
    g=claim.get("groups",[])
    return sorted(set(["all-authenticated"]+[x for x in g if isinstance(x,str) and 0<len(x)<=200][:30]))

def reserve(subject,groups,chars,microcost,provider,c):
    date=datetime.datetime.now(datetime.timezone.utc)
    day=date.date().isoformat();month=day[:7];now=time.time();rid=secrets.token_hex(16)
    conn=db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        def agg(where,args):
            return conn.execute("SELECT COUNT(*),COALESCE(SUM(chars),0),COALESCE(SUM(reserved),0),COALESCE(SUM(active_until>?),0) FROM usage WHERE "+where,(now,*args)).fetchone()
        def checked(a,prefix,cost_cap):
            n,ch,cost,parallel=a
            if (n+1>c[prefix+"_requests"] or ch+chars>c[prefix+"_chars"] or parallel+1>c[prefix+"_parallel"] or cost+microcost>cost_cap):raise APIError(429,"budget_or_parallel_limit")
        checked(agg("day=?",(day,)),"global",c["daily_microusd"])
        checked(agg("day=? AND subject=?",(day,subject)),"user",c["user_daily_microusd"])
        for g in groups:
            checked(agg("day=? AND id IN (SELECT id FROM usage_groups WHERE group_id=?)",(day,g)),"group",c["group_daily_microusd"])
        if conn.execute("SELECT COALESCE(SUM(reserved),0) FROM usage WHERE month=?",(month,)).fetchone()[0]+microcost>c["monthly_microusd"]:raise APIError(429,"monthly_cost_limit")
        conn.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?)",(rid,day,month,subject,chars,microcost,now+90,provider))
        conn.executemany("INSERT INTO usage_groups VALUES(?,?)",[(rid,g) for g in groups])
        conn.commit();return rid
    except BaseException:conn.rollback();raise
    finally:conn.close()

def finish(rid):
    with db() as c:c.execute("UPDATE usage SET active_until=0 WHERE id=?",(rid,))

def speech_body(value):
    if not isinstance(value,dict) or set(value)!={"input","speed","voice","model","response_format"}:raise APIError(422,"invalid_speech_request")
    text=value["input"]; speed=value["speed"]
    if not isinstance(text,str) or not 1<=len(text)<=1200 or len(text.encode())>4800:raise APIError(422,"invalid_speech_input")
    if type(speed) not in (int,float) or not 0.7<=speed<=1.3:raise APIError(422,"invalid_speed")
    if not isinstance(value["voice"],str) or value["voice"] not in VOICES or value["model"]!=MODEL or value["response_format"]!="mp3":raise APIError(422,"invalid_free_model_or_voice")
    return {**value,"provider":{"only":["fish-audio"],"allow_fallbacks":False}}

def fish(body):
    key=secret("openrouter.key")
    if not key:raise APIError(503,"community_key_unconfigured")
    # Exact model and sole provider only. Never accept client-controlled URL or fallback.
    raw,ctype=upstream("https://openrouter.ai/api/v1/audio/speech",data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key},timeout=30,max_bytes=16000000)
    if ctype not in ("audio/mpeg","audio/mp3","application/octet-stream") or not raw:raise APIError(502,"invalid_audio")
    return raw

def kc_post(endpoint,data):
    key=secret("keycloak-client.key")
    if not key:raise APIError(503,"identity_unconfigured")
    body=urllib.parse.urlencode({**data,"client_id":CLIENT,"client_secret":key}).encode()
    raw,ctype=upstream(ISSUER+"/protocol/openid-connect/"+endpoint,data=body,headers={"Content-Type":"application/x-www-form-urlencoded"},max_bytes=MAX_BODY)
    return json.loads(raw)

def token_claim(token):
    claims=kc_post("token/introspect",{"token":token})
    aud=claims.get("aud",[])
    if isinstance(aud,str):aud=[aud]
    if not claims.get("active") or claims.get("iss")!=ISSUER or not isinstance(aud,list) or AUDIENCE not in aud or claims.get("azp")!=CLIENT or not isinstance(claims.get("sub"),str) or not isinstance(claims.get("exp"),(float,int)) or claims["exp"]<=time.time():raise APIError(401,"invalid_session")
    roles=claims.get("resource_access",{}).get(AUDIENCE,{}).get("roles",[])
    claims["cc_roles"]=sorted(ROLES.intersection(roles)) if isinstance(roles,list) else []
    return claims

def prune():
    now=time.time()
    for dic in (PENDING,SESSIONS):
        for k in list(dic):
            if dic[k]["expires"]<now:dic.pop(k,None)

def cookie_value(header,name):
    try:
        c=http.cookies.SimpleCookie();c.load(header or "");return c[name].value if name in c else None
    except http.cookies.CookieError:return None

def cookie(name,value,path,max_age):
    return f"{name}={value}; Path={path}; Max-Age={max_age}; HttpOnly; Secure; SameSite=Lax"

def profile_payload(value):
    # Profile state has its own strict schema; never accept arbitrary browser storage.
    if not isinstance(value,dict) or set(value)!={"levels","skills","quiz"}:raise APIError(422,"invalid_profile")
    if not all(isinstance(value[k],dict) and len(value[k])<=1000 for k in value):raise APIError(422,"invalid_profile")
    def valid_key(k):return isinstance(k,str) and 1<=len(k)<=200 and all(32<=ord(x)<127 for x in k) and not any(x in k.lower() for x in ("token","secret","password","api_key","apikey"))
    for v in value.values():
        if not all(valid_key(k) for k in v):raise APIError(422,"invalid_profile_key")
    if any(type(x) is not int or not 1<=x<=5 for x in value["levels"].values()):raise APIError(422,"invalid_level")
    if any(not isinstance(x,list) or len(x)>40 or any(not isinstance(z,str) or not valid_key(z) for z in x) for x in value["skills"].values()):raise APIError(422,"invalid_skills")
    if any(type(x) is not int or not 0<=x<=100000 for x in value["quiz"].values()):raise APIError(422,"invalid_quiz")
    return value

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    server_version="CodeCompass"
    def log_message(self,*args):pass
    def setup(self):super().setup();self.connection.settimeout(45)
    def reply(self,status,raw,ctype="application/json",headers=()):
        if isinstance(raw,dict):raw=json.dumps(raw,separators=(",",":")).encode()
        self.send_response(status);self.send_header("Content-Type",ctype);self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Connection","close")
        for k,v in headers:self.send_header(k,v)
        self.end_headers();self.wfile.write(raw);self.close_connection=True
    def redirect(self,path,headers=()):self.reply(303,b"",headers=[("Location",path),*headers])
    def body(self):
        if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/json":raise APIError(415,"json_required")
        try:n=int(self.headers.get("Content-Length",""))
        except ValueError:raise APIError(411,"length_required")
        if not 0<n<=MAX_BODY:raise APIError(413,"request_too_large")
        try:return json.loads(self.rfile.read(n))
        except (ValueError,UnicodeError):raise APIError(400,"invalid_json")
    def require_origin(self):
        if self.headers.get("Origin")!=ORIGIN:raise APIError(403,"origin_denied")
    def session(self,required=True):
        sid=cookie_value(self.headers.get("Cookie"),"cc_session")
        with LOCK:
            prune();entry=SESSIONS.get(sid) if sid else None
        if not entry:
            if required:raise APIError(401,"login_required")
            return None
        return token_claim(entry["token"])
    def dispatch(self,method):
        url=urllib.parse.urlsplit(self.path);path=url.path
        if method=="GET" and path==PREFIX+"/health":
            self.reply(200,{"service":"codecompass-api","status":"ready","fish":{"configured":bool(secret("openrouter.key")),"enabled":cfg()["fish_enabled"] and bool(secret("openrouter.key"))},"identity_configured":bool(secret("keycloak-client.key"))});return
        if method=="GET" and path==PREFIX+"/auth/login":
            if not secret("keycloak-client.key"):raise APIError(503,"identity_unconfigured")
            verifier=secrets.token_urlsafe(64);state=secrets.token_urlsafe(32)
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            with LOCK:
                prune()
                if len(PENDING)>=256:raise APIError(429,"login_busy")
                PENDING[state]={"verifier":verifier,"expires":time.time()+300}
            params=urllib.parse.urlencode({"client_id":CLIENT,"response_type":"code","scope":"openid","redirect_uri":CALLBACK,"state":state,"code_challenge":challenge,"code_challenge_method":"S256"})
            self.redirect(ISSUER+"/protocol/openid-connect/auth?"+params,[("Set-Cookie",cookie("cc_state",state,PREFIX+"/auth/",300))]);return
        if method=="GET" and path==PREFIX+"/auth/callback":
            q=urllib.parse.parse_qs(url.query);state=q.get("state",[""])[0];code=q.get("code",[""])[0]
            witness=cookie_value(self.headers.get("Cookie"),"cc_state")
            if not witness or not hmac.compare_digest(witness,state) or not code or len(code)>2048:raise APIError(403,"oauth_state_invalid")
            with LOCK:
                prune();entry=PENDING.pop(state,None)
            if not entry:raise APIError(403,"oauth_state_invalid")
            tokens=kc_post("token",{"grant_type":"authorization_code","code":code,"redirect_uri":CALLBACK,"code_verifier":entry["verifier"]})
            token=tokens.get("access_token")
            if not token:raise APIError(401,"login_failed")
            claims=token_claim(token);sid=secrets.token_urlsafe(48);ttl=min(900,max(1,int(claims["exp"]-time.time())))
            with LOCK:
                prune()
                if len(SESSIONS)>=512:raise APIError(429,"session_busy")
                SESSIONS[sid]={"token":token,"expires":time.time()+ttl}
            self.redirect("/codecompass/",[("Set-Cookie",cookie("cc_session",sid,PREFIX+"/",ttl)),("Set-Cookie",cookie("cc_state","",PREFIX+"/auth/",0))]);return
        if method=="GET" and path==PREFIX+"/auth/session":
            claims=self.session(False);c=cfg()
            self.reply(200,{"authenticated":bool(claims),"roles":claims["cc_roles"] if claims else ["guest"],"community_enabled":c["fish_enabled"] and bool(secret("openrouter.key")),"factor":c["factor"]});return
        if method=="POST" and path==PREFIX+"/auth/logout":
            self.require_origin();sid=cookie_value(self.headers.get("Cookie"),"cc_session")
            with LOCK:SESSIONS.pop(sid,None)
            self.reply(200,{"ok":True},headers=[("Set-Cookie",cookie("cc_session","",PREFIX+"/",0))]);return
        if method=="POST" and path==PREFIX+"/audio/speech":
            self.require_origin();claims=self.session()
            if not set(claims["cc_roles"])&{"user","teacher","premium","admin"}:raise APIError(403,"role_denied")
            c=cfg()
            if not c["fish_enabled"] or not secret("openrouter.key"):raise APIError(503,"community_disabled")
            body=speech_body(self.body());rid=reserve(claims["sub"],groups_for(claims),len(body["input"].encode()),0,"fish_free",c)
            start=time.monotonic()
            try:
                raw=fish(body);elapsed=time.monotonic()-start
                time.sleep(max(0,min(elapsed*(c["factor"]-1),40-elapsed)))
                self.reply(200,raw,"audio/mpeg")
            finally:finish(rid)
            return
        if path==PREFIX+"/admin/config":
            claims=self.session()
            if "admin" not in claims["cc_roles"]:raise APIError(403,"role_denied")
            if method=="GET":self.reply(200,cfg());return
            if method=="POST":
                self.require_origin();c=validate_config(self.body())
                with LOCK:
                    p=DATA/"config.json";tmp=DATA/(".config-"+secrets.token_hex(8))
                    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                    with os.fdopen(fd,"w") as f:json.dump(c,f);f.flush();os.fsync(f.fileno())
                    os.replace(tmp,p)
                self.reply(200,{"ok":True});return
        if method=="GET" and path==PREFIX+"/admin/usage":
            claims=self.session()
            if "admin" not in claims["cc_roles"]:raise APIError(403,"role_denied")
            with db() as c:
                rows=c.execute("SELECT day,provider,COUNT(*),SUM(chars),SUM(reserved) FROM usage GROUP BY day,provider ORDER BY day DESC LIMIT 100").fetchall()
            self.reply(200,{"daily":[dict(zip(("day","provider","requests","input_bytes","reserved_microusd"),r)) for r in rows]});return
        if path==PREFIX+"/profile":
            claims=self.session();q=urllib.parse.parse_qs(url.query)
            dataset=q.get("dataset",[""])[0]
            if not 1<=len(dataset)<=120 or not all(c.isalnum() or c in "-_:." for c in dataset):raise APIError(422,"invalid_dataset")
            if method=="GET":
                with db() as c:r=c.execute("SELECT body FROM profiles WHERE subject=? AND dataset=?",(claims["sub"],dataset)).fetchone()
                self.reply(200,json.loads(r[0]) if r else {"levels":{},"skills":{},"quiz":{}});return
            if method=="POST":
                self.require_origin();body=profile_payload(self.body())
                with db() as c:c.execute("INSERT INTO profiles VALUES(?,?,?) ON CONFLICT(subject,dataset) DO UPDATE SET body=excluded.body",(claims["sub"],dataset,json.dumps(body)))
                self.reply(200,{"ok":True});return
        raise APIError(404,"not_found")
    def serve(self,method):
        if not REQUEST_LIMIT.acquire(blocking=False):
            self.reply(503,{"error":"server_busy"});return
        try:self.dispatch(method)
        except APIError as e:
            self.reply(e.status,{"error":e.code},headers=[("Retry-After","60")] if e.status==429 else [])
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            try:self.reply(500,{"error":"internal_error"})
            except OSError:pass
        finally:REQUEST_LIMIT.release()
    def do_GET(self):self.serve("GET")
    def do_POST(self):self.serve("POST")

if __name__=="__main__":
    os.umask(0o077);init();http.server.ThreadingHTTPServer(("0.0.0.0",8080),Handler).serve_forever()
