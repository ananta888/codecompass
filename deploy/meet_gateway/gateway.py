#!/usr/bin/env python3
"""Small, server-side CodeCompass BFF. No local inference and no paid fallback."""
import base64, datetime, hashlib, hmac, http.cookies, http.server, json, os, re, secrets, sqlite3, threading, time, urllib.error, urllib.parse, urllib.request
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
DEFAULTS = {"fish_enabled":False,"chat_enabled":False,"jev_enabled":False,"authenticated_default_user":False,"factor":5,"user_requests":20,"group_requests":50,"global_requests":100,"user_chars":6000,"group_chars":20000,"global_chars":40000,"user_parallel":1,"group_parallel":2,"global_parallel":3,"daily_microusd":1000000,"monthly_microusd":10000000,"user_daily_microusd":100000,"group_daily_microusd":300000,"user_overrides":{},"group_overrides":{}}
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
    p=DATA/"config.v3.json"
    if not p.exists():p=DATA/"config.v2.json"
    if not p.exists():p=DATA/"config.json"
    if not p.exists(): return dict(DEFAULTS)
    return validate_config({**DEFAULTS,**json.loads(p.read_text())})

def validate_config(c):
    if not isinstance(c,dict) or set(c)!=set(DEFAULTS): raise APIError(422,"invalid_config")
    if any(type(c[x]) is not bool for x in ("fish_enabled","chat_enabled","jev_enabled","authenticated_default_user")): raise APIError(422,"invalid_config")
    for k,v in c.items():
        if k in ("fish_enabled","chat_enabled","jev_enabled","authenticated_default_user","user_overrides","group_overrides"):continue
        if type(v) is not int or v<0 or v>1000000000:raise APIError(422,"invalid_config")
    if not 1<=c["factor"]<=20:raise APIError(422,"invalid_config")
    if any(c[x]>8 for x in ("user_parallel","group_parallel","global_parallel")):raise APIError(422,"invalid_config")
    # Owner-authorized fixed ceilings are never enlarged by a web request.
    if c["daily_microusd"]>1000000 or c["monthly_microusd"]>10000000:raise APIError(422,"owner_budget_ceiling")
    if c["user_daily_microusd"]>c["daily_microusd"] or c["group_daily_microusd"]>c["daily_microusd"]:raise APIError(422,"invalid_cost_limit")
    for key in ("user_overrides","group_overrides"):
        prefix=key.split("_")[0];over=c[key]
        if not isinstance(over,dict) or len(over)>500:raise APIError(422,"invalid_overrides")
        for identity,limits in over.items():
            if not isinstance(identity,str) or not 1<=len(identity)<=200 or not isinstance(limits,dict) or set(limits)-{"requests","chars","parallel","daily_microusd"}:raise APIError(422,"invalid_overrides")
            for name,val in limits.items():
                if type(val) is not int or val<0 or val>c[prefix+"_"+name]:raise APIError(422,"invalid_override_value")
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
        c.execute("CREATE TABLE IF NOT EXISTS usage_reported(id TEXT PRIMARY KEY, reported INTEGER NOT NULL)")
        c.execute("CREATE INDEX IF NOT EXISTS usage_day_subject ON usage(day,subject)")
        c.execute("CREATE INDEX IF NOT EXISTS usage_month ON usage(month)")
        c.execute("CREATE INDEX IF NOT EXISTS usage_group_idx ON usage_groups(group_id,id)")

