import json, threading, urllib.request, urllib.error, subprocess, os, pathlib, hashlib, sys, re
import engine as e
import service
def verify(j,wait):
    root=e.HOME/j/'1'
    assert (root/'lib/score.dart').read_text().strip()=='int score(int a, int b) => a + b;'
    assert (root/'test/score_test.dart').read_text()==e.fixture['test/score_test.dart']
    assert 'Result: verified' in (root/'MASTER_CHECKPOINT.md').read_text()
    print('Verified corrected source, unchanged test, persistent handoff',flush=True)
    server=service.server()
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=service.origin
    def call(op,bad=False,**data):
        req=urllib.request.Request(base+'/api',data=json.dumps(dict(op=op,**data)).encode(),
            headers={'Origin':base,'Authorization':'bad' if bad else service.token,'Content-Type':'application/json'})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=120) as r:return r.status,json.loads(r.read())
        except urllib.error.HTTPError as ex:return ex.code,None
    try:
        owner=call('unlock',code=service.mind.CODE)[1]['ticket']
        def approved(op,**data):
            status,r=call(op,**data)
            assert status==200 and 'approval' in r
            return call('allow',id=r['approval'],owner=owner)
        assert call('state',bad=True)[0]==403
        assert call('health')[1]['local']!='offline'
        assert call('queue',project=str(root),goal='Review',readOnlyConfirmed=False)[0]==400
        status,p=call('desktop_preview',commands='click 100 150\ntype "Luna sandbox"\ndone "ready"')
        assert status==200 and p['draft']=='Luna sandbox' and not p['injected'] and p['events']>0
        p=call('desktop_preview',commands='press ctrl+enter\ntype "no focus"')[1]
        assert all(x['status']=='blocked' for x in p['rows']) and p['events']==0
        print('Luna Hands actual parser, safety gate, dry-run event mapping and deny controls OK',flush=True)
        assert call('native_editor',text='Luna private editor proof',confirmed=False)[0]==400
        status,native=approved('native_editor',text='Luna private editor proof',confirmed=True)
        print('Visual delta',native.get('visualChange') if native else None,flush=True)
        assert status==200 and native['text']=='Luna private editor proof' and not native['globalInput']
        print('Luna Hands native private Windows EDIT replay verified (no global input)',flush=True)
        status,voice=call('voice',text='Luna local voice test.')
        assert status==200 and voice['bytes']>44 and voice['provider']=='Windows local SAPI'
        print('Offline Windows voice synthesized a valid WAV; not played during test',flush=True)
        (root/'sample.py').write_text('def score(a,b):\n    return a-b\n',encoding='utf8')
        original=(root/'sample.py').read_bytes()
        assert call('scratch_edit',project=str(root),file='../sample.py',goal='Add',readOnlyConfirmed=True)[0]==400
        status,edit=approved('scratch_edit',project=str(root),file='sample.py',goal='Add a and b instead of subtracting. Make no other change.',readOnlyConfirmed=True)
        assert status==200 and edit['originalUnchanged'] and (root/'sample.py').read_bytes()==original
        assert 'return a+b' in edit['diff'].replace(' ','') or 'returna+b' in edit['diff'].replace(' ','')
        print('Local-model generic scratch edit validated; original unchanged',flush=True)
        status,chat=call('chat',thread=e.uid(),text='Reply with a short greeting and the exact marker LUNA42.')
        assert status==200 and 'LUNA42' in chat['answer'] and chat['model']=='Local Qwen'
        print('Authenticated browser API local model chat OK',flush=True)
        status,plan=call('desktop_plan',goal='Type exactly HELLO42 in the synthetic editor.')
        assert status==200 and 'HELLO42' in plan['preview']['draft'] and not plan['preview']['injected']
        print('Local model -> Luna Hands plan -> verified simulated draft',flush=True)
        # No original edits: review the disposable lab as a read-only project.
        def digest():
            return {n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in e.fixture if (root/n).is_file()}
        before=digest()
        status,review=approved('queue',project=str(root),goal='Review the score function and propose a small documentation improvement.',readOnlyConfirmed=True)
        assert status==200
        assert wait(review)=='review'
        assert digest()==before
        assert (e.HOME/review/'1'/'PROPOSAL.diff').is_file()
        print('Read-only project proposal saved separately; source unchanged',flush=True)
        if '--browser' in sys.argv:
            edge=pathlib.Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
            profile=e.HOME/'edge-test'
            b=subprocess.run([str(edge),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+str(profile),'--virtual-time-budget=5000','--dump-dom',base+'/#'+service.token],capture_output=True,encoding='utf-8',errors='replace',timeout=45)
            assert b.returncode==0 and 'Luna Koil | Local AI Studio' in b.stdout and 'LOCAL · READY' in b.stdout
            assert 'Luna Hands desktop lab' in b.stdout and 'Automation queue' in b.stdout
            assert "Luna's Mind" in b.stdout and 'Emergency Stop' in b.stdout
            print('Headless Edge rendered unified UI and authenticated health state',flush=True)
        metrics=e.sql("select summary from audit where tool='inference'")
        assert metrics and all('tok/s' in x['summary'] for x in metrics)
        print('Inference measurements',metrics,flush=True)
    finally:
        server.shutdown();server.server_close()
