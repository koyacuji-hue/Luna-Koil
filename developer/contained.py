"""Start trusted recipes through a waiting relay. Parent owns the sole job handle."""
import ctypes as c
import json, os, sys, subprocess, time, tempfile
from ctypes import wintypes as w

if __name__ == '__main__':
    # Never accept work until the parent has placed this process in the job.
    command = json.loads(sys.stdin.buffer.readline(16384))
    sys.exit(subprocess.call(command, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW))

class Basic(c.Structure):
    _fields_ = [('processTime',c.c_int64),('jobTime',c.c_int64),('flags',w.DWORD),
                ('min',c.c_size_t),('max',c.c_size_t),('count',w.DWORD),
                ('affinity',c.c_size_t),('priority',w.DWORD),('sched',w.DWORD)]

class Limits(c.Structure):
    _fields_ = [('basic',Basic),('io',c.c_uint64*6),('process',c.c_size_t),
                ('memory',c.c_size_t),('peakProcess',c.c_size_t),('peakJob',c.c_size_t)]

def invoke(argv, cwd, check, timeout=100, memory_mb=2600, stdin=None):
    if stdin is not None:
        raise PermissionError()
    k=c.WinDLL('kernel32',use_last_error=True)
    k.CreateJobObjectW.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.CloseHandle.argtypes=[w.HANDLE]
    env={a:v for a,v in os.environ.items() if a.upper() in {
        'SYSTEMROOT','USERPROFILE','LOCALAPPDATA','APPDATA','TEMP','TMP','COMSPEC',
        'PROGRAMDATA','PROGRAMFILES','PROGRAMFILES(X86)','PATHEXT','WINDIR'}}
    env.update(PATH=r'C:\Windows\System32;C:\Windows;C:\Program Files\Git\cmd;C:\src\flutter\bin;C:\Windows\System32\WindowsPowerShell\v1.0',
        CI='true',FLUTTER_SUPPRESS_ANALYTICS='true',DART_SUPPRESS_ANALYTICS='true',
        GIT_CONFIG_GLOBAL='NUL',GIT_CONFIG_NOSYSTEM='1',GIT_AUTHOR_NAME='Luna',
        GIT_AUTHOR_EMAIL='local@localhost',GIT_COMMITTER_NAME='Luna',GIT_COMMITTER_EMAIL='local@localhost',
        GIT_TERMINAL_PROMPT='0')
    check()
    with tempfile.TemporaryFile() as log:
        job=k.CreateJobObjectW(None,None)
        if not job:raise c.WinError(c.get_last_error())
        p=None
        try:
            limits=Limits()
            limits.basic.flags=0x2000|0x200|8
            limits.basic.count=40
            limits.memory=memory_mb*1024**2
            if not k.SetInformationJobObject(job,9,c.byref(limits),c.sizeof(limits)):
                raise c.WinError(c.get_last_error())
            p=subprocess.Popen([sys.executable,'-I','-B',__file__],cwd=cwd,env=env,
                stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            if not k.AssignProcessToJobObject(job,int(p._handle)):raise c.WinError(c.get_last_error())
            check()
            p.stdin.write(json.dumps(argv).encode()+b'\n')
            p.stdin.close()
            end=time.monotonic()+timeout
            while p.poll() is None:
                check()
                if time.monotonic()>end:raise TimeoutError('Recipe exceeded budget')
                time.sleep(.05)
            check()
        finally:
            k.CloseHandle(job)
            if p:
                p.stdin.close()
                p.wait(timeout=6)
        log.seek(0,2)
        log.seek(max(0,log.tell()-32000))
        return p.returncode,log.read().decode('utf8','replace')