def inference_config(claims):
    """Authenticated participant capability, independent of administrative roles."""
    c=cfg()
    if claims["cc_roles"]==["guest"]:
        if not (DATA/"guest-trial.enabled").is_file():raise APIError(403,"role_denied")
        c={**c,"user_daily_microusd":min(c["user_daily_microusd"],100000)}
        c["user_overrides"]={k:{**v,**({"daily_microusd":min(v["daily_microusd"],100000)} if "daily_microusd" in v else {})} for k,v in c["user_overrides"].items()}
    elif not set(claims["cc_roles"])&{"user","teacher","premium","admin"}:raise APIError(403,"role_denied")
    return c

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
        def checked(a,prefix,cost_cap,identity=None):
            n,ch,cost,parallel=a
            o=c.get(prefix+"_overrides",{}).get(identity,{})
            if prefix=="user" and (n>=20 or cost+microcost>200000):raise APIError(429,"participant_daily_limit")
            if (n+1>o.get("requests",c[prefix+"_requests"]) or ch+chars>o.get("chars",c[prefix+"_chars"]) or parallel+1>o.get("parallel",c[prefix+"_parallel"]) or cost+microcost>o.get("daily_microusd",cost_cap)):raise APIError(429,"budget_or_parallel_limit")
        checked(agg("day=?",(day,)),"global",c["daily_microusd"])
        checked(agg("day=? AND subject=?",(day,subject)),"user",c["user_daily_microusd"],subject)
        for g in groups:
            checked(agg("day=? AND id IN (SELECT id FROM usage_groups WHERE group_id=?)",(day,g)),"group",c["group_daily_microusd"],g)
        if conn.execute("SELECT COALESCE(SUM(reserved),0) FROM usage WHERE month=?",(month,)).fetchone()[0]+microcost>c["monthly_microusd"]:raise APIError(429,"monthly_cost_limit")
        conn.execute("INSERT INTO usage(id,day,month,subject,chars,reserved,active_until,provider) VALUES(?,?,?,?,?,?,?,?)",(rid,day,month,subject,chars,microcost,now+90,provider))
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
    if not claims["cc_roles"]:claims["cc_roles"]=["guest"]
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

def viewer_return(value):
    # Return only to the same fixed viewer and its documented public fragments.
    if value in ("#guide","#zeta","#overlay","#analysis"):return value
    if isinstance(value,str) and value.startswith("#analysis?") and len(value)<=600:
        q=urllib.parse.parse_qs(value[len("#analysis?"):])
        if set(q)=={"node"} and len(q["node"])==1:
            node=q["node"][0]
            if 0<len(node)<=480 and all(32<=ord(c)<127 for c in node):
                return "#analysis?node="+urllib.parse.quote(node,safe="")
    return ""

def cookie(name,value,path,max_age):
    return f"{name}={value}; Path={path}; Max-Age={max_age}; HttpOnly; Secure; SameSite=Lax"

def profile_payload(value):
    if isinstance(value,dict) and set(value)=={"entries"}:
        entries=value["entries"]
        if not isinstance(entries,list) or len(entries)>1000:raise APIError(422,"invalid_profile")
        for e in entries:
            if not isinstance(e,dict) or set(e)-{"scope","level","skills","scores"} or "scope" not in e:raise APIError(422,"invalid_entry")
            scope=e["scope"]
            if not isinstance(scope,list) or len(scope)>8 or any(not isinstance(k,str) or len(k)>200 or any(ord(x)<32 for x in k) for k in scope):raise APIError(422,"invalid_scope")
            if "level" in e and (type(e["level"]) is not int or not 0<=e["level"]<=4):raise APIError(422,"invalid_level")
            if "skills" in e and (not isinstance(e["skills"],list) or len(e["skills"])>5 or any(type(x) is not int or not 0<=x<=4 for x in e["skills"])):raise APIError(422,"invalid_skills")
            if "scores" in e:
                scores=e["scores"]
                if not isinstance(scores,dict) or set(scores)-{"0","1","2","3","4"}:raise APIError(422,"invalid_scores")
                for pair in scores.values():
                    if not isinstance(pair,list) or len(pair)!=2 or any(type(x) is not int for x in pair) or not 0<=pair[0]<=pair[1]<=100000:raise APIError(422,"invalid_scores")
        return value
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

import decimal
from decimal import Decimal
FREE_CHAT_MODELS={"google/gemma-4-26b-a4b-it:free","z-ai/glm-5.3:free","openrouter/free"}
CHAT_MODELS={"DeepSeek":{"deepseek-flash"},"OpenRouter":{"deepseek/deepseek-v4.1-flash","deepseek/deepseek-v4.1-flash-1214"}|FREE_CHAT_MODELS}
# Conservative reservation rates, larger than published peak prices on 2026-12-27.
# USD per million tokens = integer microdollars per token.
CHAT_INPUT_CAP=1
CHAT_OUTPUT_CAP=5
PRICE_REVIEW_BY=datetime.date(2027,1,3)
JEV_MODEL="jev-1.16.0"
def price_current():
    if (DATA/"paid-disabled").exists():raise APIError(503,"paid_operator_lock")
    if datetime.datetime.now(datetime.timezone.utc).date()>PRICE_REVIEW_BY:
        raise APIError(503,"price_review_required")
