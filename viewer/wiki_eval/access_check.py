"""Offline regression checks against deploy/meet_gateway at ac22324. No network."""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

if __name__ == '__main__':
    sys.path.insert(0, str(Path(sys.argv.pop(1)).resolve()))
    import gateway as g


class Access(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext
        root = stack(tempfile.TemporaryDirectory())
        stack(patch.object(g, 'DATA', Path(root)))
        stack(patch.object(g, 'upstream', side_effect=AssertionError('unexpected network')))
        self.provider = stack(patch.object(g, 'paid_chat', return_value=({}, 1)))
        g.init()

    def call(self, path, roles=None, method='GET', subject='a', body=None, origin=True):
        h = object.__new__(g.Handler)
        h.path = g.PREFIX + '/' + path
        h.headers = {'Origin': g.ORIGIN} if origin else {}
        if roles is not None:
            h.session = lambda: {'cc_roles': roles, 'sub': subject}
        h.reply = Mock()
        h.body = lambda *args: body
        try:
            h.dispatch(method)
        except g.APIError as exc:
            return exc.status, None
        return h.reply.call_args.args[:2]

    def test_denials(self):
        for path in ('audio/speech','chat/completions','decision'):
            for roles, origin, status in [(None,True,401),(['guest'],True,403),(['user'],False,403)]:
                self.assertEqual(self.call(path,roles,'POST',origin=origin)[0],status)
        for path, method in [('admin','GET'),('admin/config','GET'),('admin/config','POST'),('admin/usage','GET')]:
            for roles in (['teacher'],['user'],['guest'],['premium']):
                self.assertEqual(self.call(path,roles,method)[0],403)
        self.assertEqual(self.call('admin/config',['admin'])[0],200)
        self.assertEqual(self.call('admin/config',['admin'],'POST',origin=False)[0],403)
        self.provider.assert_not_called()

    def test_profile(self):
        path = 'profile?dataset=identical'
        body = {'entries':[{'scope':['algebra'],'level':1}]}
        self.assertEqual(self.call(path)[0],401)
        self.assertEqual(self.call(path,['guest'],'POST',body=body)[0],200)
        self.assertEqual(self.call(path,['guest'])[1],body)
        self.assertEqual(self.call(path,['admin'],subject='b')[1],{'entries':[]})
        self.assertEqual(self.call(path,['user'],'POST',origin=False)[0],403)

    def test_optional_guest_patch(self):
        if g.DEFAULTS["authenticated_default_user"]:
            self.skipTest("original gateway without guest patch")
        (g.DATA/"guest-trial.enabled").touch()
        config = dict(g.DEFAULTS,chat_enabled=True)
        with patch.object(g,"cfg",return_value=config), patch.object(g,"price_current"):
            for i, status in enumerate([200]*20+[429]):
                provider = "DeepSeek" if i%2 else "OpenRouter"
                body = dict(provider=provider,model=sorted(g.CHAT_MODELS[provider])[0],stream=False,
                            max_tokens=64,messages=[dict(role="user",content="Hallo")])
                self.assertEqual(self.call("chat/completions",["guest"],"POST",body=body)[0],status)
            self.assertEqual(self.call("decision",["guest"],"POST")[0],503)
            self.assertEqual(self.call("audio/speech",["guest"],"POST")[0],503)
            self.assertEqual(self.call("chat/completions",None,"POST",body=body)[0],401)
        self.assertEqual(self.provider.call_count,20)
        (g.DATA/"guest-trial.enabled").unlink()
        self.assertEqual(self.call("chat/completions",["guest"],"POST",subject="b",body=body)[0],403)

    def test_new_participant_all_inference_same_budget(self):
        claims = dict(active=True,iss=g.ISSUER,aud=[g.AUDIENCE],azp=g.CLIENT,
                      sub='new-participant',exp=time.time()+60,resource_access={})
        self.assertEqual(self.call('decision',['guest'],'POST')[0],403)
        (g.DATA/'guest-trial.enabled').touch()
        config=dict(g.DEFAULTS,chat_enabled=True,fish_enabled=True,jev_enabled=True,
                    user_daily_microusd=200000, user_chars=40000,
                    user_overrides={'new-participant':{'daily_microusd':200000}})
        decision={'state':'2+3=5','question':'Stimmt das?'}
        speech={'model':g.MODEL,'voice':next(iter(g.VOICES)),'input':'Hallo','speed':1,'response_format':'mp3'}
        chat=dict(provider='DeepSeek',model='deepseek-flash',stream=False,max_tokens=20,messages=[dict(role='user',content='Hallo')])
        with patch.object(g,'kc_post',return_value=claims), patch.object(g,'cfg',return_value=config), patch.object(g,'price_current'), patch.object(g,'secret',return_value='dummy'), patch.object(g,'paid_jev',return_value=({'answer':0.99},1)), patch.object(g,'fish',return_value=b'ID3fixture'):
            roles=g.token_claim('fixture')['cc_roles']
            self.assertEqual(roles,['guest'])
            for path,body in [('chat/completions',chat),('decision',decision),('audio/speech',speech)]:
                self.assertEqual(self.call(path,roles,'POST',claims['sub'],body)[0],200)
                self.assertEqual(self.call(path,None,'POST',body=body)[0],401)
                self.assertEqual(self.call(path,roles,'POST',claims['sub'],body,origin=False)[0],403)
            cap=g.inference_config(claims)
            self.assertEqual(cap['user_daily_microusd'],100000)
            self.assertEqual(cap['user_overrides'][claims['sub']]['daily_microusd'],100000)
            with g.db() as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM usage WHERE subject=?",(claims['sub'],)).fetchone()[0],3)
            for path in ['admin','admin/config','admin/usage']:
                self.assertEqual(self.call(path,roles)[0],403)
            (g.DATA/'guest-trial.enabled').unlink()
            for path,body in [('chat/completions',chat),('decision',decision),('audio/speech',speech)]:
                self.assertEqual(self.call(path,roles,'POST',claims['sub'],body)[0],403)

    def test_participant_cap(self):
        if g.DEFAULTS["authenticated_default_user"]:
            self.skipTest("original gateway without participant patch")
        config = dict(g.DEFAULTS,chat_enabled=True,user_requests=99,user_daily_microusd=500000)
        with patch.object(g,"cfg",return_value=config), patch.object(g,"price_current"):
            for role in ["admin","premium","teacher","user"]:
                with self.subTest(role=role):
                    body = dict(provider="DeepSeek",model="deepseek-flash",stream=False,max_tokens=64,
                                messages=[dict(role="user",content="Hallo")])
                    # Independent subjects, same database. Groups stay in force.
                    budget = g.chat_body(body)[3]
                    with patch.object(g,"groups_for",return_value=[role]):
                        g.finish(g.reserve(role,[role],1,200000-budget,"OpenRouter",config))
                        self.assertEqual(self.call("chat/completions",[role],"POST",subject=role,body=body)[0],200)
                        self.assertEqual(self.call("chat/completions",[role],"POST",subject=role,body=body)[0],429)
        self.assertEqual(self.provider.call_count,4)

    def test_default_and_restricted_policy(self):
        claims = dict(active=True,iss=g.ISSUER,aud=[g.AUDIENCE],azp=g.CLIENT,
                      sub='a',exp=time.time()+60,resource_access={'other':{'roles':['admin']}})
        for fallback, expected in [(True,403),(False,403)]:
            config = dict(g.DEFAULTS,authenticated_default_user=fallback,chat_enabled=True)
            with patch.object(g,'kc_post',return_value=claims), patch.object(g,'cfg',return_value=config), patch.object(g,'price_current'):
                roles = g.token_claim('fixture')['cc_roles']
                body = dict(provider='DeepSeek',model='deepseek-flash',stream=False,max_tokens=64,
                            messages=[{'role':'user','content':'Hallo'}])
                self.assertEqual(self.call('chat/completions',roles,'POST',body=body)[0],expected)
        self.provider.assert_not_called()


if __name__ == '__main__':
    unittest.main()
