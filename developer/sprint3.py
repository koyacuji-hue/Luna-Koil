"""Bounded strategy reuse. No model-authored tools, policy, tests or reward functions."""
import hashlib,json,time,threading,datetime,re,copy
import sprint2_reasoning as r

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=True).encode()).hexdigest()
def shape(x):
    if isinstance(x,list):return sorted(set(digest(shape(i)) for i in x))
    if isinstance(x,dict):return {k:shape(v) for k,v in x.items()}
    return r.kind(x)
def order(plan):
    """Require a connected dependency DAG; canonical validation owns operation/argument types."""
    pending={s['id']:s for s in plan['steps']}
    if len(pending)!=len(plan['steps']) or len(pending)>r.MAX_STEPS:raise r.PlanError('duplicate node or budget')
    done={'input'}
    steps=[]
    while pending:
        ready=[s for s in pending.values() if all(a.get('ref') in done for a in s['args'] if isinstance(a,dict))]
        if not ready:raise r.PlanError('missing dependency or cycle')
        for s in ready:
            done.add(s['id']);steps.append(pending.pop(s['id']))
    used={a['ref'] for s in steps for a in s['args'] if isinstance(a,dict)}
    if len(done-used)!=1:raise r.PlanError('disconnected output')
    result=dict(plan,steps=steps)
    return r.validate(json.dumps({'alternatives':[result,result]}))[0]
def reusable(plan):
    # Persist operations and small numeric/control arguments only. No arbitrary strings or source rows.
    return all(type(x) in (dict,bool,type(None)) or
               (type(x) in (int,float) and abs(x)<=1000) or x in ('eq','ne','gt','lt','ge','le',',',' ','|','-')
               for s in plan['steps'] for x in s['args'])
def schedule(rows,now,ram,quiet):
    start,end=quiet
    resting=(start<=now.hour<end if start<=end else now.hour>=start or now.hour<end)
    if resting or ram<1.5:return []
    return sorted([row for row in rows if row['status']=='waiting' and row['due']<=now.timestamp()],
                  key=lambda a:(-a['priority'],a['due'],a['id']))

def family(goal,data):
    # Domain words are ignored. Reuse requires a matching operation sequence and input shape.
    try:plan=lexical_plan(goal,data)
    except (KeyError,TypeError,ValueError):return None
    if not plan:return None
    return digest([shape(data),[x['op'] for x in plan['steps']]])

