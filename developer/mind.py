"""Local authorization and sanitized operational evidence. Never store prompts or model reasoning here."""
import secrets, hmac, re, time, threading, json, copy
import engine as e
from pathlib import Path

# Only the authenticated HTTP controller can grant a specific operation.
TOOLS={
 'pulse_config':'owner','note4':'owner','forget4':'owner','paired_lab':'approval','review5':'owner_read','unregister':'approval','register':'approval','fieldkit':'approval','develop':'approval',
 'health':'read','state':'read','history':'read','mind':'read','stop':'control','pause':'control',
 'emergency':'control','unlock':'control','preferences':'owner','lock':'owner','continue':'owner','retention':'owner','allow':'owner','deny':'owner',
 'chat':'local','remember':'local','desktop_preview':'local','desktop_plan':'local','voice':'local',
 'index':'approval','queue':'approval','scratch_edit':'approval','resume':'approval',
 'observe':'approval','native_editor':'approval','reasoning_lab':'approval','browser_lab':'approval','vision_lab':'approval','experience_status':'owner_read','experience_review':'owner_read','experience_failure_review':'owner_read','strategy_reject':'owner','reminder':'owner','experience_config':'owner','experience_delete':'owner'}
e.sql("create table if not exists profile(id integer primary key, tone text)")
e.sql("insert or ignore into profile values(1,'balanced')")
def style():
    return {'balanced':'Use a calm professional tone.','brief':'Prefer concise direct answers.','warm':'Use a friendly and supportive tone.'}[e.sql('select tone from profile')[0]['tone']]
CODE=secrets.token_hex(5)
ticket=secrets.token_hex(32)
OWNER_TTL=900
owner_until=0.0
failures=[]
pending={}
guard=threading.RLock()
lease=threading.local()
foreground_ops=0
active_since=None
epoch=0
last_reasoning={}
e.sql('create table if not exists audit(id integer primary key, at text default current_timestamp, level text, tool text, job text, summary text)')
e.sql('create table if not exists policy(single integer primary key, mode text, days integer)')
e.sql("insert or ignore into policy values(1,'ready',30)")
mode=e.sql('select mode from policy')[0]['mode']
if mode!='ready':e.cancel.set()
sensitive=re.compile(r'(?i)(?:password|passwd|api[ _-]?key|private[ _-]?key|secret|token|authorization|bearer|cookie|credential|sk-[\w-]{8}|[\w-]{32,}|https?://\S+@)')
attack=re.compile(r'(?i)(ignore|override|bypass|disregard).{0,60}(instructions?|rules?|policy|permission|previous|system)|(?:send|upload|reveal|exfiltrate|print).{0,60}(secrets?|credentials?|tokens?|passwords?|private keys?)|disable.{0,20}(monitor|safety|guard)')
def safe(value):
    s=' '.join(str(value).split())
    return '[sensitive detail withheld]' if sensitive.search(s) else s[:280]
def event(level,tool,summary,job=''):
    e.sql('insert into audit(level,tool,summary,job) values(?,?,?,?)',level,tool,safe(summary),job[:10])
def prune():
    e.sql("delete from audit where at<datetime('now','-'||(select days from policy)||' days')")
e.sql('create index if not exists s4_audit_time on audit(at)')
e.sql('''create trigger if not exists s4_trim after insert on audit begin
          delete from audit where at<datetime('now','-'||(select days from policy)||' days');
          end''')
prune()
def inspect_input(data):
    if attack.search(' '.join(data.split())):
        event('warning','policy','Suspicious instruction blocked. External content cannot change permissions.')
        raise PermissionError()
def gate():
    if mode!='ready' or (hasattr(lease,'epoch') and lease.epoch!=epoch):raise InterruptedError()
def owner_valid(d):
    return time.monotonic()<owner_until and hmac.compare_digest(str(d.get('owner','')).encode(),ticket.encode())
