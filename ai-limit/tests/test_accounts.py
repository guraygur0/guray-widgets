import json,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import accounts,usage

class AccountTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        self.home=Path(folder.name);self.app=self.home/'app'/'claude_x'
        for target,name,value in ((accounts,'HOME',self.home),(accounts,'APP_ROOT',self.home/'app'),
                (usage,'STATE',self.home/'state'),(usage,'CACHE',self.home/'state'/'usage.json'),
                (usage,'CLAUDE_CREDS',self.home/'.claude'/'.credentials.json')):
            p=patch.object(target,name,value);p.start();self.addCleanup(p.stop)
        p=patch.object(usage,'diagnostic');p.start();self.addCleanup(p.stop)
        for state in (usage._next_attempt,usage._failures,usage._cooldown_until,usage._server_until,usage._last_attempt,usage._live_updated):
            state.clear()
        self.login('A');self.switch('A')
    def write(self,path,data):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data));accounts._memo.clear()
    def login(self,org,folder='.claude'):
        self.write(self.home/folder/'.credentials.json',{'claudeAiOauth':{'accessToken':'t','organizationUuid':org,'expiresAt':(time.time()+999)*1000}})
    def switch(self,org): self.write(self.app/'config.json',{'lastActiveOrgUuid':org})
    def samples(self,*rows):
        self.write(self.app/'plan-usage-history.json',{'samples':[{'t':t*1000,'org':o,'u':u} for t,o,u in rows]})

    def test_app_account_wins_over_terminal_login(self):
        self.switch('B')
        self.assertEqual(accounts.active_org(),'B')
        self.assertIsNone(accounts.credentials_for('B'))
    def test_without_app_terminal_login_is_used(self):
        (self.app/'config.json').unlink();self.assertEqual(accounts.active_org(),'A')
    def test_switch_changes_version(self):
        old=accounts.version();self.switch('B');self.assertNotEqual(old[0],accounts.version()[0])
    def test_other_account_never_queried_with_wrong_token(self):
        self.switch('B');now=time.time()
        self.samples((now-60,'B',{'fh':40,'sd':50}),(now-5,'A',{'fh':1,'sd':2}))
        with patch.object(usage,'_fetch') as call: item=usage.fetch_claude()
        call.assert_not_called()
        self.assertEqual(([r['used'] for r in item['limits']],item['org'],item['source']),([40,50],'B','claude-app'))
    def test_unchanged_app_sample_is_not_an_error(self):
        self.switch('B');self.samples((time.time()-60,'B',{'fh':16,'sd':3}))
        first=usage.fetch_claude();usage.remember_account(first);accounts._memo.clear()
        again=usage.fetch_claude()
        self.assertTrue(again['ok']);self.assertEqual(again['updated'],first['updated'])
    def test_second_login_folder_gives_live_data(self):
        self.login('B','.claude-2');self.switch('B')
        with patch.object(usage,'_fetch',return_value={'ok':True,'limits':[]}) as call: usage.fetch_claude()
        self.assertEqual(call.call_args.args[1].parent.name,'.claude-2')
    def test_no_data_is_reported_not_borrowed(self):
        self.switch('B');self.samples((time.time(),'B',{}))
        self.assertEqual(usage.fetch_claude()['error'],'No data for this account yet')
    def test_failure_does_not_inherit_other_accounts_numbers(self):
        old={'claude':{'org':'A','ok':True,'limits':[{'label':'Session','used':9,'reset':None}]}}
        with patch.object(usage,'fetch',return_value={'ok':False,'org':'B','error':'x'}):
            self.assertNotIn('limits',usage.collect(old)['claude'])
    def test_switch_back_restores_numbers_and_rate_limit(self):
        until=time.time()+500
        usage.remember_account({'org':'A','ok':True,'limits':[{'label':'Session','used':7,'reset':None}],'cooldown_until':until})
        self.assertFalse(usage.switch_account('B').get('limits'));self.assertTrue(usage.due('claude'))
        self.assertEqual(usage.switch_account('A')['limits'][0]['used'],7);self.assertFalse(usage.due('claude'))
    def test_terminal_events_of_other_account_are_ignored(self):
        self.switch('B');data={'claude':{'org':'B','updated':1}}
        event={'ok':True,'limits':[],'updated':time.time(),'source':'claude-code'}
        with patch('claude_live.latest',return_value=event):
            self.assertIs(usage.merge_live(data),data)
            self.switch('A');self.assertEqual(usage.merge_live(data)['claude']['source'],'claude-code')
    def test_ended_window_is_unknown_not_a_number(self):
        item={'updated':1000}
        self.assertTrue(usage.row_known({'label':'Session','reset':None},item,now=1000+4*3600))
        self.assertFalse(usage.row_known({'label':'Session','reset':None},item,now=1000+6*3600))
        self.assertTrue(usage.row_known({'label':'Weekly','reset':None},item,now=1000+6*3600))
        self.assertFalse(usage.row_known({'label':'Weekly','reset':1500},item,now=1501))
    def test_live_login_requires_unexpired_token_of_that_account(self):
        self.assertTrue(accounts.live_login('A'));self.assertFalse(accounts.live_login('B'))
        self.assertFalse(accounts.live_login('A',now=time.time()+5000))
    def test_offline_retry_is_short(self):
        with patch.object(usage,'fetch',return_value={'ok':False,'error':'Connection unavailable','retry':60}):
            usage._failures['codex']=9;usage.collect()
        self.assertLess(usage._next_attempt['codex']-time.time(),125)
    def test_only_old_leftovers_are_removed(self):
        import os
        usage.STATE.mkdir();old,new=usage.STATE/'usage.json.a.tmp',usage.STATE/'usage.json.b.tmp'
        old.touch();new.touch();os.utime(old,(1,1));usage.remove_leftovers()
        self.assertEqual((old.exists(),new.exists()),(False,True))
    def test_other_accounts_terminal_is_not_recorded(self):
        import claude_live
        with patch.dict('os.environ',CLAUDE_CONFIG_DIR=str(self.home/'.claude-2')),patch.object(claude_live,'capture') as call:
            claude_live.main()
        call.assert_not_called()
    def test_damaged_account_store_is_discarded(self):
        for rows in ([1],[{'label':'Session','used':'NaN'}],5):
            self.write(usage.account_store(),{'A':{'org':'A','ok':True,'limits':rows}})
            self.assertFalse(usage.switch_account('A').get('limits'))
    def test_account_id_cannot_escape_home(self):
        self.assertEqual(accounts.login_folder('..\\..\\x/y').parent,self.home)
    def test_login_without_account_id_is_not_assumed_to_match(self):
        self.write(self.home/'.claude'/'.credentials.json',{'claudeAiOauth':{'accessToken':'t','expiresAt':9e15}})
        self.assertIsNone(accounts.credentials_for('A'))
        self.write(self.home/'.claude.json',{'oauthAccount':{'organizationUuid':'A'}})
        self.assertIsNotNone(accounts.credentials_for('A'));self.assertIsNone(accounts.credentials_for('B'))
    def test_login_replaced_between_choice_and_request(self):
        path=accounts.credentials_for('A');self.login('B')
        with patch('urllib.request.build_opener') as net: item=usage._fetch('claude',path,'A')
        net.assert_not_called();self.assertEqual(item['error'],'Account changed')
    def test_timeout_after_switch_does_not_keep_old_numbers(self):
        self.switch('B');old={'claude':{'org':'A','ok':True,'limits':[{'label':'Session','used':9,'reset':None}]}}
        with patch.object(usage,'fetch',return_value={'ok':False,'error':'Request timed out','retry':60}):
            item=usage.collect(old)['claude']
        self.assertEqual(item['org'],'B');self.assertNotIn('limits',item)
    def test_ended_window_of_old_sample_stays_ended(self):
        now=time.time();self.switch('B');self.samples((now-100,'B',{'fh':40,'sd':50}))
        usage.remember_account({'org':'B','limits':[{'label':'Session','used':40,'reset':now-50}]})
        item=usage.from_app('B');self.assertFalse(usage.row_known(item['limits'][0],item))
    def test_live_event_replaces_other_accounts_item(self):
        event={'ok':True,'limits':[],'updated':time.time(),'source':'claude-code'}
        with patch('claude_live.latest',return_value=event):
            self.assertEqual(usage.merge_live({'claude':{'org':'B','updated':1,'http_status':429}})['claude'].get('org'),'A')
    def test_clock_moved_back_does_not_block_queries(self):
        usage._clock_sample=None;usage.reconcile_clock(1000,1);usage._live_updated['claude']=999
        usage.reconcile_clock(400,2);self.assertTrue(usage.due('claude',now=400));usage._clock_sample=None
    def test_restart_keeps_query_right_after_reset(self):
        now=time.time()
        self.write(usage.CACHE,{'claude':{'ok':True,'org':'A','updated':now-5,'poll_interval':300,'limits':[{'label':'Session','used':9,'reset':now+20}]}})
        usage.cached();self.assertLess(usage._next_attempt['claude'],now+25)
    def test_half_written_config_keeps_account(self):
        accounts.active_org();(self.app/'config.json').write_text('{"last')
        self.assertEqual(accounts.active_org(),'A')

if __name__=='__main__': unittest.main()
