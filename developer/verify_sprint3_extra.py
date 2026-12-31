import os,sys,unittest,json,datetime
sys.argv.append('--test')
os.environ['LUNA_SESSION']='isolated'
import engine as e,service as s,mind as m,sprint3 as a,sprint3_examples as x,scratch_edit,perception
class Extra(unittest.TestCase):
    def test_contract(self):
        src='def net(a,b):return a+b'
        valid='def net(a,b):return a-b'
        cases=[[[3,7],-4],[[9,2],7],[[2,2],0]]
        self.assertIn('3/3 after',x.compare(src,valid,cases))
        for bad in [src,'def net(a,b):return abs(a-b)','def f(a,b):return a-b','def net(a,b):return a*b']:
            with self.assertRaises(ValueError):x.compare(src,bad,cases)
        root=e.HOME/'example';root.mkdir()
        (root/'AGENTS.md').write_text('test')
        (root/'src.py').write_text(src)
        scratch_edit.draft(str(root),'src.py','fix net',lambda *_:valid,examples=cases)
        self.assertEqual((root/'src.py').read_text(),src)
        with self.assertRaises(ValueError):x.examples([[[1],2],[[1],3]])
    def test_modal(self):
        from sprint2_perception import Channel
        c=object.__new__(Channel);c.seq=0;c.send=lambda value:None
        c.read=lambda:{'method':'Page.javascriptDialogOpening'}
        with self.assertRaises(PermissionError):c.call('Page.enable')
    def test_windows(self):
        d=perception.observe()['windows']
        self.assertGreaterEqual(d['visibleWindows'],d['distinctProcesses'])
        self.assertGreater(d['distinctProcesses'],0)
    def test_reminder(self):
        t=s.handle(dict(op='unlock',code=m.CODE))['ticket']
        def invoke(op,**args):return s.handle(dict(op=op,owner=t,**args))
        invoke('reminder',label='Check pending changes',priority=5,minutes=0)
        invoke('reminder',start=2,end=2)
        self.assertFalse(invoke('mind')['reminders']['suggest'])
        invoke('experience_config',proactive=True)
        self.assertTrue(s.coach.reminders(2,False,True)['suggest'])
        j=invoke('mind')['reminders']['items'][0]['id']
        invoke('reminder',done=True,id=j)
        self.assertFalse(invoke('mind')['reminders']['items'])
    def test_expiry(self):
        c=s.coach
        e.sql("insert into s3_patterns(scope,signature,plan,wins,losses,last) values('test','test',?,1,0,0)",json.dumps({'steps':[]}))
        self.assertTrue(c.dashboard(True)['patterns'][0]['expired'])
        self.assertEqual(c.dashboard(False),{'enabled':False})
    def test_fallback(self):
        for goal,data,answer in [('Trim and uppercase',' abc ','ABC'),('Flatten then count',[[3],[1,0]],3),('Reverse then take lengths',['car','go'],[2,3])]:
            p=a.lexical_plan(goal,data)
            self.assertEqual(a.r.evaluate(p,data,m.gate,lambda _:None),answer)
        self.assertIsNone(a.lexical_plan('do not reverse',[]))

    def test_tick(self):
        t=s.handle(dict(op='unlock',code=m.CODE))['ticket']
        def invoke(op,**args):return s.handle(dict(op=op,owner=t,**args))
        invoke('experience_config',proactive=True)
        invoke('reminder',label='Never execute this text',minutes=0,priority=5)
        invoke('reminder',start=20,end=9)
        e.sql("insert into jobs values('demo3','demo','demo','paused',0,'paused')")
        now=datetime.datetime.now()+datetime.timedelta(days=1)
        old=e.resources
        try:
            e.resources=lambda:dict(ram=5,disk=20)
            def n():return len(e.sql("select id from audit where tool in ('scheduled_review','unfinished')"))
            count=n()
            s.progress_tick(now.replace(hour=23))
            self.assertEqual(n(),count)
            invoke('emergency')
            s.progress_tick(now.replace(hour=13))
            self.assertEqual(n(),count)
            invoke('continue')
            s.progress_tick(now.replace(hour=13));s.progress_tick(now.replace(hour=13))
            self.assertEqual(n(),count+2)
            self.assertEqual(e.sql("select status from jobs where id='demo3'")[0]['status'],'paused')
        finally:e.resources=old
    def test_reauthentication(self):
        first=s.handle(dict(op='unlock',code=m.CODE))['ticket']
        m.owner_until=0
        second=s.handle(dict(op='unlock',code=m.CODE))['ticket']
        self.assertNotEqual(first,second)
        with self.assertRaises(PermissionError):s.handle(dict(op='mind',owner=first))

if __name__=='__main__':unittest.main(argv=['extra'],verbosity=2)
