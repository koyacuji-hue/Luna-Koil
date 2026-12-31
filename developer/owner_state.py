"""Current-user DPAPI binding and pre-DDL backup of existing application state."""
import ctypes as c
import sqlite3, os, uuid
from ctypes import wintypes as w

class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('data',c.c_void_p)]

def seal(data,opening=False):
    buf=c.create_string_buffer(data)
    src=Blob(len(data),c.addressof(buf))
    out=Blob()
    lib=c.WinDLL('crypt32',use_last_error=True)
    fn=lib.CryptUnprotectData if opening else lib.CryptProtectData
    if not fn(c.byref(src),None,None,None,None,1,c.byref(out)):
        raise PermissionError('Windows user binding failed')
    try:return c.string_at(out.data,out.size)
    finally:c.windll.kernel32.LocalFree(c.c_void_p(out.data))

MARK=b'Luna Unified owner binding 04'
def prepare(home):
    path=home/'state.sqlite'
    if home.is_symlink() or home.is_junction() or path.is_symlink() or (path.exists() and path.stat().st_nlink!=1):
        raise PermissionError('Unsafe profile')
    db=sqlite3.connect(path)
    try:
        if db.execute("select 1 from sqlite_master where name='s4_owner'").fetchone():
            row=db.execute('select binding from s4_owner where id=1').fetchone()
            if not row or seal(row[0],True)!=MARK:raise PermissionError('Owner profile unavailable')
            return
        if db.execute("select count(*) from sqlite_master").fetchone()[0]:
            target=home/('pre-s04-'+uuid.uuid4().hex+'.sqlite')
            backup=sqlite3.connect(target)
            try:
                db.backup(backup)
                if backup.execute('pragma integrity_check').fetchall()!=[('ok',)]:raise RuntimeError('Backup invalid')
            finally:backup.close()
        with db:
            db.execute('begin immediate')
            db.execute('create table s4_owner(id integer primary key,binding blob not null)')
            db.execute('insert into s4_owner values(1,?)',(seal(MARK),))
            db.execute('create table s4_specs(id text primary key,spec text,checkpoint text)')
            db.execute('create table s4_projects(root text primary key,fingerprint text)')
            db.execute('create table s4_topics(pattern integer primary key,family text,origin text)')
            db.execute('create table s4_notes(id integer primary key,topic text unique,body text,source text,at real)')
            db.execute('create table s4_schedule(id integer primary key,minutes integer,due real,remaining integer,cpu integer,gpu integer,ram integer)')
    finally:db.close()