class Coach:
    def __init__(self,sql):
        self.sql=sql
        self.lock=threading.RLock()
        sql("""create table if not exists s3_patterns(id integer primary key,scope text,signature text,plan text,
        wins integer,losses integer,last real,retired integer default 0,unique(scope,signature))""")
        sql("""create table if not exists s3_trials(id integer primary key, at text default current_timestamp,
        scope text, strategy text, prior real, passed integer, duration integer, calls integer, retrieved integer,reason text)""")
        sql("""create table if not exists s3_reminders(id integer primary key,label text,priority integer,due real,status text)""")
        sql("create table if not exists s3_hours(id integer primary key,start integer,end integer)")
        sql("insert or ignore into s3_hours values(1,22,8)")
    def revise(self,ident):
        with self.lock:
            if not self.sql('select id from s3_patterns where id=? and retired=0',ident):raise ValueError()
            self.sql('update s3_patterns set retired=1 where id=?',ident)
    def reminders(self,ram,active,proactive,now=None):
        now=now or datetime.datetime.now()
        row=self.sql('select * from s3_hours')[0]
        items=self.sql("select * from s3_reminders where status='waiting' order by priority desc,due limit 40")
        due=schedule(items,now,ram,(row['start'],row['end'])) if proactive and not active else []
        return dict(items=items,hours=row,suggest=due[:1])
    def dashboard(self,enabled):
        if not enabled:return dict(enabled=False)
        rows=self.sql('select at,strategy,prior,passed,duration,calls,retrieved,reason from s3_trials order by id desc limit 100')
        patterns=self.sql('select id,plan,wins,losses,last,retired from s3_patterns order by (wins+1.0)/(wins+losses+2) desc,id desc limit 40')
        for p in patterns:
            p['ops']=[s['op'] for s in json.loads(p.pop('plan'))['steps']]
            p['expired']=time.time()-p['last']>30*86400
        groups=self.sql('''with history as (
          select id,prior,passed,min(40,row_number() over(partition by scope order by id)-1) as n
          from s3_trials), recent as (select * from history order by id desc limit 100)
          select case when n=0 then 'cold' when n<5 then '1-4' else '5+' end as bucket,
          count(*) as samples,round(avg((prior-passed)*(prior-passed)),4) as score
          from recent group by bucket''')
        return dict(enabled=True,calibration=groups,trials=rows,patterns=patterns,brier=round(sum((t['prior']-t['passed'])**2 for t in rows)/len(rows),4) if rows else None,
                    repeated=self.sql("select reason,count(*) n from s3_trials where passed=0 group by reason having count(*)>1"))
    def run(self,goal,data,expected,infer,*,emit,check,experience=None,criteria=None,failed_experience=None,learning=False):
        check()
        r.canonical(data)
        if not isinstance(goal,str) or not 1<=len(goal.strip())<=500:raise ValueError()
        verifier,verify=r.verifier_contract(expected,criteria,data)
        key=digest([goal.strip(),shape(data),verifier,'s3.1'])
        from time import perf_counter
        category=family(goal,data) if learning and verifier=='typed_exact' else None
        begin=time.monotonic()
        transfer=False
        lookup=0
        misses=0
        rows=self.sql('select passed from s3_trials where scope=? order by id desc limit 40',key) if learning else []
        prior=round((1+sum(x['passed'] for x in rows))/(2+len(rows)),4)
        calls=0
        hit=False
        saved=None
        seen=set()
        def forecast():
            emit(dict(kind='forecast',summary=f'Historical estimate {prior:.2f} from {len(rows)} matched trials using add-one smoothing. Independent check required.'))
        forecast()
        def model(prompt,system):
            nonlocal calls
            calls+=1
            return infer(prompt,system)
        def finish(result):
            check()
            elapsed=int((time.monotonic()-begin)*1000)
            ok=result['status']=='verified'
            result['forecast']=dict(prior=prior,samples=len(rows),verified=ok,modelCalls=calls,reused=hit,transferred=transfer,lookupUs=lookup,rejected=misses,elapsedMs=elapsed)
            if learning:
                with self.lock:
                    check()
                    self.sql('insert into s3_trials(scope,strategy,prior,passed,duration,calls,retrieved,reason) values(?,?,?,?,?,?,?,?)',
                        key,result['strategy'],prior,int(ok),elapsed,calls,int(hit),result.get('failure','matched'))
                    if ok and saved and reusable(saved) and verifier=='typed_exact':
                        self.sql("""insert into s3_patterns(scope,signature,plan,wins,losses,last) values(?,?,?,1,0,?)
                            on conflict(scope,signature) do update set wins=wins+1,last=excluded.last where retired=0""",
                            key,digest(saved),json.dumps(saved),time.time())
                        if category:
                            self.sql('insert or ignore into s4_topics(pattern,family,origin) select id,?,? from s3_patterns where scope=? and signature=? and retired=0',category,'typed_exact',key,digest(saved))
                        emit(dict(kind='lesson',summary='Independent exact check passed. Strategy recorded if eligible and active.'))
            return result
        def capture(plan):
            nonlocal saved
            saved=copy.deepcopy(plan)
        if learning and verifier=='typed_exact':
            tick=perf_counter()
            candidates=self.sql("""select * from s3_patterns where scope=? and retired=0 and last>?
                order by (wins+1.0)/(wins+losses+2) desc,id limit 2""",key,time.time()-30*86400)
            if category and not candidates and not self.sql('select 1 from s3_patterns where scope=?',key):
                candidates=self.sql('''select p.* from s3_patterns p join s4_topics t on p.id=t.pattern
                    where t.family=? and p.scope<>? and p.retired=0 and p.last>?
                    order by (p.wins+1.0)/(p.wins+p.losses+2) desc,p.last desc limit 2''',category,key,time.time()-30*86400)
            lookup=round((perf_counter()-tick)*1e6)
            for row in candidates:
                cross=row['scope']!=key
                check()
                try:
                    plan=order(json.loads(row['plan']))
                    if digest(plan)!=row['signature'] or not reusable(plan):raise ValueError()
                    seen.add(json.dumps(plan,sort_keys=True))
                    emit(dict(kind='retrieval',summary='Rechecking scoped strategy '+str(row['id'])+' on new input'))
                    out=r.evaluate(plan,data,check,emit)
                    if verify(out) and plan['prediction']==r.kind(out) and self.sql('select 1 from s3_patterns where id=? and retired=0',row['id']):
                        transfer=cross
                        if cross:emit(dict(kind='transfer',summary='Verified on a different objective with matching structure.'))
                        hit=True
                        capture(plan)
                        ops=[s['op'] for s in plan['steps']]
                        return finish(dict(status='verified',task_kind='reasoning',strategy='memory',verifier=verifier,
                          summary='Recomputed from current data and independently verified',output=out,
                          confidence='Exact check on this input only',attempts=[dict(status='verified',operations=ops,predicted=plan['prediction'],actual=r.kind(out),expected_match=True,prediction_match=True)],
                          evidence=dict(checker=verifier,expected_match=True,prediction_match=True)))
                except (ValueError,TypeError,KeyError,ArithmeticError,IndexError):pass
                check()
                misses+=1
                if cross:
                    emit(dict(kind='diagnosis',summary='Cross-objective assumption contradicted. Source kept in its original scope.'))
                    continue
                self.sql('update s3_patterns set losses=losses+1,retired=1 where id=?',row['id'])
                emit(dict(kind='diagnosis',summary='Stale or invalid strategy retired. New plan required.'))
        result=r.run(goal,data,expected,model,emit=emit,check=check,experience=experience,criteria=criteria,
                     failed_experience=failed_experience,on_verified=capture,previous=seen)
        if result['status']!='verified' and verifier=='typed_exact':
            check()
            fallback=lexical_plan(goal,data)
            if fallback and json.dumps(fallback,sort_keys=True) not in seen:
                ops=[s['op'] for s in fallback['steps']]
                emit(dict(kind='replan',summary='Typed grammar fallback after model exhaustion',operations=ops))
                try:
                    actual=r.evaluate(fallback,data,check,emit)
                    success=verify(actual) and r.kind(actual)==fallback['prediction']
                    result['attempts'].append(dict(operations=ops,predicted=fallback['prediction'],actual=r.kind(actual),
                       prediction_source='controller grammar',prediction_match=r.kind(actual)==fallback['prediction'],
                       status='verified' if success else 'mismatch',expected_match=success))
                    if success:
                        capture(fallback)
                        result.pop('failure',None)
                        result.update(status='verified',strategy='grammar',summary='Typed grammar verified by exact comparison',
                          output=actual,confidence='Exact check on this input only',evidence=dict(checker=verifier,expected_match=True,prediction_match=True))
                except (ValueError,ArithmeticError,KeyError,TypeError,IndexError):
                    emit(dict(kind='diagnosis',summary='Operation precondition failed. No result promoted.'))
        if result['status']!='verified':
            result['missingKnowledge']='Check input types, required fields and verifier assumptions. No verified plan.'
        return finish(result)