def chat_body(value):
    if not isinstance(value,dict) or set(value)-{"provider","model","stream","max_tokens","messages","thinking"}:raise APIError(422,"invalid_chat_request")
    provider=value.get("provider");model=value.get("model")
    if not isinstance(provider,str) or not isinstance(model,str) or model not in CHAT_MODELS.get(provider,set()):raise APIError(422,"model_not_allowlisted")
    messages=value.get("messages");limit=value.get("max_tokens")
    if value.get("stream") is not False or type(limit) is not int or not 1<=limit<=700 or not isinstance(messages,list) or not 1<=len(messages)<=4:raise APIError(422,"invalid_chat_shape")
    for m in messages:
        if not isinstance(m,dict) or set(m)!={"role","content"} or m["role"] not in ("system","user","assistant") or not isinstance(m["content"],str):raise APIError(422,"invalid_message")
    size=sum(len(m["content"].encode()) for m in messages)
    if not 1<=size<=10000:raise APIError(413,"context_limit")
    body={"model":model,"messages":messages,"stream":False,"max_tokens":limit}
    if provider=="DeepSeek":body["thinking"]={"type":"disabled"}
    else:
        free=model in FREE_CHAT_MODELS
        body["provider"]={"allow_fallbacks":False,"max_price":{"prompt":0 if free else CHAT_INPUT_CAP,"completion":0 if free else CHAT_OUTPUT_CAP,"request":0},"require_parameters":True}
        if not free:body["reasoning"]={"enabled":False}
    return provider,body,size,0 if model in FREE_CHAT_MODELS else (size+2048)*CHAT_INPUT_CAP+limit*CHAT_OUTPUT_CAP
def micros(v):
    return int(Decimal(str(v)).quantize(Decimal("0.000001"),rounding=decimal.ROUND_UP)*1000000)
def paid_chat(provider,body):
    free=provider=="OpenRouter" and body["model"] in FREE_CHAT_MODELS
    if not free:price_current()
    key=secret("deepseek.key" if provider=="DeepSeek" else "openrouter.key")
    if not key:raise APIError(503,"provider_key_unconfigured")
    url="https://api.deepseek.com/chat/completions" if provider=="DeepSeek" else "https://openrouter.ai/api/v1/chat/completions"
    raw,_=upstream(url,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key},timeout=30,max_bytes=MAX_JSON_RESPONSE)
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get("error"):raise APIError(502,"provider_failed")
    usage=d.get("usage")
    if not isinstance(usage,dict):raise APIError(502,"usage_required")
    p=usage.get("prompt_tokens");o=usage.get("completion_tokens")
    if type(p) is not int or type(o) is not int or min(p,o)<0:raise APIError(502,"usage_invalid")
    if free and usage.get("cost") is None:raise APIError(502,"free_cost_unverified")
    if provider=="OpenRouter" and usage.get("cost") is not None:
        charge=micros(usage["cost"])
    else:charge=micros(Decimal(p)*Decimal("0.0000003")+Decimal(o)*Decimal("0.0000012")) if provider=="DeepSeek" else p*CHAT_INPUT_CAP+o*CHAT_OUTPUT_CAP
    if charge<0:raise APIError(502,"usage_invalid")
    if free and charge>0:(DATA/"paid-disabled").touch(mode=0o600,exist_ok=True)
    text=d.get("choices",[{}])[0].get("message",{}).get("content")
    if not isinstance(text,str) or not text.strip():raise APIError(502,"empty_answer")
    return {"choices":[{"message":{"content":text}}],"usage":{"prompt_tokens":p,"completion_tokens":o,"reported_or_upper_microusd":charge}},charge
