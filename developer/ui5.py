"""UI wiring test only, using synthetic before/after data without inference."""
import os,sys,json,threading,subprocess
sys.argv.append('--test')
os.environ['LUNA_SESSION']='synthetic'
import engine as e,service as s,mind as m
assert e.TEST
job=e.uid()
folder=e.HOME/job/'1'
for name,data in [('baseline','return 77'),('work','return 33')]:
    (folder/name).mkdir(parents=True)
    (folder/name/'invoice.py').write_text(data)
e.sql('insert into jobs values(?,?,?,?,?,?)',job,'Review synthetic invoice','example','review',1,'review')
e.sql('insert into s4_specs(id,spec) values(?,?)',job,json.dumps(dict(op='develop',files=['invoice.py'])))
class Fixture(s.Handler):
    def do_GET(self):
        if self.path!='/':return self.send(404)
        source=(e.HERE/'index.html').read_text('utf8')
        script="""<script>
        (async()=>{
        window.prompt=()=>CODE;window.confirm=()=>true;
        await authenticate()
        document.querySelector('[data-tab=tasks]').click()
        await loadState()
        const b=[...$('jobs').querySelectorAll('button')].find(x=>x.textContent==='Compare scratch files')
        await b.onclick()
        const v=$('compare5').textContent
        if(!v.includes('invoice.py')||!v.includes('return 77')||!v.includes('return 33'))throw Error('content')
        await $('lockMind').onclick()
        if($('compare5').textContent)throw Error('lock')
        document.body.dataset.qa='pass'
        })().catch(e=>document.body.dataset.qa=e.message)
        </script>""".replace('()=>CODE','()=>'+json.dumps(m.CODE))
        self.send(200,source.replace('</body>',script+'</body>').encode(),'text/html; charset=utf-8')
server=s.ThreadingHTTPServer(('127.0.0.1',18182),Fixture)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    edge=e.Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
    p=subprocess.run([str(edge),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+str(e.HOME/'edge5'),'--virtual-time-budget=11000','--dump-dom',s.origin+'/#'+s.token],capture_output=True,timeout=45)
    assert b'data-qa="pass"' in p.stdout
    print('PASS Edge comparison, both source columns, lock clears view')
finally:server.shutdown();server.server_close()
