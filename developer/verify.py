import sys
sys.argv.append('--test')
import engine as e
import time,threading
print('TEST',e.HOME,flush=True)
assert e.api(18181,'models',e.LOCAL)['data']
print('models OK',flush=True)
goal='Repair the score function so it combines both players scores. Keep the API and test unchanged.'
j=e.enqueue(goal,'flutter-lab')
e.control(j,'stop')
assert e.snapshot()['jobs'][0]['status']=='paused'
e.control(j,'resume')
threading.Thread(target=e.work,daemon=True).start()
def wait(j):
    last=0
    for _ in range(280):
        events=e.sql('select summary as detail from audit where job=?',j[:10])
        for ev in events[last:]:print(ev['detail'][-320:],flush=True)
        last=len(events)
        status=e.sql('select status from jobs where id=?',j)[0]['status']
        if status not in ['queued','running']:return status
        time.sleep(1)
    raise TimeoutError()
assert wait(j)=='verified'
print('FLUTTER PASS',flush=True)
if (e.HERE/'checks.py').exists():
    from checks import verify
    verify(j,wait)

