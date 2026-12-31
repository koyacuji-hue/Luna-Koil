"""Isolated controller and tool measurements. No inference server required."""
import os,sys,threading,ctypes as c,time,statistics
sys.argv.append('--test')
os.environ['LUNA_SESSION']='bench'
import engine as e,service as s,mind,pulse,contained
assert e.TEST
def memory():
    buf=(c.c_size_t*12)()
    if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(buf),c.sizeof(buf)):raise OSError()
    return round(buf[2]/2**20,2)
def measure(name,fn,count):
    trials=[]
    for i in range(count):
        t=time.perf_counter()
        fn()
        trials.append(round((time.perf_counter()-t)*1e6))
    print(name,'us n',count,'median',statistics.median(trials),'mean',round(statistics.mean(trials)),'min',min(trials),'max',max(trials),flush=True)
threading.Thread(target=e.work,daemon=True).start()
threading.Thread(target=s.progress_worker,daemon=True).start()
start=time.perf_counter();cpu=time.process_time()
time.sleep(12)
print('Idle worker CPU ms',round((time.process_time()-cpu)*1000),'in seconds',round(time.perf_counter()-start,2),'working set MiB',memory(),flush=True)
print('Hardware snapshot',pulse.sample(),e.resources(),flush=True)
def tool():
    rc,out=contained.invoke([e.GIT,'--version'],e.HOME,e.check,10)
    assert rc==0 and 'git version' in out
measure('Git version through job relay',tool,5)
measure('One audit write',lambda:mind.event('active','bench','one operational summary'),30)
measure('Empty strategy lookup',lambda:e.sql('select * from s3_patterns where scope=?','bench'),50)
