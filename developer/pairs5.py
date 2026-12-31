"""Two launcher sessions of 15 synthetic pairs per family. Alternate order, no oracle in prompt."""
import sys,random,json,time
sys.argv.append('--test')
import engine as e, service as s,mind as m,sprint2_reasoning as r
assert e.TEST and __debug__
seed=random.SystemRandom().getrandbits(48)
print('SEED',seed,flush=True)
rng=random.Random(seed)
def infer(p,system):return e.infer(p,system,response_format={'type':'json_object','schema':r.PLAN_SCHEMA})
for name,goal,fn in [('sum','Sum the entire list',sum),('maximum','Return the maximum number',max)]:
    for i in range(15):
        data=rng.sample(range(-200,500),rng.randrange(4,12))
        row={'family':name,'i':i,'data':data}
        for on in ([False,True] if i%2==0 else [True,False]):
            t=time.perf_counter()
            try:
                out=s.coach.run(goal,data,fn(data),infer,emit=lambda _:None,check=m.gate,learning=on)
                ok=out['status']=='verified'
                assert not ok or r.canonical(out['output'])==r.canonical(fn(data))
                obs=dict(out['forecast'],first=ok and len(out['attempts'])==1)
            except AssertionError:raise
            except Exception as ex:obs=dict(verified=False,error=type(ex).__name__)
            row['on' if on else 'off']=dict(obs,wall=round(1000*(time.perf_counter()-t)))
        print('PAIR',json.dumps(row),flush=True)
print('Brier',s.coach.dashboard(True)['calibration'],flush=True)