MAX_JSON_RESPONSE=256*1024
def jev_body(value):
    if not isinstance(value,dict) or set(value)-{"state","question","image"}:raise APIError(422,"invalid_decision")
    state=value.get("state","");question=value.get("question","")
    if not isinstance(state,str) or not isinstance(question,str) or len(state.encode())>6000 or not 1<=len(question.encode())<=1000:raise APIError(422,"invalid_decision")
    body={"model":JEV_MODEL,"state":state,"questions":{"answer":{"type":"noul","instructions":question}}}
    image=value.get("image")
    if image is not None:
        if not isinstance(image,dict) or set(image)!={"format","data_base64"} or image["format"] not in ("png","jpeg") or not isinstance(image["data_base64"],str):raise APIError(422,"invalid_image")
        try:b=base64.b64decode(image["data_base64"],validate=True)
        except Exception:raise APIError(422,"invalid_image")
        if not 10<=len(b)<=192000:raise APIError(413,"image_limit")
        if not (b.startswith(b"\x89PNG\r\n\x1a\n") if image["format"]=="png" else b.startswith(b"\xff\xd8\xff")):raise APIError(422,"invalid_image")
        # No URL forwarding. The client must resize to 768px; server checks actual dimensions via narrow parsers.
        if image["format"]=="png":
            if len(b)<24:raise APIError(422,"invalid_image")
            width=int.from_bytes(b[16:20],"big");height=int.from_bytes(b[20:24],"big")
        else:
            width=height=0;i=2
            while i+9<len(b):
                if b[i]!=255:break
                while i<len(b) and b[i]==255:i+=1
                if i>=len(b):break
                marker=b[i];i+=1
                if marker in (0xD8,0xD9):continue
                if i+2>len(b):break
                n=int.from_bytes(b[i:i+2],"big")
                if n<2 or i+n>len(b):break
                if marker in (0xC0,0xC1,0xC2,0xC3):
                    if n>=8:height=int.from_bytes(b[i+3:i+5],"big");width=int.from_bytes(b[i+5:i+7],"big")
                    break
                i+=n
        if not 280<=width<=768 or not 280<=height<=768:raise APIError(413,"image_dimensions")
        placeholder="cc_image_"+secrets.token_hex(16)
        body["state"]={"text":state,"image":placeholder}
        body["assets"]={placeholder:{"type":"image","format":image["format"],"data_base64":image["data_base64"]}}
    # Standard 32k context, no long-context flag. Reserve over full context at $0.1/M.
    return body,len(state.encode())+len(question.encode()),3277
def paid_jev(body):
    price_current();key=secret("typesafe.key")
    if not key:raise APIError(503,"provider_key_unconfigured")
    headers={"Content-Type":"application/json","Authorization":"Bearer "+key}
    if "assets" in body:headers["TypeSafe-Danger-Zone-Images"]="true"
    raw,_=upstream("https://api.typesafe.ai/v1/systemone",data=json.dumps(body).encode(),headers=headers,timeout=30,max_bytes=MAX_JSON_RESPONSE)
    d=json.loads(raw);u=d.get("usage",{});p=u.get("input_tokens")
    if type(p) is not int or not 0<=p<=32768:raise APIError(502,"usage_invalid")
    ans=d.get("answers",{}).get("answer")
    if not isinstance(ans,dict) or not isinstance(ans.get("noul"),(int,float)) or not 0<=ans["noul"]<=1:raise APIError(502,"decision_invalid")
    charge=micros(Decimal(p)*Decimal("0.000000042"))
    return {"probability_yes":ans["noul"],"model":d.get("model"),"input_tokens":p,"upper_microusd":charge,"image_mode":"assets" in body},charge
