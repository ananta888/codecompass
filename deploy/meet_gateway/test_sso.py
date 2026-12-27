import unittest,threading,http.client,urllib.parse,time
from unittest.mock import patch
import gateway as g

class SSO(unittest.TestCase):
 def setUp(self):
  with g.LOCK:g.PENDING.clear();g.SESSIONS.clear()
  self.serv=g.http.server.ThreadingHTTPServer(("127.0.0.1",0),g.Handler)
  self.worker=threading.Thread(target=self.serv.serve_forever,daemon=True);self.worker.start()
  self.secret=patch.object(g,"secret",return_value="test-only-secret");self.secret.start()
 def tearDown(self):
  self.secret.stop();self.serv.shutdown();self.serv.server_close();self.worker.join()
  with g.LOCK:g.PENDING.clear();g.SESSIONS.clear()
 def get(self,path,headers={}):
  c=http.client.HTTPConnection("127.0.0.1",self.serv.server_port,timeout=4)
  c.request("GET",path,headers=headers);r=c.getresponse();data=r.read();out=(r.status,r.getheaders(),data);c.close();return out
 def init(self,silent=True,return_hash=""):
  url=g.PREFIX+"/auth/login?"+urllib.parse.urlencode({"mode":"silent" if silent else "normal","return":return_hash})
  status,headers,_=self.get(url,{"Sec-Fetch-Site":"same-origin"});self.assertEqual(status,303)
  h=dict(headers);q=urllib.parse.parse_qs(urllib.parse.urlsplit(h["Location"]).query);state=q["state"][0]
  self.assertEqual(q["code_challenge_method"],["S256"])
  self.assertEqual(q.get("prompt"),["none"] if silent else None)
  return state,h["Set-Cookie"].split(";",1)[0]
 def callback(self,state,cookie,query):
  return self.get(g.PREFIX+"/auth/callback?"+urllib.parse.urlencode({"state":state,**query}),{"Cookie":cookie})
 def test_silent_success(self):
  state,c=self.init();self.assertTrue(c.startswith("cc_sso_"+state+"="))
  with patch.object(g,"kc_post",return_value={"access_token":"fake-no-user-token"}) as upstream,patch.object(g,"token_claim",return_value={"sub":"x","exp":time.time()+300}):
   status,h,data=self.callback(state,c,{"code":"synthetic"});self.assertEqual(status,204);self.assertEqual(data,b"")
   self.assertEqual(upstream.call_args.args[1]["code_verifier"]!=state,True)
  cookies=[v for k,v in h if k=="Set-Cookie"]
  self.assertTrue(any(x.startswith("cc_session=") and "HttpOnly" in x and "Secure" in x for x in cookies))
  self.assertTrue(any(x.startswith("cc_sso_"+state+"=") and "Max-Age=0" in x for x in cookies))
  self.assertEqual(len(g.SESSIONS),1);self.assertEqual(self.callback(state,c,{"code":"replay"})[0],403)
 def test_unauthenticated_silent_and_bad_state(self):
  state,c=self.init()
  self.assertEqual(self.callback(state,"cc_state=wrong",{"code":"forged"})[0],403)
  with patch.object(g,"kc_post") as upstream:
   self.assertEqual(self.callback(state,c,{"error":"login_required"})[0],204);upstream.assert_not_called()
  self.assertFalse(g.SESSIONS)
  self.assertEqual(self.get(g.PREFIX+"/auth/login?mode=silent",{"Sec-Fetch-Site":"cross-site"})[0],403)
 def test_manual_return_and_no_external_redirect(self):
  for f,expected in [("#analysis?node=lean%3AExample","#analysis?node=lean%3AExample"),("//evil.invalid",""),("#guide","#guide")]:
   self.assertEqual(g.viewer_return(f),expected)
  state,c=self.init(False,"#guide");self.assertTrue(c.startswith("cc_state="))
  with patch.object(g,"kc_post",return_value={"access_token":"fake"}),patch.object(g,"token_claim",return_value={"sub":"x","exp":time.time()+300}):
   status,h,_=self.callback(state,c,{"code":"synthetic"});self.assertEqual(status,303);self.assertEqual(dict(h)["Location"],"/codecompass/#guide")

if __name__=="__main__":unittest.main()
