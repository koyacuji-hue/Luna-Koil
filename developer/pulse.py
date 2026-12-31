"""Luna's Mind telemetry, explicit recurring summaries and editable local notes."""
import time, datetime, threading, subprocess, ctypes as c, re
import engine as e,mind


hardware={}
lock=threading.Lock()
def sample():
    def times():
        values=[c.c_ulonglong() for _ in range(3)]
        if not c.windll.kernel32.GetSystemTimes(*(c.byref(v) for v in values)):raise OSError()
        return [v.value for v in values]
    a=times()
    try:
        s=subprocess.check_output([r'C:\Windows\System32\nvidia-smi.exe','--query-gpu=utilization.gpu,memory.used,memory.total','--format=csv,noheader,nounits'],
             timeout=3,creationflags=subprocess.CREATE_NO_WINDOW)
        gpu,used,total=map(int,s.splitlines()[0].split(b','))
    except (OSError,ValueError,subprocess.SubprocessError):gpu=used=total=None
    time.sleep(.12)
    idle,kernel,user=[x-y for x,y in zip(times(),a)]
    return dict(cpu=round(100*(1-idle/max(kernel+user,1))),gpu=gpu,vram=used,total=total,at=int(time.time()))

def refresh():
    global hardware
    if lock.acquire(False):
        try:
            if time.time()-hardware.get('at',0)>5:hardware=sample()
        finally:lock.release()

def request(d):
    op=d['op']
    if op=='pulse_config':
        if d.get('cancel') is True:
            e.sql('delete from s4_schedule')
            mind.event('permission','schedule','Recurring health checks cancelled')
            return True
        values=[d[k] for k in ('minutes','count','cpu','gpu','ram')]
        if d.get('confirmed') is not True or not all(type(v)==int and 1<=v<=lim for v,lim in zip(values,[1440,100,100,100,64])):
            raise PermissionError()
        minutes,count,cpu,gpu,ram=values
        e.sql('insert or replace into s4_schedule values(1,?,?,?,?,?,?)',minutes,time.time()+minutes*60,count,cpu,gpu,ram)
        mind.event('permission','schedule',f'Owner enabled {count} local health reviews at {minutes} minute intervals')
    elif op=='note4':
        topic=d['topic'].strip()
        if not re.fullmatch('[a-zA-Z0-9 -]{2,50}',topic) or mind.sensitive.search(topic):raise ValueError()
        if d.get('delete') is True:
            e.sql('delete from s4_notes where topic=?',topic)
        else:
            body=d['body'].strip()
            mind.inspect_input(body)
            if not 1<=len(body)<=240 or mind.sensitive.search(body):raise ValueError()
            e.sql("insert or replace into s4_notes(topic,body,source,at) values(?,?,'owner',?)",topic,body,time.time())
        mind.event('permission','memory','Owner changed a local topic note')
    elif op=='forget4':
        if d.get('confirmed') is not True or type(d['id'])!=int:raise PermissionError()
        e.sql('delete from s4_topics where pattern=?',d['id'])
        e.sql('delete from s3_patterns where id=?',d['id'])
        mind.event('permission','memory','Owner deleted a strategy. Aggregate trials retained.')
    return True

def relevant(goal):
    words=set(re.findall(r'\w{3,}',goal.casefold()))
    rows=e.sql("select topic,body,at from s4_notes order by at desc limit 100")
    ranked=[]
    for row in rows:
        terms=set(row['topic'].casefold().split())
        score=len(terms&words)/len(terms|words)
        if score and time.time()-row['at']<30*86400:ranked.append((score,row['body']))
    return [v for _,v in sorted(ranked,reverse=True)[:2]]

def quiet(now):
    h=e.sql('select start,end from s3_hours')[0]
    a,b=h['start'],h['end']
    return a<=now.hour<b if a<=b else now.hour>=a or now.hour<b

def tick(now=None):
    current=now or datetime.datetime.now()
    if mind.mode!='ready' or e.active or mind.foreground_ops:return
    rows=e.sql('select * from s4_schedule where remaining>0 and due<=?',current.timestamp())
    if not rows or quiet(current):return
    cfg=rows[0]
    refresh()
    with mind.guard,e.lock:
        if mind.mode!='ready' or e.active or mind.foreground_ops or quiet(current):return
        if time.time()-hardware.get('at',0)>10 or hardware.get('gpu') is None:return
        if hardware['cpu']>cfg['cpu'] or hardware['gpu']>cfg['gpu'] or e.resources()['ram']<max(1.5,cfg['ram']):return
        claimed=e.sql('update s4_schedule set due=?,remaining=remaining-1 where id=1 and due=? and remaining>0 returning remaining',
                    current.timestamp()+60*cfg['minutes'],cfg['due'])
        if claimed:
            n=e.sql("select count(*) n from jobs where status in ('paused','failed','review')")[0]['n']
            mind.event('active','health_review',f'{n} unfinished jobs. '+('Review the latest checkpoint.' if n else 'No intervention indicated.')+f' {claimed[0]["remaining"]} reviews left.')

def panel(settings):
    if time.time()-hardware.get('at',0)>6 and not lock.locked() and mind.mode=='ready':
        threading.Thread(target=refresh,daemon=True).start()
    jobs=e.sql('select project,stage,status from jobs order by (status="running") desc,rowid desc limit 3')
    history=e.sql('select status from s2_run_status order by rowid desc limit 3')
    states=[x['status'] for x in jobs[:1]+history[:2]]
    mood='Simulation off'
    if settings['emotion']:
        failures=sum(x in ('failed','unverified') for x in states)
        mood=('Concern · work interrupted' if mind.mode!='ready' or 'paused' in states else
              'Frustration · repeated misses' if failures>=2 else 'Uncertainty · failed check' if failures else
              'Focused · work in progress' if e.active or mind.foreground_ops else
              'Satisfaction · verified outcome' if 'verified' in states else 'Resting · no active task')
    return dict(hardware=hardware,model=getattr(e,'last_inference',{}),mood=mood,
                projects=[dict(name=mind.safe(e.Path(row['project']).name),stage=mind.safe(row['stage']),status=row['status']) for row in jobs],
                schedule=e.sql('select * from s4_schedule'),notes=e.sql('select topic,body,source from s4_notes order by at desc limit 100'),
                lessons=e.sql("select at,summary from audit where tool in ('verification','reasoning_lesson','recovery','diagnosis','reasoning_transfer') order by id desc limit 5"))