def record_usage(rid,actual):
    with db() as c:
        # Never release the worst-case reservation: provider invoice may arrive later.
        c.execute("INSERT INTO usage_reported VALUES(?,?) ON CONFLICT(id) DO UPDATE SET reported=excluded.reported",(rid,actual))
        planned=c.execute("SELECT reserved FROM usage WHERE id=?",(rid,)).fetchone()[0]
        if actual>planned:
            c.execute("UPDATE usage SET reserved=? WHERE id=?",(actual,rid))
            (DATA/"paid-disabled").touch(mode=0o600,exist_ok=True)
            raise APIError(503,"cost_overrun_operator_review")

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
    def body(self, maximum=MAX_BODY):
        if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/json":raise APIError(415,"json_required")
        try:n=int(self.headers.get("Content-Length",""))
        except ValueError:raise APIError(411,"length_required")
        if not 0<n<=maximum:raise APIError(413,"request_too_large")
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
            self.reply(200,{"service":"codecompass-api","status":"ready","fish":{"configured":bool(secret("openrouter.key")),"enabled":cfg()["fish_enabled"] and bool(secret("openrouter.key"))},"identity_configured":bool(secret("keycloak-client.key")),"providers":{"deepseek":{"configured":bool(secret("deepseek.key")),"enabled":cfg()["chat_enabled"]},"openrouter":{"configured":bool(secret("openrouter.key")),"enabled":cfg()["chat_enabled"]},"typesafe":{"configured":bool(secret("typesafe.key")),"enabled":cfg()["jev_enabled"]}}});return
        if method=="GET" and path==PREFIX+"/auth/login":
            if not secret("keycloak-client.key"):raise APIError(503,"identity_unconfigured")
            q=urllib.parse.parse_qs(url.query);silent=q.get("mode",[""])[0]=="silent"
            if silent and self.headers.get("Sec-Fetch-Site") not in (None,"same-origin"):
                raise APIError(403,"origin_denied")
            verifier=secrets.token_urlsafe(64);state=secrets.token_urlsafe(32)
            challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            state_cookie="cc_sso_"+state if silent else "cc_state"
            with LOCK:
                prune()
                if len(PENDING)>=256:raise APIError(429,"login_busy")
                PENDING[state]={"verifier":verifier,"expires":time.time()+300,"silent":silent,"return":viewer_return(q.get("return",[""])[0])}
            query={"client_id":CLIENT,"response_type":"code","scope":"openid","redirect_uri":CALLBACK,"state":state,"code_challenge":challenge,"code_challenge_method":"S256"}
            if silent:query["prompt"]="none"
            self.redirect(ISSUER+"/protocol/openid-connect/auth?"+urllib.parse.urlencode(query),[("Set-Cookie",cookie(state_cookie,state,PREFIX+"/auth/",300))]);return
        if method=="GET" and path==PREFIX+"/auth/callback":
            q=urllib.parse.parse_qs(url.query);state=q.get("state",[""])[0];code=q.get("code",[""])[0]
            if not re.fullmatch(r"[A-Za-z0-9_-]{43}",state):raise APIError(403,"oauth_state_invalid")
            with LOCK:
                prune();entry=PENDING.get(state)
                if not entry:raise APIError(403,"oauth_state_invalid")
                silent=entry.get("silent",False);state_cookie="cc_sso_"+state if silent else "cc_state"
                witness=cookie_value(self.headers.get("Cookie"),state_cookie)
                if not witness or not hmac.compare_digest(witness,state):raise APIError(403,"oauth_state_invalid")
                if not code and not (silent and q.get("error")):raise APIError(403,"oauth_state_invalid")
                if len(code)>2048:raise APIError(403,"oauth_state_invalid")
                PENDING.pop(state,None)
            clear=("Set-Cookie",cookie(state_cookie,"",PREFIX+"/auth/",0))
            if silent and not code:
                self.reply(204,b"",headers=[clear]);return
            tokens=kc_post("token",{"grant_type":"authorization_code","code":code,"redirect_uri":CALLBACK,"code_verifier":entry["verifier"]})
            token=tokens.get("access_token")
            if not token:raise APIError(401,"login_failed")
            claims=token_claim(token);sid=secrets.token_urlsafe(48);ttl=min(900,max(1,int(claims["exp"]-time.time())))
            with LOCK:
                prune()
                if len(SESSIONS)>=512:raise APIError(429,"session_busy")
                SESSIONS[sid]={"token":token,"expires":time.time()+ttl}
            headers=[("Set-Cookie",cookie("cc_session",sid,PREFIX+"/",ttl)),clear]
            if silent:self.reply(204,b"",headers=headers)
            else:self.redirect("/codecompass/"+entry.get("return",""),headers)
            return
        if method=="GET" and path==PREFIX+"/auth/session":
            claims=self.session(False);c=cfg()
            limits={"requests":min(c["user_requests"],20),"daily_microusd":c["user_daily_microusd"],"global_daily_microusd":c["daily_microusd"],"monthly_microusd":c["monthly_microusd"]}
            if claims:
                o=c.get("user_overrides",{}).get(claims["sub"],{})
                limits["requests"]=min(limits["requests"],o.get("requests",limits["requests"]))
                limits["daily_microusd"]=min(limits["daily_microusd"],o.get("daily_microusd",limits["daily_microusd"]),100000 if claims["cc_roles"]==["guest"] else 200000)
            self.reply(200,{"limits":limits,"authenticated":bool(claims),"roles":claims["cc_roles"] if claims else ["guest"],"community_enabled":c["fish_enabled"] and bool(secret("openrouter.key")),"chat_enabled":c["chat_enabled"],"guest_chat_enabled":(DATA/"guest-trial.enabled").is_file(),"guest_inference_enabled":(DATA/"guest-trial.enabled").is_file(),"jev_enabled":c["jev_enabled"],"factor":c["factor"]});return
        if method=="POST" and path==PREFIX+"/auth/logout":
            self.require_origin();sid=cookie_value(self.headers.get("Cookie"),"cc_session")
            with LOCK:SESSIONS.pop(sid,None)
            self.reply(200,{"ok":True},headers=[("Set-Cookie",cookie("cc_session","",PREFIX+"/",0))]);return
        if method=="POST" and path==PREFIX+"/audio/speech":
            self.require_origin();claims=self.session()
            c=inference_config(claims)
            if not c["fish_enabled"] or not secret("openrouter.key"):raise APIError(503,"community_disabled")
            body=speech_body(self.body());rid=reserve(claims["sub"],groups_for(claims),len(body["input"].encode()),0,"fish_free",c)
            start=time.monotonic()
            try:
                raw=fish(body);elapsed=time.monotonic()-start
                time.sleep(max(0,min(elapsed*(c["factor"]-1),40-elapsed)))
                self.reply(200,raw,"audio/mpeg")
            finally:finish(rid)
            return
        if method=="POST" and path in (PREFIX+"/chat/completions",PREFIX+"/decision"):
            self.require_origin();claims=self.session()
            c=inference_config(claims)
            if path.endswith("/decision"):
                price_current()
                if not c["jev_enabled"]:raise APIError(503,"jev_disabled")
                body,size,cost=jev_body(self.body(280000));provider="TypeSafe"
                fn=lambda:paid_jev(body)
            else:
                if not c["chat_enabled"]:raise APIError(503,"chat_disabled")
                provider,body,size,cost=chat_body(self.body())
                if body["model"] not in FREE_CHAT_MODELS:price_current()
                fn=lambda:paid_chat(provider,body)
            rid=reserve(claims["sub"],groups_for(claims),size,cost,provider,c);start=time.monotonic()
            try:
                reply,actual=fn();record_usage(rid,actual)
                elapsed=time.monotonic()-start;time.sleep(max(0,min(elapsed*(c["factor"]-1),40-elapsed)))
                self.reply(200,reply)
            finally:finish(rid)
            return
        if method=="GET" and path==PREFIX+"/admin":
            claims=self.session()
            if "admin" not in claims["cc_roles"]:raise APIError(403,"role_denied")
            raw=Path(__file__).with_name("admin.html").read_bytes()
            script=raw.split(b"<script>",1)[1].split(b"</script>",1)[0]
            digest=base64.b64encode(hashlib.sha256(script).digest()).decode()
            csp="default-src 'none'; script-src 'sha256-"+digest+"'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
            self.reply(200,raw,"text/html; charset=utf-8",headers=[("Content-Security-Policy",csp)]);return
        if path==PREFIX+"/admin/config":
            claims=self.session()
            if "admin" not in claims["cc_roles"]:raise APIError(403,"role_denied")
            if method=="GET":self.reply(200,cfg());return
            if method=="POST":
                self.require_origin();c=validate_config(self.body())
                with LOCK:
                    p=DATA/"config.v3.json";tmp=DATA/(".config-"+secrets.token_hex(8))
                    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                    with os.fdopen(fd,"w") as f:json.dump(c,f);f.flush();os.fsync(f.fileno())
                    os.replace(tmp,p)
                self.reply(200,{"ok":True});return
        if method=="GET" and path==PREFIX+"/admin/usage":
            claims=self.session()
            if "admin" not in claims["cc_roles"]:raise APIError(403,"role_denied")
            with db() as c:
                rows=c.execute("SELECT day,provider,COUNT(*),SUM(chars),SUM(reserved),SUM(usage_reported.reported) FROM usage LEFT JOIN usage_reported USING(id) GROUP BY day,provider ORDER BY day DESC LIMIT 100").fetchall()
            self.reply(200,{"daily":[dict(zip(("day","provider","requests","input_bytes","reserved_microusd","reported_or_upper_microusd"),r)) for r in rows]});return
        if path==PREFIX+"/profile":
            claims=self.session();q=urllib.parse.parse_qs(url.query)
            dataset=q.get("dataset",[""])[0]
            if not 1<=len(dataset)<=120 or not all(c.isalnum() or c in "-_:." for c in dataset):raise APIError(422,"invalid_dataset")
            if method=="GET":
                with db() as c:r=c.execute("SELECT body FROM profiles WHERE subject=? AND dataset=?",(claims["sub"],dataset)).fetchone()
                self.reply(200,json.loads(r[0]) if r else {"entries":[]});return
            if method=="POST":
                self.require_origin();body=profile_payload(self.body(128000))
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
