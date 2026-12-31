"""Opt-in, single observation. Only aggregate evidence leaves this module."""
import ctypes as c
from ctypes import wintypes as w
import uuid
u=c.WinDLL('user32')
g=c.WinDLL('gdi32')
P=c.c_void_p
def bind(lib,name,restype,*types):
    f=getattr(lib,name)
    f.argtypes=types
    f.restype=restype
    return f
foreground=bind(u,'GetForegroundWindow',P)
getdc=bind(u,'GetDC',P,P)
release=bind(u,'ReleaseDC',c.c_int,P,P)
pixel=bind(g,'GetPixel',w.DWORD,P,c.c_int,c.c_int)
def window_counts():
    # Never read titles, edit text, or pixels from additional windows.
    pids=[]
    proc=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    visible=bind(u,'IsWindowVisible',w.BOOL,w.HWND)
    pid_of=bind(u,'GetWindowThreadProcessId',w.DWORD,P,P)
    @proc
    def visit(window,arg):
        if visible(window):
            pid=w.DWORD()
            if pid_of(window,c.byref(pid)):pids.append(pid.value)
        return True
    if not bind(u,'EnumWindows',w.BOOL,proc,w.LPARAM)(visit,0):raise RuntimeError()
    return dict(visibleWindows=len(pids),distinctProcesses=len(set(pids)))
def observe():
    hwnd=foreground()
    if not hwnd:raise RuntimeError('No interactive session')
    cls=c.create_unicode_buffer(128)
    if not bind(u,'GetClassNameW',c.c_int,P,w.LPWSTR,c.c_int)(hwnd,cls,128):raise RuntimeError()
    pid=w.DWORD()
    bind(u,'GetWindowThreadProcessId',w.DWORD,P,P)(hwnd,c.byref(pid))
    obj=P()
    iid=c.create_string_buffer(uuid.UUID('618736e0-3c3d-11cf-810c-00aa00389b71').bytes_le)
    c.windll.ole32.CoInitialize(None)
    try:
        status=bind(c.windll.oleacc,'AccessibleObjectFromWindow',c.c_long,P,w.DWORD,P,P)(hwnd,0xfffffffc,iid,c.byref(obj))
        if obj.value:
            table=c.cast(obj,c.POINTER(c.POINTER(P))).contents
            c.WINFUNCTYPE(w.ULONG,P)(table[2])(obj)
    finally:c.windll.ole32.CoUninitialize()
    dc=getdc(None)
    if not dc:raise RuntimeError()
    try:
        x,y=u.GetSystemMetrics(0),u.GetSystemMetrics(1)
        colors={pixel(dc,x*i//10,y*k//10) for i in range(1,10) for k in range(1,10)}-{0xffffffff}
        if not colors:raise RuntimeError()
        return dict(windows=window_counts(),windowClass=cls.value,pid=pid.value,accessible=status==0,display=[x,y],sampleColors=len(colors))
    finally:release(None,dc)

def rendering(hwnd,ocr=False):
    # Render only a private EDIT control to an in-memory bitmap.
    dc=getdc(None)
    mem=bind(g,'CreateCompatibleDC',P,P)(dc)
    bmp=bind(g,'CreateCompatibleBitmap',P,P,c.c_int,c.c_int)(dc,400,50)
    select=bind(g,'SelectObject',P,P,P)
    old=select(mem,bmp)
    try:
        bind(g,'PatBlt',c.c_int,P,c.c_int,c.c_int,c.c_int,c.c_int,w.DWORD)(mem,0,0,400,50,0x00ff0062)
        bind(u,'SendMessageW',c.c_ssize_t,P,w.UINT,P,P)(hwnd,0x0318,mem,4)
        if ocr:
            import struct,subprocess,base64,os
            from pathlib import Path
            select(mem,old)
            info=c.create_string_buffer(struct.pack('<IiiHHIIiiII',40,400,-50,1,32,0,80000,0,0,0,0))
            data=c.create_string_buffer(80000)
            if bind(g,'GetDIBits',c.c_int,P,P,w.UINT,w.UINT,P,P,w.UINT)(mem,bmp,0,50,data,info,0)!=50:raise RuntimeError('Bitmap unavailable')
            cmd=[os.path.join(os.environ['SystemRoot'],'System32','WindowsPowerShell','v1.0','powershell.exe'),'-NoProfile','-NonInteractive','-File',str(Path(__file__).with_name('ocr.ps1'))]
            p=subprocess.run(cmd,input=base64.b64encode(data.raw),capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
            if p.returncode:raise RuntimeError('OCR unavailable')
            return base64.b64decode(p.stdout).decode()
        return sum(pixel(mem,x,y)!=0xffffff for x in range(200) for y in range(26))
    finally:
        select(mem,old)
        bind(g,'DeleteObject',c.c_int,P)(bmp)
        bind(g,'DeleteDC',c.c_int,P)(mem)
        release(None,dc)
