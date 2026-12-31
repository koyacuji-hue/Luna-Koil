import engine as e
import mind
import pulse
import desktop
import scratch_edit
import local_voice
import sprint2_reasoning as reasoning
import sprint2_vision as vision
import sprint2_perception as browser_lab
from sprint2_experience import Store
import time,datetime
import json, threading, webbrowser, hmac, sys
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
host='127.0.0.1:18182'
origin='http://'+host
token=e.uid()
experience=Store(e.sql)
from sprint3 import Coach
coach=Coach(e.sql)
SCOPE='local-reasoning-lab'
started=time.monotonic()
e.sql('create table if not exists s2_run_status(id text primary key, at text default current_timestamp, status text, verifier text, attempts integer, elapsed_ms integer)')
e.sql("update s2_run_status set status='interrupted' where status='running'")
prior=e.sql('select status,verifier,attempts,elapsed_ms from s2_run_status order by rowid desc limit 1')
if prior:mind.last_reasoning=dict(prior[0],summary='Restored local status only; outputs not retained')

e.sql('create table if not exists s3_receipts(kind text,ref text,primary key(kind,ref))')

def progress_tick(now=None):
    """Opt-in local job summaries only. Never dispatch tools or interpret a reminder label."""
    with mind.guard:
        if mind.mode!='ready' or e.active or mind.foreground_ops:return
        if not experience.settings()['proactive']:return
        stats=e.resources()
        if stats['ram']<1.5 or stats['disk']<1:return
        current=now or datetime.datetime.now()
        h=e.sql('select start,end from s3_hours')[0]
        a,b=h['start'],h['end']
        if (a<=current.hour<b if a<=b else current.hour>=a or current.hour<b):return
        due=coach.reminders(stats['ram'],False,True,current)['suggest']
        rows=e.sql("select id,status,attempts from jobs where status in ('paused','failed','review') order by rowid desc limit 30")
        if due:
            item=due[0]
            if not e.sql("select 1 from s3_receipts where kind='due' and ref=?",str(item['id'])):
                mind.event('active','scheduled_review',f"Goal #{item['id']} is due. {len(rows)} unfinished or review jobs in the latest 30. Review before resuming.")
                e.sql("insert or ignore into s3_receipts values('due',?)",str(item['id']))
        for row in rows:
            ref=row['id']+'-'+row['status']+'-'+str(row['attempts'])
            if not e.sql("select 1 from s3_receipts where kind='job' and ref=?",ref):
                suggestion={'failed':'Inspect the failure evidence before retrying.','paused':'Review checkpoints before resuming.','review':'Compare the proposed diff with the current source.'}
                mind.event('warning','unfinished',suggestion[row['status']],row['id'])
                e.sql("insert or ignore into s3_receipts values('job',?)",ref)
                break

def progress_worker():
    while True:
        try:
            pulse.tick()
            progress_tick()
        except Exception:
            mind.event('error','scheduled_review','Review unavailable. No action taken.')
        time.sleep(30)