def lexical_plan(goal,data):
    """Last-resort compositional grammar. No expected value, verifier, or raw input values used."""
    from clauses5 import clauses
    try:
        proposed=clauses(goal,r.kind(data))
        if proposed:return order(proposed)
    except ValueError:return None
    rules=[
      (r'strip|trim','strip'),(r'lowercase|lower case|lower','lower'),(r'uppercase|upper case|upper','upper'),
      (r'unique|distinct|deduplicate','unique'),(r'flatten','flatten'),(r'reverse|reversed','reverse'),
      (r'count|size|length|how many','count'),(r'lengths','lengths'),(r'minimum|min|smallest|lowest','min'),
      (r'maximum|max|largest|highest','max'),(r'mean|average','average'),(r'sum|total','sum')]
    text=goal.casefold()
    if re.search(r'\b(not|except|exclude|without|unless|skip|where|greater|less|positive|negative)\b',text):return
    # Field names are case-sensitive. Only plan a projection if every row supplies both keys.
    projection=re.fullmatch(r'sort by (\w+) (ascending|descending) then (?:extract|return|map) (\w+)(?: values)?[.]?',goal.strip(),re.I)
    if projection and isinstance(data,list) and data:
        key,direction,column=projection.groups()
        if not all(isinstance(row,dict) and key in row and column in row for row in data):return
        return order(dict(prediction='array',steps=[
            dict(id='s1',op='sort',args=[{'ref':'input'},key,direction.lower()=='descending']),
            dict(id='s2',op='map',args=[{'ref':'s1'},column])]))
    text=re.sub(r'^(count|how many)\s+(unique|distinct)\b',r'\2 count',text)
    terms=sorted((match.start(),op) for pattern,op in rules for match in re.finditer(r'\b(?:'+pattern+r')\b',text))
    if not 1<=len(terms)<=r.MAX_STEPS:return
    typ=r.kind(data)
    steps=[]
    for i,(_,op) in enumerate(terms,1):
        if op in ('upper','lower','strip') and typ!='string':return
        if op=='reverse' and typ not in ('array','string'):return
        if op in ('max','min','sum','average','lengths','flatten','unique') and typ!='array':return
        if op=='count' and typ not in ('array','string','object'):return
        if op in ('max','min','sum','average','count'):typ='number'
        steps.append(dict(id='s'+str(i),op=op,args=[dict(ref='input' if i==1 else 's'+str(i-1))]))
    return order(dict(prediction=typ,steps=steps))
