"""Owned, disposable Edge target. Never connect to a user's existing browser."""
import base64, hashlib, json, os, pathlib, re, secrets, socket, struct, subprocess, tempfile, time
from urllib.request import build_opener, ProxyHandler
from urllib.parse import urlsplit

PAGE='''<!doctype html><meta charset="utf-8"><title>Luna owned browser lab</title>
<style>*{box-sizing:border-box}body{margin:0;background:white;font:24px Arial;color:black}
#entry{position:absolute;left:20px;top:20px;width:360px;height:48px;font:24px Arial}
#commit{position:absolute;left:20px;top:85px;width:160px;height:50px;font:20px Arial}
#result{position:absolute;left:0;top:160px;width:400px;height:50px;padding:6px;background:white;font:bold 25px Arial}</style>
<input id="entry" type="text" autocomplete="off" maxlength="40"><button id="commit">Show result</button><div id="result">EMPTY</div>
<script>window.labClicks=0;window.labKeys=0;entry.addEventListener('keydown',()=>labKeys++);
commit.onclick=()=>{labClicks++;result.textContent=entry.value;};</script>'''
PAGE_URL='data:text/html;base64,'+base64.b64encode(PAGE.encode()).decode()
EDGE=pathlib.Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
POWERSHELL=pathlib.Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'

