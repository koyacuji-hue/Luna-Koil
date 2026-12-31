"""Synthetic crash, cancellation and revocation tests. No access to live user state."""
import sys,os,tempfile,subprocess,sqlite3,time,threading,ctypes
sys.argv.append('--test')
os.environ['LUNA_SESSION']='synthetic'
import engine as e,service as s,mind as m,workshop as w
assert e.TEST and __debug__
def send(op,**d):return s.handle(dict(op=op,**d))
ticket=send('unlock',code=m.CODE)['ticket']
def approve(op,**d):
    return send('allow',id=send(op,**d)['approval'],owner=ticket)
path=e.Path(tempfile.mkdtemp(prefix='Race5-'))
(path/'AGENTS.md').write_text('Keep signatures')
approve('register',project=str(path))
started=threading.Event()
release=threading.Event()
original=w.inspect
def delay(root):
    files=original(root)
    started.set()
    if not release.wait(15):raise TimeoutError()
    return files
w.inspect=delay
errors=[]
def register():
    try:approve('register',project=str(path))
    except PermissionError:errors.append('revoked')
t=threading.Thread(target=register)
t.start()
try:
    assert started.wait(10)
    approve('unregister',project=str(path))
finally:
    release.set();t.join(15);w.inspect=original
assert errors==['revoked'] and not e.sql('select * from s4_projects')
print('PASS concurrent registration cannot reverse owner revocation',flush=True)
# Force termination around a real SQLite transaction. The database is synthetic.
for commit in [0,1]:
    db=e.HOME/f'crash{commit}.db'
    code="""import sqlite3,sys,time
db=sqlite3.connect(sys.argv[1])
db.execute('create table event(id integer primary key)')
db.execute('insert into event values(1)')
if int(sys.argv[2]):db.commit()
print('ready',flush=True)
time.sleep(30)"""
    proc=subprocess.Popen([sys.executable,'-I','-c',code,str(db),str(commit)],stdout=subprocess.PIPE)
    try:assert proc.stdout.readline().strip()==b'ready'
    finally:proc.kill();proc.wait(10)
    with sqlite3.connect(db) as conn:
        assert conn.execute('pragma integrity_check').fetchone()==('ok',)
        assert conn.execute('select count(*) from event').fetchone()==(commit,)
    conn.close()
print('PASS process kill before and after SQLite commit',flush=True)
db=sqlite3.connect(e.HOME/'limit.db')
db.execute('create table t(i blob)')
db.execute('pragma max_page_count=3')
try:db.execute('insert into t values(zeroblob(65536))')
except sqlite3.OperationalError as ex:assert ex.sqlite_errorcode==sqlite3.SQLITE_FULL
else:raise AssertionError()
assert db.execute('pragma integrity_check').fetchone()==('ok',)
assert db.execute('select count(*) from t').fetchone()==(0,)
db.close()
print('PASS SQLite page limit returned SQLITE_FULL without partial write',flush=True)
# Watch an actual descendant handle while killing only our own waiting parent.
marker=e.HOME/'started.txt'
child="import time,os,sys,pathlib;pathlib.Path(sys.argv[1]).write_text(str(os.getpid()));time.sleep(45)"
code="""import sys,contained,pathlib
contained.invoke([sys.executable,'-I','-c',sys.argv[1],sys.argv[2]],pathlib.Path(sys.argv[2]).parent,lambda:None)"""
proc=subprocess.Popen([sys.executable,'-B','-E','-s','-c',code,child,str(marker)],cwd=e.HERE)
k=ctypes.WinDLL('kernel32')
k.OpenProcess.restype=ctypes.c_void_p
try:
    for _ in range(150):
        if marker.exists() and marker.stat().st_size:break
        time.sleep(.05)
    handle=ctypes.c_void_p(k.OpenProcess(0x100000,False,int(marker.read_text())))
    assert handle.value and k.WaitForSingleObject(handle,0)==258
finally:
    proc.kill();proc.wait(10)
try:assert k.WaitForSingleObject(handle,5000)==0
finally:k.CloseHandle(handle)
print('PASS job object closed descendant after forced controller termination')
