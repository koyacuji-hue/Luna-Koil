"""Targeted regressions, synthetic profiles and disposable repositories only."""
import sys,os,random,time,tempfile,threading
sys.argv.append('--test')
import engine as e,service as s,mind as m,sprint2_reasoning as r,workshop as w
assert e.TEST and __debug__
def call(op,**d):return s.handle(dict(op=op,**d))
ticket=call('unlock',code=m.CODE)['ticket']
def allow(p):return call('allow',owner=ticket,id=p['approval'])
def approved(op,**d):return allow(call(op,**d))
def refuse(fn):
    try:fn()
    except (ValueError,PermissionError):return
    raise AssertionError('Expected refusal')
def project():
    p=e.Path(tempfile.mkdtemp(prefix='LunaFive-'))
    (p/'AGENTS.md').write_text('Preserve signature')
    (p/'fee.py').write_text('def fee(x):return x+1\n')
    return p
p=project();other=project()
def git(*args):return w.git(p,*args)
git('init','--template=','-b','original')
git('add','--','fee.py');git('commit','-m','original')
(p/'fee.py').write_text('def fee(x):return x+2\n')
git('add','--','fee.py')
(p/'fee.py').write_text('def fee(x):return x+3\n')
def snapshot():return git('rev-parse','HEAD'),git('ls-files','--stage'),git('diff'),git('diff','--cached'),git('status','--porcelain'),(p/'AGENTS.md').read_bytes()
before=snapshot()
def request(path,files=None):
    return call('develop',project=str(path),files=files or ['fee.py'],goal='Change fee to multiply x by five, preserving signature.',checks={'fee.py':[[[2],10],[[7],35]]})
for path in [p,other]:approved('register',project=str(path))
a,b=request(p),request(other)
approved('unregister',project=str(p))
refuse(lambda:allow(a));refuse(lambda:request(p))
assert b['approval'] in m.pending
call('deny',owner=ticket,id=b['approval'])
approved('register',project=str(p))
for files in [['fee.py','FEE.py'],['AUX.py'],['a:b.py'],['../fee.py'],['test/fee.py']]:
    refuse(lambda:request(p,files))
print('PASS scoped revocation and file boundaries',flush=True)
job=allow(request(p))
refuse(lambda:approved('unregister',project=str(p)))
threading.Thread(target=e.work,daemon=True).start()
end=time.monotonic()+250
while time.monotonic()<end:
    state=e.sql('select status from jobs where id=?',job)[0]['status']
    if state not in ('queued','running'):break
    time.sleep(.2)
assert state=='review',state
root=e.HOME/job/'1'
tree=root/'work'
assert (tree/'fee.py').read_bytes()!=(p/'fee.py').read_bytes()
assert (root/'baseline/fee.py').read_bytes()==(p/'fee.py').read_bytes()
assert 'fee.py' in (root/'PROPOSAL.diff').read_text()
refuse(lambda:call('review5',id=job))
pair=call('review5',id=job,owner=ticket)
assert len(pair)==1 and pair[0]['before'].encode()==(p/'fee.py').read_bytes() and pair[0]['after'].encode()==(tree/'fee.py').read_bytes()
print('PASS owner-only comparison',flush=True)
w.git(tree,'switch','--detach','baseline')
assert (tree/'fee.py').read_bytes()==(p/'fee.py').read_bytes() and snapshot()==before
print('PASS dirty Git index, staged, unstaged, untracked, patch review and detached rollback',flush=True)
assert r.canonical(1)!=r.canonical(True) and r.canonical(1)!=r.canonical(1.0)
assert r.apply('divide',[1,4])==.25 and type(r.apply('divide',[-12,3])) is int
print('PASS strict numeric checks',flush=True)
rng=random.SystemRandom()
v=rng.sample(range(2,43),6)
cases=[('Divide the metric by 2 then add 3',2*v[0],v[0]+3),
('Sort by rank ascending then extract id values',[dict(rank=i,id=str(i)) for i in v],list(map(str,sorted(v)))),
('Count unique habitat tags',['fen','ice','fen','ice','sea'],3),
('Sort by Altitude descending then return City',[dict(Altitude=i,City=str(i)) for i in v],list(map(str,sorted(v,reverse=True)))),
('Count distinct sensor codes',v+v,6),
('Flatten then sum', [v[:2],v[2:]],sum(v)),
('Suma todos los valores',v,sum(v)),
('Return the missing zone field',[{'x':2}],'unknown',)]
hits=0
for i,(goal,data,expected) in enumerate(cases):
    res=approved('reasoning_lab',goal=goal,data=data,expected=expected)
    good=res['status']=='verified'
    if good:assert r.canonical(res['output'])==r.canonical(expected)
    ok=good if i<7 else not good and res['output'] is None
    print('PASS' if ok else 'MISS',goal,res['strategy'],res['forecast'],flush=True)
    hits+=ok
