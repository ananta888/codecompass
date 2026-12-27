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
