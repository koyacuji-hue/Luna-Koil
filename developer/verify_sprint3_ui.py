"""Synthetic unified UI integration, no model server or owner data."""
import sys,os,json,threading,subprocess
sys.argv.append('--test')
os.environ['LUNA_SESSION']='synthetic'
import engine as e,service as s,mind as m
def fake(prompt,system,**kwargs):
    return json.dumps({'alternatives':[{'prediction':'number','steps':[['sum']]},{'prediction':'number','steps':[['reverse'],['sum']]}]})
e.infer=fake
class Fixture(s.Handler):
    def do_GET(self):
        if self.path!='/':return self.send(404)
        source=(e.HERE/'index.html').read_text('utf8')
        script="""<script>
        (async()=>{
         window.prompt=()=>CODE;window.confirm=()=>true;
         document.querySelector('[data-tab=mind]').click();await authenticate();await monitor();
         $('learnOpt').checked=true;$('emotionOpt').checked=true;await raw('experience_config',{learning:true,emotion:true});
         document.querySelector('[data-tab=reasoning]').click();
         $('reasonGoal').value='Sum numbers';$('reasonData').value='[1,2,3]';$('reasonExpected').value='6';$('verifyKind').value='exact';
         await $('runReasoning').onclick();
         if(!$('reasonStatus').textContent.includes('VERIFIED')||!$('reasonOutput').textContent.includes('"output": 6'))throw Error('reasoning');
         document.querySelector('[data-tab=desktop]').click();
         if($('desktop').hidden||!$('runBrowser')||!$('visionFile'))throw Error('desktop');
         document.querySelector('[data-tab=mind]').click();await refreshExperience();await monitor();
         if(!$('strategyStats').textContent.includes('100% pass')||!$('personaSignal').textContent.includes('Simulated'))throw Error('experience');
         if(!$('summary3').textContent.includes('1 trials')||!$('patterns3').textContent.includes('sum'))throw Error('evidence')
         $('label3').value='Reminder check';$('minutes3').value=0
         await $('add3').onclick()
         if(!$('goals3').textContent.includes('Reminder check'))throw Error('reminder')
         await $('patterns3').querySelector('button').onclick()
         if(!$('patterns3').textContent.includes('Inactive'))throw Error('correction')
         await $('goals3').querySelector('button').onclick()
         if($('goals3').textContent.includes('Reminder check'))throw Error('done')
         document.body.setAttribute('data-result','s2-pass')
        })().catch(e=>{document.body.setAttribute('data-result','s2-error');document.body.setAttribute('data-error',e.message)})
        </script>""".replace('()=>CODE','()=>'+json.dumps(m.CODE))
        self.send(200,source.replace('</body>',script+'</body>').encode(),'text/html; charset=utf-8')
server=s.ThreadingHTTPServer(('127.0.0.1',18182),Fixture)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    edge=e.Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
    p=subprocess.run([str(edge),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+str(e.HOME/'edge-sprint2'),'--virtual-time-budget=11000','--dump-dom',s.origin+'/#'+s.token],capture_output=True,timeout=60)
    if b'data-result="s2-pass"' not in p.stdout:
        import re
        print(re.search(b'<body[^>]+>',p.stdout).group(0) if b'<body' in p.stdout else 'no DOM')
        raise AssertionError('UI integration failed')
    print('PASS Sprint 03 evidence, retirement, reminder and Edge unified Reasoning, decision output, experience, Mind controls, desktop/vision tab visibility')
finally:server.shutdown();server.server_close()