def handle(d):return mind.dispatch(d,execute)
def execute(d):
    if not isinstance(d,dict):raise ValueError()
    op=d['op']
    if op=='unregister':
        import workshop
        return workshop.unregister(d)
    if op in ('register','develop','fieldkit'):
        import workshop
        return workshop.register(d) if op=='register' else workshop.enqueue(d)
    if op=='state':
        state=e.snapshot()
        state['events']=e.sql("select at, job, summary as detail from audit where job!='' order by id desc limit 35")
        for j in state['jobs']: j['goal']=mind.safe(j['goal'])
        return state
    if op=='history':
        thread=d['thread']
        if not e.re.fullmatch('[a-f0-9]{32}',thread):raise ValueError()
        return e.sql('select * from turns where thread=? order by rowid desc limit 50',thread)[::-1]
    if op=='strategy_reject':
        if d.get('confirmed') is not True or type(d['id'])!=int:raise PermissionError()
        coach.revise(d['id'])
        mind.event('permission','learning','Owner marked strategy stale. Future reuse disabled.')
        return True
    if op=='reminder':
        if d.get('done') is True:
            e.sql("update s3_reminders set status='done' where id=?",int(d['id']))
        elif 'start' in d:
            if not all(type(d[k])==int and 0<=d[k]<=23 for k in ('start','end')):raise ValueError()
            e.sql('update s3_hours set start=?,end=?',d['start'],d['end'])
        else:
            text=d['label'].strip()
            mind.inspect_input(text)
            if not 1<=len(text)<=120 or mind.sensitive.search(text) or not 1<=int(d['priority'])<=5 or not 0<=int(d['minutes'])<=525600:raise ValueError()
            e.sql("insert into s3_reminders(label,priority,due,status) values(?,?,?,'waiting')",text,int(d['priority']),time.time()+int(d['minutes'])*60)
        return True
    if op=='experience_status':
        active=bool(e.active or mind.foreground_ops)
        times=[x for x in (e.worker_started,mind.active_since) if x is not None]
        elapsed=max(0,time.monotonic()-min(times)) if times else 0
        result=dict(settings=experience.settings(),signal=experience.signal(active=active,failures=int(mind.last_reasoning.get('status')=='unverified'),elapsed_seconds=min(1_000_000,elapsed)),recall=experience.recall(SCOPE,'reasoning'),failures=experience.failure_records(SCOPE) if experience.settings()['learning'] else [])
        if mind.mode!='ready' or pulse.quiet(datetime.datetime.now()):result['signal']['proactive_prompt']=None
        return result
    if op=='experience_review':return experience.review(SCOPE)
    if op=='experience_failure_review':return experience.failure_records(SCOPE)
    if op=='experience_config':
        fields={k:d[k] for k in ('learning','emotion','curiosity','rest_minutes','proactive','tone') if k in d}
        result=experience.configure(**fields)
        if 'tone' in fields:e.sql('update profile set tone=?',fields['tone'])
        mind.event('permission','experience','Owner updated opt-in experience/personality settings')
        return result
    if op=='experience_delete':
        if d.get('confirmed') is not True:raise PermissionError()
        result=experience.delete_failure(SCOPE,d['record_id']) if d.get('category')=='failure' else experience.delete(SCOPE,d['record_id'])
        mind.event('permission','experience','Owner removed a scoped experience record')
        return result
    if op=='reasoning_lab':
        mind.gate()
        start=time.monotonic()
        run_id=e.uid()
        e.sql("insert into s2_run_status(id,status,verifier,attempts,elapsed_ms) values(?,'running','pending',0,0)",run_id)
        memory=experience.recall(SCOPE,'reasoning')
        mapping={'filter':['filter'],'aggregate':['sum','average'],'transform':['map','lower','upper'],'group':['group_sum','group_count'],'sort':['sort']}
        hints=[op for row in memory if row.get('eligible') or row.get('promotion_eligible') for op in mapping.get(row['strategy'],[])]
        failed_hints=[op for row in memory if not row.get('last_verified_pass',True) for op in mapping.get(row['strategy'],[])]
        if experience.settings()['learning']:
            failed_hints += [op for row in experience.failure_records(SCOPE)[:6] for op in mapping.get(row['strategy'],[])]
        mind.event('active','experience',f'{len(hints)} promoted operation hints and {len(failed_hints)} prior failure hints recalled; neither overrides independent verification')
        mind.last_reasoning={'objective':mind.safe(d['goal']),'status':'running','summary':'Planning alternatives','prediction':'Awaiting plan','confidence':'Not verified'}
        def emit(row):
            mind.gate()
            k=row['kind']
            ops=row.get('operations')
            desc=row['summary']+(' | '+json.dumps(ops) if ops else '')
            mind.last_reasoning.update(summary=row['summary'],prediction=row['summary'] if k=='prediction' else mind.last_reasoning.get('prediction',''))
            mind.event('warning' if k in ('diagnosis','replan') else 'ok' if k=='verification' and 'passed' in row['summary'] else 'active','reasoning_'+k,desc)
        try:
            r=coach.run(d['goal'],d['data'],d.get('expected'),lambda prompt,system:e.infer(prompt,system,response_format={'type':'json_object','schema':reasoning.PLAN_SCHEMA}),emit=emit,check=mind.gate,experience=hints,criteria=d.get('criteria'),failed_experience=failed_hints,learning=experience.settings()['learning'])
            mind.gate()
            mind.last_reasoning.update(forecast=r['forecast'],subgoals=[x.get('operations',[]) for x in r['attempts']],missing=r.get('missingKnowledge',''))
            # Only independently evaluated attempts become experience, never a generated plan.
            for row in r.get('attempts',[]):
                ops=row.get('operations',[])
                category=('group' if any(x.startswith('group_') for x in ops) else 'filter' if 'filter' in ops else 'sort' if 'sort' in ops else 'aggregate' if any(x in ('sum','average','count','min','max') for x in ops) else 'transform' if len(ops)>0 else 'mixed')
                if 'expected_match' not in row:
                    if row.get('status') in ('invalid-plan','tool-error'):experience.record_failure(SCOPE,'reasoning',category,row['status'])
                    continue
                checker=r.get('evidence',{}).get('checker')
                if checker in ('typed_exact','independent_check'):
                    experience.record(SCOPE,'reasoning',category,checker,bool(row['expected_match'] and row.get('prediction_match')),elapsed_ms=row.get('elapsed_ms'))
            # End-to-end elapsed time belongs to the completed scoped strategy only.
            r['elapsedMs']=int((time.monotonic()-start)*1000)
            mind.last_reasoning.update(status=r['status'],summary=r.get('summary','Independent checks did not pass'),confidence=r['confidence'],actual=r.get('evidence',{}),elapsedMs=r['elapsedMs'])
            r['experience']=experience.recall(SCOPE,'reasoning')
            r['recallReceipt']={'promotedOperationHints':len(hints),'failureOperationHints':len(failed_hints)}
            e.sql('update s2_run_status set status=?,verifier=?,attempts=?,elapsed_ms=? where id=?',r['status'],r.get('evidence',{}).get('checker','none'),len(r.get('attempts',[])),r['elapsedMs'],run_id)
            return r
        except Exception:
            status='interrupted' if mind.mode!='ready' else 'unverified'
            e.sql('update s2_run_status set status=?,elapsed_ms=? where id=?',status,int((time.monotonic()-start)*1000),run_id)
            mind.last_reasoning.update(status=status,summary='No verified output promoted',confidence='Unknown')
            raise
    if op=='paired_lab':
        from contained import invoke
        if e.resources()['ram']<1.5:raise MemoryError()
        rc,msg=invoke([str(browser_lab.POWERSHELL),'-NoProfile','-NonInteractive','-File',str(e.HERE/'pair.ps1'),d['text']],e.HERE,mind.gate,20)
        if rc or msg.strip()!='UIA 2 verified':raise PermissionError('Windows hierarchy or marker changed')
        mind.event('ok','uia','Two private window hierarchies, process identity and marker confirmed')
        mind.gate()
        r=browser_lab.run_browser('CHECK '+d['text'],approved=True,gate=mind.gate)
        if not r['domVerified'] or not r['visualChanged'] or not r['ocrMatched']:raise ValueError('Browser verification incomplete')
        return dict(r,windowsVerified=2)
    if op=='browser_lab':
        mind.gate()
        if e.resources()['ram']<1:raise MemoryError('Insufficient available RAM for disposable Edge')
        r=browser_lab.run_browser(d['text'],approved=True,gate=mind.gate)
        mind.gate()
        experience.record('local-browser-lab','perception','direct','readback',bool(r.get('domVerified') and r.get('visualChanged') and r.get('ocrMatched')))
        return r
    if op=='vision_lab':return vision.describe(d['image'],d['text'],e.infer,mind.gate)
    if op=='health':
        try: local=e.api(18181,'models',e.LOCAL,timeout=3)['data'][0]['id']
        except Exception:local='offline'
        return dict(local=local,lunaCore='Workspace and memory modules imported',lunaControl='Dry-run, private native editor and supervised disposable Edge available',external='Disabled',vision=e.os.getenv('LUNA_VISION')=='1')
    if op=='chat':return e.chat(dict(d,model='Qwen',offline=True,approve=False))
    if op=='remember':
        value=d['text'].strip()
        if not value or len(value)>600:raise ValueError()
        e.remember('chat',value)
        return True
    if op=='index':
        files=e.index(e.root_for(d['project']))
        return dict(count=len(files),names=list(files)[:100])
    if op=='queue':
        # Actual edits/commands stay inside the provided synthetic lab.
        # Other selected projects are indexed read-only; proposal is saved in a scratch directory.
        if d['project']!='flutter-lab' and d.get('readOnlyConfirmed') is not True:raise PermissionError()
        return e.enqueue(d['goal'],d['project'])
    if op in ('stop','resume'):
        if not e.re.fullmatch('[a-f0-9]{32}',d['id']):raise ValueError()
        e.control(d['id'],op)
        return True
    if op=='scratch_edit':
        if d.get('readOnlyConfirmed') is not True:raise PermissionError()
        return scratch_edit.draft(d['project'],d['file'],d['goal'],examples=d.get('examples'))
    if op=='voice':return local_voice.speak(d['text'])
    if op=='native_editor':
        if d.get('confirmed') is not True:raise PermissionError()
        return desktop.native_editor(d['text'],d.get('ocr') is True)
    if op=='desktop_preview':return desktop.run_preview(d['commands'])
    if op=='desktop_plan':return desktop.plan(d['goal'],e.infer)
    raise ValueError()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,code,body=b'',mime='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; media-src data:; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Host')!=host or self.path!='/':return self.send(403)
        self.send(200,(e.HERE/'index.html').read_bytes(),'text/html; charset=utf-8')
    def do_POST(self):
        # Drain only a small bounded body before closing on rejected credentials;
        # Windows can otherwise reset a connection while the client is still sending.
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<400000:raise ValueError()
            self.connection.settimeout(8)
            body=self.rfile.read(n)
            if len(body)!=n:raise ValueError()
        except Exception:return self.send(400,b'{"error":"Invalid request body."}')
        if self.path!='/api' or self.headers.get('Host')!=host or self.headers.get('Origin')!=origin or not hmac.compare_digest(self.headers.get('Authorization',''),token):
            mind.event('blocked','access','Invalid session or origin')
            return self.send(403)
        try:
            self.connection.settimeout(None)
            parsed=json.loads(body)
            if n>=36000 and parsed.get('op')!='vision_lab':raise ValueError()
            result=handle(parsed)
        except Exception:return self.send(400,b'{"error":"Check input, workspace permissions or local model availability."}')
        self.send(200,json.dumps(result).encode())
def server():return ThreadingHTTPServer(('127.0.0.1',18182),Handler)
if __name__=='__main__':
    s=server()
    threading.Thread(target=e.work,daemon=True).start()
    threading.Thread(target=progress_worker,daemon=True).start()
    print('Owner code for Luna Mind and approvals:',mind.CODE,flush=True)
    print('Luna Koil running. Keep this window open.',flush=True)
    if '--no-browser' not in sys.argv:webbrowser.open(origin+'/#'+token)
    try:s.serve_forever()
    except KeyboardInterrupt:
        mind.suspend('paused')
        for _ in range(100):
            if not e.active and not mind.foreground_ops:break
            e.time.sleep(.1)
    finally:s.server_close()
