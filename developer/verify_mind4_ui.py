"""Supplementary smoke checks of live unified DOM with isolated owner credentials."""
import sys,os,json,threading,subprocess
sys.argv.append('--test')
os.environ['LUNA_SESSION']='synthetic'
import engine as e,service as s,mind as m
class Fixture(s.Handler):
    def do_GET(self):
        if self.path!='/':return self.send(404)
        source=(e.HERE/'index.html').read_text('utf8')
        script="""<script>
        (async()=>{
        window.prompt=()=>CODE;window.confirm=()=>true;
        document.querySelector('[data-tab=mind]').click();await authenticate();await monitor()
        if($('pulseGrid').children.length!==6||$('private').hidden)throw Error('metrics')
        $('topic4').value='Lunar phase';$('body4').value='Discuss the new moon';
        await $('note4').onclick();await monitor()
        if(!$('notes4').textContent.includes('new moon'))throw Error('note')
        await $('schedule4').onclick();await monitor()
        if(!$('due4').textContent.includes('4 left'))throw Error('recurrence')
        await $('cancel4').onclick();await monitor()
        if(!$('due4').textContent.includes('Inactive'))throw Error('cancel')
        $('filter4').value='Planning';await monitor()
        if($('timeline').children.length)throw Error('filter')
        if(!report4.counts||!$('develop4')||!$('pair4')||!$('lab4'))throw Error('controls')
        await $('lockMind').onclick()
        if(!$('private').hidden||$('notes4').textContent)throw Error('lock')
        document.body.dataset.qa='pass'
        })().catch(e=>document.body.dataset.qa=e.message)
        </script>""".replace('()=>CODE','()=>'+json.dumps(m.CODE))
        self.send(200,source.replace('</body>',script+'</body>').encode(),'text/html; charset=utf-8')
server=s.ThreadingHTTPServer(('127.0.0.1',18182),Fixture)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    for width in (390,1366):
        edge=e.Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
        p=subprocess.run([str(edge),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--user-data-dir='+str(e.HOME/('edge-'+str(width))),'--window-size='+str(width)+',950','--virtual-time-budget=15000','--dump-dom',s.origin+'/#'+s.token],capture_output=True,timeout=60)
        if b'data-qa="pass"' not in p.stdout:
            import re
            print(re.search(b'<body[^>]+>',p.stdout).group(0) if b'<body' in p.stdout else 'no DOM')
            raise AssertionError('Mind flow')
        print('PASS',width,'live DOM, metrics, notes, schedule, cancel, filter, lock')
finally:server.shutdown();server.server_close()
