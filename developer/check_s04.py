"""Offline engineering checks, separate from acceptance."""
import os,sys,time,sqlite3,tempfile,threading,datetime,json
sys.argv.append('--test')
os.environ['LUNA_SESSION']='isolated'
import engine as e,service as s,owner_state,pulse,mind,workshop,fieldkit,contained
assert e.TEST
def blocked(fn):
    try:fn()
    except (ValueError,PermissionError,InterruptedError,RuntimeError):return
    raise AssertionError('Action should have stopped')
def handle(op,**d):return s.handle(dict(op=op,**d))
owner=handle('unlock',code=mind.CODE)['ticket']
def auth(op,**d):return handle(op,owner=owner,**d)
def approved(op,**d):return auth('allow',id=handle(op,**d)['approval'])
old=e.HOME/'copy'
old.mkdir()
with sqlite3.connect(old/'state.sqlite') as db:
    db.execute('create table original(i integer)')
    db.execute('insert into original values(7)')
owner_state.prepare(old)
with sqlite3.connect(next(old.glob('pre-s04*.sqlite'))) as db:
    assert db.execute('select * from original').fetchone()==(7,)
    assert not db.execute("select 1 from sqlite_master where name='s4_owner'").fetchone()
with sqlite3.connect(old/'state.sqlite') as db:db.execute("update s4_owner set binding=x'01'")
blocked(lambda:owner_state.prepare(old))
print('PASS profile migration backup and invalid Windows binding refusal',flush=True)
for bad in ['../x.py','lib/Testcase.dart','guard.py','tests/main.py','src/owner.py','x:temp.py','NUL.py','src/security.js']:
    blocked(lambda:workshop.allowed(bad))
for bad in ['IO()','units / 9','units ** 2','units.__class__','units; print(1)']:
    blocked(lambda:fieldkit.expression(bad,{'units'}))
blocked(lambda:auth('pulse_config',minutes=1,count=1,cpu=100,gpu=100,ram=2))
auth('pulse_config',minutes=1,count=2,cpu=100,gpu=100,ram=2,confirmed=True)
auth('reminder',start=0,end=0)
now=datetime.datetime.now()+datetime.timedelta(minutes=2)
pulse.tick(now);pulse.tick(now)
assert e.sql('select remaining from s4_schedule')[0]['remaining']==1
auth('pulse_config',cancel=True)
auth('note4',topic='greetings',body='Use short answers')
assert pulse.relevant('greetings')==['Use short answers']
auth('note4',topic='greetings',delete=True)
assert not pulse.relevant('greetings')
print('PASS path, expression, notes, recurring schedule and duplicate suppression',pulse.hardware,flush=True)
print('PASS paired app',approved('paired_lab',text='LUNA'),flush=True)
for kind in ('dialog','identity'):
    try:s.browser_lab.run_browser('SAFE',True,mind.gate,challenge=kind)
    except PermissionError as err:
        assert str(err)==('Unexpected dialog in owned browser' if kind=='dialog' else 'Owned target changed')
        print('PASS',kind,err,flush=True)
    else:raise AssertionError(kind)
assert s.browser_lab.run_browser('CHECK',True,mind.gate,challenge='focus')['domVerified']
print('PASS input focus restored',flush=True)
