"""Independent Sprint 02 containment checks using only synthetic temp paths."""
import sys,os,threading,time,pathlib,tempfile,subprocess
sys.argv.append('--test');os.environ['LUNA_SESSION']='synthetic'
import engine as e,mind as m,service as s
p=e.HOME/'owned-fixture';p.mkdir()
(p/'AGENTS.md').write_text('synthetic fixture',encoding='utf8')
(p/'marker.py').write_text('x=1',encoding='utf8')
assert e.read_scoped_bytes(p,'marker.py',20)==b'x=1'
os.link(p/'marker.py',p/'alias.py')
try:e.read_scoped_bytes(p,'marker.py',20)
except PermissionError:pass
else:raise AssertionError('Hardlink accepted')
q=e.HOME/'outside-fixture';q.mkdir();(q/'marker.py').write_text('outside fixture',encoding='utf8')
j=p/'junction'
cmd=["powershell.exe","-NoProfile","-NonInteractive","-Command","New-Item -ItemType Junction -Path $env:LUNA_TEST_JUNCTION -Target $env:LUNA_TEST_TARGET | Out-Null"]
env=dict(os.environ,LUNA_TEST_JUNCTION=str(j),LUNA_TEST_TARGET=str(q))
r=subprocess.run(cmd,env=env,capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
if r.returncode==0:
    try:e.read_scoped_bytes(p,'junction/marker.py',100)
    except PermissionError:print('PASS real junction and hardlink denial',flush=True)
    else:raise AssertionError('Junction accepted')
else:print('Junction creation unavailable; hardlink denial passed',flush=True)
# Synthetic Flutter work, no model. Real child-tree cancel after launching the slow test.
root=e.HOME/'cancel-flutter';root.mkdir()
for name,value in e.fixture.items():
    f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(value,encoding='utf8')
(root/'test/score_test.dart').write_text("import 'package:flutter_test/flutter_test.dart';\nvoid main(){ test('slow synthetic', () async { await Future.delayed(const Duration(seconds: 30)); expect(1,1); }); }\n",encoding='utf8')
e.command('security-fixture',root,'deps')
original=e.subprocess.Popen;created=[];entered=threading.Event();out=[]
def track(*args,**kw):
    child=original(*args,**kw)
    # Track only the owned Flutter verify invocation (taskkill subprocess not counted).
    if args and isinstance(args[0],list) and args[0] and args[0][0]==e.FLUTTER:
        created.append(child);entered.set()
    return child
e.subprocess.Popen=track
def verify():
    try:e.command('security-fixture',root,'verify')
    except BaseException as ex:out.append(type(ex).__name__)
t=threading.Thread(target=verify);t.start();assert entered.wait(10);time.sleep(1)
assert created[0].poll() is None
at=time.monotonic();m.suspend('stopped');t.join(15);e.subprocess.Popen=original
assert not t.is_alive() and out==['InterruptedError'] and created[0].poll() is not None,(out,created[0].poll())
print('PASS real Flutter owned child-tree stop, drain ms',round(1000*(time.monotonic()-at)),flush=True)
# A process crash simulation preserves paused job state and interrupted general task journal.
e.sql("insert into s2_run_status(id,status,verifier,attempts,elapsed_ms) values('recovery-test','running','pending',0,0)")
owner=s.handle({'op':'unlock','code':m.CODE})['ticket']
s.handle({'op':'experience_config','owner':owner,'learning':True})
s.experience.record('local-reasoning-lab','reasoning','direct','typed_exact',True)
parent=e.HOME/'restored';target=parent/'LunaDeveloper';target.mkdir(parents=True)
import shutil
with e.db_lock:shutil.copy2(e.HOME/'state.sqlite',target/'state.sqlite')
code="import os,sys;os.environ['LOCALAPPDATA']=sys.argv[1];import service as s,mind as m;assert m.mode=='stopped';assert s.e.sql(\"select status from s2_run_status where id='recovery-test'\")[0]['status']=='interrupted';assert s.experience.review('local-reasoning-lab');print('PASS separate isolated restart: stopped mode, interrupted reasoning status, experience retained')"
subprocess.run([sys.executable,'-B','-c',code,str(parent)],cwd=e.HERE,check=True)
print('SPRINT 02 SECURITY PASS')
