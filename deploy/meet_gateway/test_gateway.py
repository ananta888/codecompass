import unittest,tempfile,threading,concurrent.futures,time
from pathlib import Path
from unittest.mock import patch
import gateway as g
class TestGateway(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.ctx=patch.object(g,"DATA",Path(self.tmp.name));self.ctx.start();g.init()
 def tearDown(self):
  self.ctx.stop();self.tmp.cleanup()
 def test_free_only(self):
  body={"model":g.MODEL,"voice":next(iter(g.VOICES)),"input":"Hallo","speed":1,"response_format":"mp3"}
  self.assertFalse(g.speech_body(body)["provider"]["allow_fallbacks"])
  for field,val in [("model","fish-audio/s3-pro"),("voice",[]),("speed",2),("input","x"*1201),("response_format","wav")]:
   with self.assertRaises(g.APIError):g.speech_body({**body,field:val})
  with self.assertRaises(g.APIError):g.speech_body({**body,"provider":{}})
 def test_ceiling(self):
  c=dict(g.DEFAULTS)
  with self.assertRaises(g.APIError):g.validate_config({**c,"daily_microusd":1000001})
  with self.assertRaises(g.APIError):g.validate_config({**c,"monthly_microusd":10000001})
 def test_reservation_limits_and_recovery(self):
  c=dict(g.DEFAULTS)
  r=g.reserve("a",["g"],10,80000,"test",c)
  for subject,cost in [("a",100),("b",400000)]:
   with self.assertRaises(g.APIError):g.reserve(subject,["g"],10,cost,"test",c)
  g.finish(r)
  with self.assertRaises(g.APIError):g.reserve("a",["g"],10,30000,"test",c)
  g.finish(g.reserve("a",["g"],10,10000,"test",c))
 def test_parallel_atomic(self):
  c=dict(g.DEFAULTS)
  def go(_):
   try:return g.reserve("same",["g"],10,0,"fish",c)
   except g.APIError:return None
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex: results=list(ex.map(go,range(8)))
  self.assertEqual(len([v for v in results if v]),1)
 def test_profile_strict(self):
  self.assertEqual(g.profile_payload({"levels":{"lean":5},"skills":{"lean":["basic"]},"quiz":{"lean":2}})["levels"]["lean"],5)
  with self.assertRaises(g.APIError):g.profile_payload({"levels":{"api_key":5},"skills":{},"quiz":{}})
 def test_identity_audience_and_roles(self):
  good={"active":True,"iss":g.ISSUER,"aud":[g.AUDIENCE],"azp":g.CLIENT,"sub":"x","exp":time.time()+30,"resource_access":{g.AUDIENCE:{"roles":["user"]},"webrtc":{"roles":["admin"]}}}
  with patch.object(g,"kc_post",return_value=good):self.assertEqual(g.token_claim("dummy")["cc_roles"],["user"])
  with patch.object(g,"kc_post",return_value={**good,"aud":["webrtc"]}):
   with self.assertRaises(g.APIError):g.token_claim("dummy")

from unittest.mock import patch
import base64,struct,zlib
class PaidContractTests(TestGateway):
 def test_chat_model_and_budget(self):
  data={"provider":"DeepSeek","model":"deepseek-flash","stream":False,"max_tokens":20,"messages":[{"role":"user","content":"Hallo"}]}
  provider,body,size,cost=g.chat_body(data)
  self.assertEqual(provider,"DeepSeek");self.assertGreater(cost,0);self.assertEqual(body["thinking"],{"type":"disabled"})
  with self.assertRaises(g.APIError):g.chat_body({**data,"model":"deepseek-v4-pro"})
  with self.assertRaises(g.APIError):g.chat_body({**data,"tools":[]})
  data.update(provider="OpenRouter",model="deepseek/deepseek-v4.1-flash-1214")
  self.assertEqual(g.chat_body(data)[1]["provider"]["max_price"]["request"],0)
 def test_jev_image_bound(self):
  def chunk(t,x):return struct.pack('!I',len(x))+t+x+struct.pack('!I',zlib.crc32(t+x)&0xffffffff)
  raw=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',320,320,8,2,0,0,0))+chunk(b'IDAT',zlib.compress((b'\x00'+b'\xff\x00\x00'*320)*320))+chunk(b'IEND',b'')
  d={"state":"Bild","question":"Ist das Bild rot?","image":{"format":"png","data_base64":base64.b64encode(raw).decode()}}
  body,size,cost=g.jev_body(d)
  self.assertEqual(body["model"],g.JEV_MODEL);self.assertTrue(body["assets"]);self.assertGreater(cost,0)
  with self.assertRaises(g.APIError):g.jev_body({**d,"image":{"format":"png","data_base64":"AAAA"}})
 def test_overrides_and_overrun(self):
  c={**g.DEFAULTS,"user_overrides":{"x":{"requests":0}}}
  g.validate_config(c)
  with self.assertRaises(g.APIError):g.reserve("x",["g"],1,0,"fish",c)
  r=g.reserve("y",["g"],1,10,"test",c)
  with self.assertRaises(g.APIError):g.record_usage(r,11)
  self.assertTrue((g.DATA/"paid-disabled").exists())
  with self.assertRaises(g.APIError):g.price_current()

class FreeChat(unittest.TestCase):
 def test_zero_only_allowlist(self):
  for model in g.FREE_CHAT_MODELS:
   provider,body,size,reserve=g.chat_body({"provider":"OpenRouter","model":model,"stream":False,"max_tokens":64,"messages":[{"role":"user","content":"Hallo"}]})
   self.assertEqual(reserve,0)
   self.assertEqual(body["provider"]["max_price"],{"prompt":0,"completion":0,"request":0})
   self.assertFalse(body["provider"]["allow_fallbacks"])
  with self.assertRaises(g.APIError):g.chat_body({"provider":"OpenRouter","model":"openrouter/auto","stream":False,"max_tokens":64,"messages":[{"role":"user","content":"Hallo"}]})