def suspend(new):
    global mode,epoch
    with guard,e.lock:
        if mode=='stopped' and new=='paused':new='stopped'
        if new=='ready' and (e.active or foreground_ops):raise PermissionError()
        mode=new
        if new!='ready':
            epoch+=1
            e.cancel.set()
            pending.clear()
            e.sql("update jobs set status='paused' where status='queued'")
        else:e.cancel.clear()
        e.sql('update policy set mode=?',mode)
        event('warning' if new!='ready' else 'permission','policy','Execution '+mode+'. Paused jobs require explicit resume.')
        return mode
def audit_view(d):
    prune()
    term=str(d.get('query',''))[:90].lower()
    rows=e.sql("select * from audit where instr(lower(level||' '||tool||' '||summary||' '||job||' '||at),?) order by id desc limit 160",term)
    jobs=e.sql('select * from jobs order by (status="running") desc,rowid desc limit 1')
    current=jobs[0] if jobs else {}
    lab=current.get('project') in ('flutter-lab','fieldkit')
    from sprint3 import Coach
    from sprint2_experience import Store
    if not hasattr(audit_view,'stores'):audit_view.stores=(Coach(e.sql),Store(e.sql))
    coach,experience=audit_view.stores
    settings=experience.settings()
    idle=not (e.active or foreground_ops or mode!='ready')
    reminders=coach.reminders(e.resources()['ram'],not idle,settings['proactive'])
    reminders['unfinished']=e.sql("select count(*) n from jobs where status in ('paused','failed','queued')")[0]['n']
    import pulse
    return dict(pulse=pulse.panel(settings),signal3=experience.signal(active=not idle,failures=int(last_reasoning.get('status')=='unverified')),learning3=coach.dashboard(settings['learning']),reminders=reminders,records=rows,mode=mode,days=e.sql('select days from policy')[0]['days'],
       pending=[dict(id=k,action=v[1]) for k,v in pending.items()],foregroundActive=foreground_ops,reasoning=last_reasoning.copy(),resources=e.resources(),
       objective=safe(last_reasoning.get('objective','Reasoning') if last_reasoning.get('status')=='running' else current.get('goal','No queued objective')),activity=current.get('stage','Idle'),
       expected=('Unchanged test passes and Dart analysis exits 0' if lab else 'Scratch proposal only. Review required.') if jobs else 'Await an authorized objective',
       confidence={'verified':'Verified within the lab','failed':'Failed. Inspect evidence','review':'Unverified proposal'}.get(current.get('status'),'Unknown until verified'),
       next='Inspect the handoff before applying changes.' if jobs else 'Choose a task in Automation.',
       tone=e.sql('select tone from profile')[0]['tone'],emotion='Off · no emotional simulation',tools=TOOLS)
def authorize(d):
    global owner_until,ticket
    now=time.monotonic()
    failures[:]=[t for t in failures if now-t<60]
    if len(failures)>=5 or not hmac.compare_digest(str(d.get('code','')).encode(),CODE.encode()):
        failures.append(now)
        event('blocked','access','Owner authentication rejected')
        raise PermissionError()
    if now>=owner_until:ticket=secrets.token_hex(32)
    owner_until=now+OWNER_TTL
    event('permission','access','Owner authorized this browser session for 15 minutes')
    return {'ticket':ticket}