print('Reasoning',hits,'/',len(cases))
assert hits==len(cases)

# External verifier, independent of project source. Only a validated arithmetic
# expression can cross from a proposal into this disposable Dart package.
from contained import invoke
import re
lab=e.HOME/'compiler'
lab.mkdir()
caller="""import 'convert.dart';
void main() {
  if(minutes(3)!=180 || minutes(0)!=0 || minutes(11)!=660) {
    throw StateError('Duration mismatch');
  }
  print('durations verified');
}
"""
(lab/'main.dart').write_text(caller)
def launch():
    return invoke([e.DART,'main.dart'],lab,e.check,45)
code,msg=launch()
assert code and 'convert.dart' in msg and 'Error' in msg
print('PASS reproduced real missing Dart dependency',flush=True)
old='int minutes(int hours) => hours + 60;\n'
(lab/'convert.dart').write_text(old)
code,msg=launch()
assert code and 'Duration mismatch' in msg
print('PASS reproduced incorrect runtime behavior',flush=True)
repo=project()
(repo/'main.dart').write_text(caller)
approved('register',project=str(repo))
j=approved('develop',project=str(repo),files=['convert.dart'],
    goal='Dart cannot read convert.dart. Trial implementation int minutes(int hours) => hours + 60; threw Duration mismatch. Supply the missing dependency to convert hours to minutes. Return just a single arrow function preserving the signature, with hours and an integer literal. No imports.')
end=time.monotonic()+250
while time.monotonic()<end:
    state=e.sql('select status from jobs where id=?',j)[0]['status']
    if state not in ('queued','running'):break
    time.sleep(.2)
assert state=='review' and not (repo/'convert.dart').exists()
src=e.read_scoped_bytes(e.HOME,f'{j}/1/work/convert.dart',500).decode()
match=re.fullmatch(r'\s*int\s+minutes\s*\(\s*int\s+hours\s*\)\s*=>\s*hours\s*([+*-])\s*([1-9][0-9]{0,2})\s*;\s*',src,re.ASCII)
assert match,'Outside allowed Dart expression'
(lab/'convert.dart').write_text(f'int minutes(int hours) => hours {match[1]} {match[2]};\n')
rc,out=invoke([e.DART,'analyze','main.dart','convert.dart'],lab,e.check,45)
assert rc==0
code,msg=launch()
assert code==0 and msg.strip()=='durations verified'
print('PASS generated missing Dart module, restricted expression, analysis and runtime oracle',flush=True)

# Additional regression from the observed Sprint 04 run seed 183798823296218.
for value in [6,16,33]:
    result=approved('reasoning_lab',goal='Divide the metric by 2 then add 3',data=value,expected=(value//2+3 if value%2==0 else value/2+3))
    assert result['status']=='verified' and result['output']==value/2+3
    print('PASS ordered quotient',value,result['output'],result['strategy'],flush=True)
