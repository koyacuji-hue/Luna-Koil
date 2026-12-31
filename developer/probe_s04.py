"""Development smoke test. Never use the scored fixtures here."""
import sys,time,threading,json
sys.argv.append('--test')
import engine as e,service as s,mind
assert e.TEST
print(e.HOME,flush=True)
ticket=s.handle(dict(op='unlock',code=mind.CODE))['ticket']
def approve(op,**params):
    x=s.handle(dict(op=op,**params))
    return s.handle(dict(op='allow',owner=ticket,id=x['approval']))
def wait(j):
    for _ in range(540):
        x=e.sql('select * from jobs where id=?',j)[0]
        if x['status'] not in ('queued','running'):break
        time.sleep(.5)
    print(x,getattr(e,'last_inference',None),flush=True)
    for r in e.sql('select tool,summary from audit where job=?',j[:10]):print(r,flush=True)
    return x['status']
threading.Thread(target=e.work,daemon=True).start()
a=wait(approve('fieldkit',label='Supplies',rate=3))
p=e.HOME.parent/('Workshop-'+e.uid()[:10])
p.mkdir()
for n,v in {'AGENTS.md':'Keep signatures','cost.py':'def cost(q, price):\n    return q + price\n','balance.py':'def balance(total, paid):\n    return total + paid\n'}.items():(p/n).write_text(v)
print(approve('register',project=str(p)),flush=True)
b=wait(approve('develop',project=str(p),goal='Multiply quantity by price in cost and subtract paid from total in balance.',files=['cost.py','balance.py'],checks={'cost.py':[[[3,5],15],[[2,8],16]],'balance.py':[[[8,3],5],[[7,7],0]]}))
assert a=='verified' and b=='review'