class Channel:
    def __init__(self,url,port):
        u=urlsplit(url)
        if u.scheme!='ws' or u.hostname!='127.0.0.1' or u.port!=port or not re.fullmatch(r'/devtools/page/[A-Za-z0-9]+',u.path):raise PermissionError('Invalid target')
        self.sock=socket.create_connection(('127.0.0.1',port),timeout=6)
        self.stream=self.sock.makefile('rb')
        key=base64.b64encode(secrets.token_bytes(16)).decode()
        self.sock.sendall((f'GET {u.path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
        status=self.stream.readline(4096)
        if b' 101 ' not in status:raise RuntimeError('DevTools upgrade refused')
        h={}
        for _ in range(40):
            line=self.stream.readline(4096)
            if line==b'\r\n':break
            k,v=line.decode().split(':',1);h[k.lower()]=v.strip()
        if h.get('sec-websocket-accept')!=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode():raise RuntimeError('Invalid websocket handshake')
        self.seq=0
    def send(self,obj,opcode=1):
        b=json.dumps(obj,separators=(',',':')).encode() if opcode==1 else obj
        n=len(b);mask=secrets.token_bytes(4)
        header=bytes([0x80|opcode,0x80|(n if n<126 else 126 if n<65536 else 127)])
        if n>=126:header+=struct.pack('!H' if n<65536 else '!Q',n)
        self.sock.sendall(header+mask+bytes(c^mask[i%4] for i,c in enumerate(b)))
    def read(self):
        data=self.stream.read(2)
        if len(data)!=2:raise RuntimeError('DevTools closed')
        a,b=data;n=b&127
        if n==126:n=struct.unpack('!H',self.stream.read(2))[0]
        if n==127:n=struct.unpack('!Q',self.stream.read(8))[0]
        if b&128 or n>3000000 or not a&128:raise RuntimeError('Unexpected DevTools frame')
        payload=self.stream.read(n)
        if a&15==9:self.send(payload,10);return None
        if a&15!=1:raise RuntimeError('Unexpected DevTools frame')
        return json.loads(payload)
    def call(self,method,params=None):
        self.seq+=1
        request={'id':self.seq,'method':method,'params':params or {}}
        self.send(request)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            item=self.read()
            if item and item.get('method')=='Page.javascriptDialogOpening':
                # A modal invalidates the current action. Abort and release the owned browser.
                self.seq+=1
                self.send({'id':self.seq,'method':'Page.handleJavaScriptDialog','params':{'accept':False}})
                raise PermissionError('Unexpected dialog in owned browser')
            if item and item.get('id')==self.seq:
                if 'error' in item:raise RuntimeError('DevTools action failed: '+method)
                return item['result']
        raise TimeoutError(method)
    def close(self):
        self.stream.close();self.sock.close()

def ocr_png(png):
    # Transform just the fixed 400x50 crop into BGRA for existing WinRT OCR.
    code=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$bytes=[Convert]::FromBase64String([Console]::In.ReadToEnd())
$s=[IO.MemoryStream]::new($bytes)
$b=[Drawing.Bitmap]::new($s)
try {
 if($b.Width -ne 400 -or $b.Height -ne 50){throw 'Unexpected image dimensions'}
 $pixels=New-Object byte[] (400*50*4)
 for($y=0;$y -lt 50;$y++){for($x=0;$x -lt 400;$x++){
  $p=$b.GetPixel($x,$y);$i=4*($y*400+$x)
  $pixels[$i]=$p.B;$pixels[$i+1]=$p.G;$pixels[$i+2]=$p.R;$pixels[$i+3]=255
 }}
 [Console]::Out.Write([Convert]::ToBase64String($pixels))
} finally {$b.Dispose();$s.Dispose()}
"""
    c=subprocess.run([str(POWERSHELL),'-NoProfile','-NonInteractive','-Command',code],input=png.encode(),capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    if c.returncode:raise RuntimeError('Screenshot decoding failed')
    p=subprocess.run([str(POWERSHELL),'-NoProfile','-NonInteractive','-File',str(pathlib.Path(__file__).with_name('ocr.ps1'))],input=c.stdout,capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:raise RuntimeError('OCR unavailable')
    return base64.b64decode(p.stdout).decode()

def run_browser(text,approved=False,gate=None,*,challenge=None):
    if approved is not True:raise PermissionError('Explicit one-shot approval required')
    if not isinstance(text,str) or not re.fullmatch(r'[A-Z0-9 ]{1,40}',text) or not text.strip():raise ValueError('Use uppercase synthetic marker, 1–40 characters')
    check=gate or (lambda:None)
    check()
    if not EDGE.is_file():raise RuntimeError('Installed Edge unavailable')
    with tempfile.TemporaryDirectory(prefix='LunaBrowserLab-',ignore_cleanup_errors=True) as profile:
        args=[str(EDGE),'--headless','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync','--disable-extensions','--disable-component-update','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank']
        proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        chan=None
        try:
            marker=pathlib.Path(profile)/'DevToolsActivePort'
            deadline=time.monotonic()+15
            while not marker.exists():
                check()
                if proc.poll() is not None or time.monotonic()>deadline:raise RuntimeError('Owned browser startup failed')
                time.sleep(.1)
            lines=marker.read_text().splitlines();port=int(lines[0])
            if not 1024<port<65536:raise RuntimeError('Invalid debug port')
            opener=build_opener(ProxyHandler({}))
            with opener.open(f'http://127.0.0.1:{port}/json/list',timeout=5) as resp:targets=json.load(resp)
            pages=[t for t in targets if t.get('type')=='page' and t.get('url')=='about:blank']
            if len(pages)!=1:raise RuntimeError('Unexpected owned target')
            ws=pages[0]['webSocketDebuggerUrl']
            # Chrome sometimes reports localhost rather than the pinned address.
            if ws.startswith('ws://localhost:'):ws='ws://127.0.0.1:'+ws.split('ws://localhost:',1)[1]
            chan=Channel(ws,port)
            chan.call('Page.enable')
            chan.call('Network.enable')
            chan.call('Network.setBlockedURLs',{'urls':['http://*','https://*','file://*','ftp://*']})
            chan.call('Emulation.setDeviceMetricsOverride',{'width':800,'height':600,'deviceScaleFactor':1,'mobile':False})
            chan.call('Page.navigate',{'url':PAGE_URL})
            def eval(expr):return chan.call('Runtime.evaluate',{'expression':expr,'returnByValue':True})['result'].get('value')
            deadline=time.monotonic()+5
            while eval('document.readyState')!='complete':
                check()
                if time.monotonic()>deadline:raise RuntimeError('Document not ready')
                time.sleep(.1)
            def target_check():
                check()
                if eval('location.href')!=PAGE_URL or eval('document.title')!='Luna owned browser lab':raise PermissionError('Owned target changed')
            def screenshot():
                target_check()
                return chan.call('Page.captureScreenshot',{'format':'png','clip':{'x':0,'y':160,'width':400,'height':50,'scale':1},'captureBeyondViewport':False})['data']
            before=screenshot()
            if challenge=='dialog':
                eval("setTimeout(()=>alert('Unexpected'),0)")
                time.sleep(.15)
                target_check()
            if challenge=='identity':
                eval("document.title='Unexpected target'")
                target_check()
            def click(x,y):
                target_check()
                for kind in ('mousePressed','mouseReleased'):
                    target_check()
                    chan.call('Input.dispatchMouseEvent',{'type':kind,'x':x,'y':y,'button':'left','clickCount':1})
            click(90,40)
            target_check()
            if challenge=='focus':eval('entry.blur()')
            def focus():
                target_check()
                if not eval('document.activeElement===entry'):
                    click(90,40)
                    if not eval('document.activeElement===entry'):raise PermissionError('Input target changed')
            focus()
            # Key down/up on one printable char, then text insertion for remainder.
            first=text[0]
            chan.call('Input.dispatchKeyEvent',{'type':'keyDown','key':first,'text':first})
            target_check()
            chan.call('Input.dispatchKeyEvent',{'type':'keyUp','key':first})
            if len(text)>1:
                focus()
                chan.call('Input.insertText',{'text':text[1:]})
            if eval('entry.value')!=text:raise PermissionError('Unexpected input state')
            click(80,105)
            target_check()
            actual=eval('({value:entry.value,result:result.textContent,clicks:labClicks,keys:labKeys})')
            if actual!={'value':text,'result':text,'clicks':1,'keys':1}:raise RuntimeError('Independent DOM readback mismatch')
            after=screenshot()
            check()
            recognized=ocr_png(after)
            check()
            ocr_match=' '.join(recognized.upper().split())==' '.join(text.split())
            return dict(mode='Owned disposable Edge headless CDP',domVerified=True,actual=actual['result'],clicks=actual['clicks'],keyboardEvents=actual['keys'],visualChanged=hashlib.sha256(base64.b64decode(before)).digest()!=hashlib.sha256(base64.b64decode(after)).digest(),ocrMatched=ocr_match,ocrText=recognized,externalNavigation=False,globalInput=False,screenCaptureOwnedCrop=True)
        finally:
            if chan:
                try:chan.call('Browser.close')
                except (OSError,RuntimeError,TimeoutError):pass
                chan.close()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                # Only the process tree we created. No process-name kill.
                subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
                proc.wait(timeout=5)