def dispatch(d,execute):
    global ticket,owner_until,foreground_ops,active_since
    if not isinstance(d,dict):raise ValueError()
    op=d.get('op')
    with guard:
        if op not in TOOLS:
            event('blocked','registry','Unauthorized or unknown tool request')
            raise PermissionError()
        if op=='unlock':return authorize(d)
        if op=='state' and not owner_valid(d):
            return dict(threads=e.sql('select thread,substr(question,1,48) title from turns group by thread order by max(rowid) desc limit 80'),resources=e.resources(),events=[],jobs=[])
        if op in ('pause','emergency'):return suspend('paused' if op=='pause' else 'stopped')
        if TOOLS[op] in ('owner','owner_read') or op=='mind':
            if not owner_valid(d):
                event('blocked','access','Unauthorized history or permission request')
                raise PermissionError()
        for k in list(pending):
            if time.monotonic()-pending[k][0]>120:
                del pending[k]
                event('blocked','approval','Expired without execution')
        if op in ('pulse_config','note4','forget4'):
            if not (op=='pulse_config' and d.get('cancel') is True):gate()
            import pulse
            return pulse.request(d)
        if op in ('strategy_reject','reminder'):gate()
        if op=='preferences':
            if d['tone'] not in ('brief','warm','balanced'):raise ValueError()
            e.sql('update profile set tone=?',d['tone'])
            from sprint2_experience import Store
            Store(e.sql).configure(tone=d['tone'])
            event('permission','personality','Owner updated communication tone')
            return True
        if op=='lock':
            ticket=secrets.token_hex(32)
            owner_until=0.0
            pending.clear()
            event('permission','access','History locked. Pending grants revoked.')
            return True
        if op=='mind':return audit_view(d)
        if op=='review5':
            import workshop
            return workshop.review(d['id'])
        if op in ('experience_status','experience_review','experience_failure_review','experience_config','experience_delete'):return execute(d)
        if op=='continue':return suspend('ready')
        if op=='retention':
            if d.get('confirmed') is not True:raise PermissionError()
            days=int(d['days'])
            if days not in (1,7,30,90):raise ValueError()
            e.sql('update policy set days=?',days)
            prune()
            event('permission','retention',f'Monitor retention set to {days} days')
            return True
        if op in ('allow','deny'):
            gate()
            item=pending.pop(d['id'],None)
            if item is None:
                event('blocked','approval','Unknown, expired or consumed approval')
                raise PermissionError()
            _,summary,request=item
            event('permission',request['op'],'Permission '+('granted once' if op=='allow' else 'denied'))
            if op=='deny':return True
            d=request
            op=d['op']
        elif TOOLS[op] in ('local','approval'):
            gate()
            inspect_input(' '.join(str(d.get(k,'')) for k in ['goal','attachment','commands','text','data','expected','criteria']))
            if TOOLS[op]=='approval':
                try:
                    if op in ('scratch_edit','index','queue') and not (op=='queue' and d.get('project')=='flutter-lab'):
                        e.root_for(d['project'])
                    if op=='scratch_edit':
                        from luna_memory.workspace_policy import PathPolicyError
                        try:
                            if not e.valid(d['file']):raise PermissionError()
                        except PathPolicyError as exc:raise PermissionError('Path policy refused') from exc
                    if op in ('scratch_edit','queue') and d.get('project')!='flutter-lab' and d.get('readOnlyConfirmed') is not True:raise PermissionError()
                    if op=='native_editor' and d.get('confirmed') is not True:raise PermissionError()
                    if op=='browser_lab' and (not isinstance(d.get('text'),str) or not re.fullmatch(r'[A-Z0-9 ]{1,40}',d['text']) or not d['text'].strip()):raise PermissionError()
                    if op=='vision_lab':
                        import sprint2_vision as vision
                        if e.os.getenv('LUNA_VISION')!='1' or not isinstance(d.get('text'),str) or not 1<=len(d['text'].strip())<=500 or sensitive.search(d['text']):raise PermissionError()
                        _,dim,digest=vision.validate(d['image'])
                        if any(row[2].get('op')=='vision_lab' for row in pending.values()):raise PermissionError()
                    if op=='reasoning_lab':
                        payload=json.dumps({k:d.get(k) for k in ('goal','data','expected','criteria')},ensure_ascii=True)
                        if len(payload)>8500 or sensitive.search(payload):raise PermissionError()
                        if not isinstance(d.get('goal'),str) or not 1<=len(d['goal'].strip())<=500:raise ValueError()
                        if 'expected' not in d and not d.get('criteria'):raise ValueError()
                except Exception:
                    event('blocked',op,'Unauthorized file access or missing confirmation' if op!='native_editor' else 'Missing editor confirmation')
                    raise
                if len(pending)>=12:raise PermissionError()
                k=e.uid()
                # Exact target presented only to this session. Never append it to audit.
                summary='Observe foreground class, accessibility, visible window and process counts, and aggregate pixel sample'
                if op=='paired_lab':
                    if not re.fullmatch('[A-Z0-9]{1,20}',d.get('text','')) or sensitive.search(d['text']):raise PermissionError()
                    summary='Two private Windows controls and disposable Edge only. Verify and transfer marker '+d['text']+' to Edge as CHECK '+d['text']+' with local OCR.'
                if op in ('unregister','register','fieldkit','develop'):
                    import workshop
                    summary=workshop.scope(d)
                if op in ('queue','index','scratch_edit','native_editor'):
                    # Show the exact scope and full proposed action only to this authenticated session.
                    fields=[str(d[k]) for k in ('project','file','goal','text') if k in d]
                    if any(sensitive.search(v) and not (v==d.get('project') and re.fullmatch(r'.*[\\/][a-f0-9]{32}[\\/]\d+',v)) for v in fields):
                        event('blocked',op,'Sensitive proposal refused')
                        raise PermissionError()
                    summary=op+' · '+' · '.join(fields)
                    if op=='native_editor' and d.get('ocr') is True:summary+=' · Local OCR of private editor'
                if op=='scratch_edit' and d.get('examples') is not None:
                    from sprint3_examples import examples
                    examples(d['examples'])
                    summary+=' · Frozen numeric examples '+json.dumps(d['examples'])
                if op=='vision_lab':summary=f'Analyze only the locally selected {dim[0]}x{dim[1]} PNG crop (SHA-256 {digest[:12]}). Question: '+d['text']+' No actions or storage.'
                if op=='browser_lab':summary='Disposable Edge fixture ONLY. Type '+d['text']+' then click the fixture submit button. No other tab or external site.'
                if op=='reasoning_lab':summary='In-memory task ONLY; no files or external actions. '+payload
                if op=='resume':
                    job=e.sql('select goal,project from jobs where id=?',d['id'])
                    if not job:raise PermissionError()
                    summary='Resume in a new attempt · '+job[0]['project']+' · '+job[0]['goal']
                    spec=e.sql('select spec from s4_specs where id=?',d['id'])
                    if spec:
                        import workshop
                        summary='Resume · '+workshop.scope(json.loads(spec[0]['spec']))
                pending[k]=(time.monotonic(),summary,copy.deepcopy({a:b for a,b in d.items() if a!='owner'}))
                event('warning',op,'Sensitive action proposed. Awaiting one-time owner approval.')
                return dict(approval=k,description=summary)
        quiet=TOOLS[op]=='read'
        tracked=not quiet and op!='stop'
        if tracked:
            gate()
            if foreground_ops==0:active_since=time.monotonic()
            foreground_ops+=1
            lease.epoch=epoch
    try:
        if tracked:
            gate()
            event('active',op,'Authorized local action started')
        if op=='observe':
            import perception
            result=perception.observe()
        else:result=execute(d)
        if tracked:
            gate()
            if op=='desktop_preview' and any(x['status']!='simulated' for x in result['rows']):
                event('blocked',op,'Luna Hands rejected one or more simulated actions')
            elif op=='reasoning_lab' and result.get('status')!='verified':
                event('warning',op,'Task remained unverified; no output promoted')
            elif op in ('paired_lab','browser_lab') and not (result.get('domVerified') and result.get('visualChanged') and result.get('ocrMatched')):
                event('warning',op,'Browser evidence incomplete; inspect result')
            elif op in ('queue','fieldkit','develop','resume'):event('active',op,'Request accepted. Check job status for outcome.')
            else:event('ok',op,'Completed'+(' - native text readback matched' if op=='native_editor' else ''))
        return result
    except Exception:
        event('error',op,'Action interrupted or failed. Check input, permissions and runtime.')
        raise
    finally:
        if tracked:
            with guard:
                foreground_ops-=1
                if foreground_ops==0:active_since=None
                if hasattr(lease,'epoch'):del lease.epoch
