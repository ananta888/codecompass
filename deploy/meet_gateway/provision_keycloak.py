"""Provision only dedicated CodeCompass clients on existing Keycloak. Run on host."""
import json,os,subprocess,secrets,urllib.request,urllib.parse,urllib.error
from pathlib import Path
BASE="https://keycloak.ananta.de"
REALM="/admin/realms/ananta"
ORIGIN="https://webrtc.ananta.de"
CALLBACK=ORIGIN+"/codecompass/api/auth/callback"
DIR=Path("/opt/ananta/codecompass/secrets")
ROLES=["guest","user","teacher","premium","admin"]
def request(path,method="GET",body=None,token=None):
    raw=json.dumps(body).encode() if body is not None else None
    headers={"Content-Type":"application/json"}
    if token:headers["Authorization"]="Bearer "+token
    with urllib.request.urlopen(urllib.request.Request(BASE+path,data=raw,headers=headers,method=method),timeout=15) as r:
        out=r.read();return json.loads(out) if out else None
def admin():
    env=dict(x.split("=",1) for x in json.loads(subprocess.check_output(["docker","inspect","--format","{{json .Config.Env}}","ananta-public-keycloak-1"],text=True)) if "=" in x)
    raw=urllib.parse.urlencode({"grant_type":"password","client_id":"admin-cli","username":env["KC_BOOTSTRAP_ADMIN_USERNAME"],"password":env["KC_BOOTSTRAP_ADMIN_PASSWORD"]}).encode()
    with urllib.request.urlopen(urllib.request.Request(BASE+"/realms/master/protocol/openid-connect/token",data=raw),timeout=15) as r:return json.load(r)["access_token"]
def mapper(name,kind,config):
    return {"name":name,"protocol":"openid-connect","protocolMapper":kind,"consentRequired":False,"config":config}
def provision():
    token=admin()
    def get(path):return request(REALM+path,token=token)
    def post(path,data):return request(REALM+path,"POST",data,token)
    def lookup(cid):
        xs=[x for x in get("/clients?clientId="+cid) if x.get("clientId")==cid]
        if len(xs)>1:raise RuntimeError("ambiguous dedicated client")
        return xs[0] if xs else None
    api={"clientId":"codecompass-api","name":"CodeCompass API","protocol":"openid-connect","enabled":True,"bearerOnly":True,"standardFlowEnabled":False,"directAccessGrantsEnabled":False,"serviceAccountsEnabled":False,"fullScopeAllowed":False}
    browser={"clientId":"codecompass-browser","name":"CodeCompass SSO","protocol":"openid-connect","enabled":True,"publicClient":False,"standardFlowEnabled":True,"implicitFlowEnabled":False,"directAccessGrantsEnabled":False,"serviceAccountsEnabled":False,"fullScopeAllowed":False,"redirectUris":[CALLBACK],"webOrigins":[ORIGIN],"attributes":{"pkce.code.challenge.method":"S256"},"protocolMappers":[
        mapper("cc-api-audience","oidc-audience-mapper",{"included.client.audience":"codecompass-api","access.token.claim":"true","id.token.claim":"false","introspection.token.claim":"true"}),
        mapper("cc-api-roles","oidc-usermodel-client-role-mapper",{"usermodel.clientRoleMapping.clientId":"codecompass-api","claim.name":"resource_access.codecompass-api.roles","jsonType.label":"String","multivalued":"true","access.token.claim":"true","id.token.claim":"false","introspection.token.claim":"true"}),
        mapper("cc-groups","oidc-group-membership-mapper",{"claim.name":"groups","full.path":"true","access.token.claim":"true","id.token.claim":"false","introspection.token.claim":"true"})]}
    def ensure(expected):
        cid=expected["clientId"];existing=lookup(cid)
        if existing is None:
            post("/clients",expected);existing=lookup(cid)
        if not existing:raise RuntimeError("client creation failed")
        for field in ("clientId","protocol","enabled","standardFlowEnabled","directAccessGrantsEnabled","fullScopeAllowed"):
            if existing.get(field)!=expected.get(field):raise RuntimeError("dedicated client drift")
        if cid=="codecompass-browser":
            if existing.get("redirectUris")!=[CALLBACK] or existing.get("webOrigins")!=[ORIGIN] or existing.get("attributes",{}).get("pkce.code.challenge.method")!="S256" or existing.get("publicClient")!=False:raise RuntimeError("OAuth scope drift")
            names={m["name"] for m in existing.get("protocolMappers",[])}
            if not {"cc-api-audience","cc-api-roles","cc-groups"}.issubset(names):raise RuntimeError("OAuth mapper drift")
        elif not existing.get("bearerOnly"):raise RuntimeError("API client drift")
        return existing
    a=ensure(api);b=ensure(browser)
    aid=a["id"];bid=b["id"]
    existing=get("/clients/"+aid+"/roles")
    for name in ROLES:
        if not any(r["name"]==name for r in existing):post("/clients/"+aid+"/roles",{"name":name})
    role_list=[r for r in get("/clients/"+aid+"/roles") if r["name"] in ROLES]
    scope="/clients/"+bid+"/scope-mappings/clients/"+aid
    mapped={r["name"] for r in get(scope)}
    missing=[r for r in role_list if r["name"] not in mapped]
    if missing:post(scope,missing)
    secret=get("/clients/"+bid+"/client-secret")["value"]
    DIR.mkdir(mode=0o750,parents=True,exist_ok=True)
    os.chown(DIR,0,10001);os.chmod(DIR,0o750)
    name=DIR/"keycloak-client.key"
    if name.exists():
        if name.is_symlink() or name.read_text().strip()!=secret:raise RuntimeError("existing secret mismatch")
    else:
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o440)
        with os.fdopen(fd,"w") as f:f.write(secret+"\n");f.flush();os.fsync(f.fileno())
    os.chown(name,0,10001);os.chmod(name,0o440)
    print("dedicated_clients_verified; scoped_roles=5; PKCE=S256; secret_server_only")
if __name__=="__main__":
    try:provision()
    except urllib.error.HTTPError as e: print("keycloak_http",e.code);raise SystemExit(1)
    except Exception as e:print("keycloak_setup_failed",type(e).__name__);raise SystemExit(1)
