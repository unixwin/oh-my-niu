from pathlib import Path
import os,sys,subprocess,hashlib,zipfile,urllib.request,platform,json,traceback,threading,time,shutil
E=Path('evidence').resolve()
E.mkdir(exist_ok=True)
shutil.copy(__file__,E)
meta=[platform.platform(),sys.version]
for ref in ['base','candidate']:
    meta.append(subprocess.check_output(['git','-C',ref,'log','-1','--format=%H %P'],text=True))
(E/'meta.txt').write_text('\n'.join(meta))
print(meta)
assert '53e7dee9d41a7d47e268f447bed2d9444273ab89' in meta[-1] if os.name=='nt' else True
cases={
'existing':("PROMPT_COMMAND='history -a; __bp_install'",""),
'array':("PROMPT_COMMAND=('history -a' '__bp_install')",""),
'append':("",'PROMPT_COMMAND="$PROMPT_COMMAND; __bp_install"'),
'append_array':("PROMPT_COMMAND=('history -a')","PROMPT_COMMAND+=(__bp_install)"),
'replace':("",'PROMPT_COMMAND=__bp_install'),
'ps0':("PS0='original>'","PS0='later>'"),
'late_debug':("",'''trap 'echo "LATE $BASH_COMMAND"' DEBUG'''),
'olddebug':("""trap 'echo "OLD $BASH_COMMAND"' DEBUG""",""),
}
cmds=['echo first; echo "$_"','echo ;echo $_','exit']
def run(exe,v,ref,k,pty=False):
    d=E/v/ref/(k+('-pty' if pty else ''))
    d.mkdir(parents=True,exist_ok=True)
    plugin=d/'plugins/check/check.plugin.niu'
    plugin.parent.mkdir(parents=True,exist_ok=True)
    plugin.write_text('record() { echo "HOOK $NIU_PREEXEC_COMMAND"; }\nniubash_add_preexec_hook record\n',newline='\n')
    rc=d/'rc'
    before,after=cases[k]
    rc.write_text(f"""NIUBASH="{Path(ref).resolve().as_posix()}"
NIU_CUSTOM="{d.as_posix()}"
NIU_THEME=
NIU_PLUGINS=(check)
__bp_install() {{ echo MOCK; : internal; }}
{before}
source "$NIUBASH/oh-my-niu.niu"
{after}
: rc-tail
PS1='READY> '
""",newline='\n')
    home=d/'home'
    home.mkdir(exist_ok=True)
    env=dict(os.environ,HOME=str(home),TERM='dumb')
    args=[str(exe),'--rcfile',str(rc)]+([] if pty else ['--noediting'])+['-i']
    (d/'argv.json').write_text(json.dumps(args))
    if pty:
        from winpty import PtyProcess,Backend
        p=PtyProcess.spawn(args,env=env,backend=Backend.ConPTY)
        def reader():
            with (d/'terminal.txt').open('w',encoding='utf8',newline='') as f:
                try:
                    while True:
                        s=p.read(8192)
                        if not s: break
                        f.write(s);f.flush()
                except EOFError: pass
        t=threading.Thread(target=reader,daemon=True)
        t.start()
        with (d/'stdin').open('w',newline='') as f:
            for i,c in enumerate(cmds):
                for _ in range(60):
                    if (d/'terminal.txt').exists() and (d/'terminal.txt').read_bytes().count(b'READY>')>=2*i+1: break
                    time.sleep(.05)
                if not p.isalive(): break
                p.write(c+'\r');f.write(c+'\r');time.sleep(.4)
        t.join(5)
        if p.isalive():
            p.terminate(force=True)
            (d/'timeout').touch()
        (d/'exit').write_text(str(p.exitstatus))
        print(v,ref,k,'pty',p.exitstatus,(d/'terminal.txt').read_bytes()[-650:])
    else:
        data=('\n'.join(cmds)+'\n').encode()
        (d/'stdin').write_bytes(data)
        r=subprocess.run(args,env=env,input=data,capture_output=True,timeout=15)
        (d/'stdout').write_bytes(r.stdout)
        (d/'stderr').write_bytes(r.stderr)
        (d/'exit').write_text(str(r.returncode))
        print(v,ref,k,r.returncode,r.stdout[-280:],r.stderr[-120:])
for v,digest in [('1.5.9','9a978204d6baf4918c67fdfc8e59d417d10d2f02a9e65b42782969133f4969e3'),('1.5.2','ac17f2fc70dafbd2cad9d08fedca5696ab2118aaef22a1719489c6526bfe241e')]:
    if os.name=='nt':
        url=f'https://github.com/unixwin/niubash/releases/download/v{v}/niubash-v{v}-win-x64.zip'
        urllib.request.urlretrieve(url,'niu.zip')
        assert hashlib.sha256(Path('niu.zip').read_bytes()).hexdigest()==digest
        with zipfile.ZipFile('niu.zip') as z:z.extractall(v)
        print(list(Path(v).rglob('niu*.exe'))[:10])
        exe=next(Path(v).resolve().rglob('niu.exe'))
    else: exe=Path('/tmp/niu19/n'+v)
    for ref in ['base','candidate']:
        for k in cases:
            try:run(exe,v,ref,k)
            except Exception:traceback.print_exc()
        if os.name=='nt':
            for k in cases:
                try:run(exe,v,ref,k,True)
                except Exception:traceback.print_exc()
import base64,io
out=io.BytesIO()
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(E.rglob('*')):
        if f.is_file() and 'home' not in f.relative_to(E).parts:
            z.write(f,f.relative_to(E))
print('archive_sha256',hashlib.sha256(out.getvalue()).hexdigest())
b64=base64.b64encode(out.getvalue()).decode()
for i in range(0,len(b64),2048):print('ARCHIVE19',b64[i:i+2048])
for v in ['1.5.2','1.5.9']:
    for ref in ['base','candidate']:
        for k in cases:
            for suffix in ['','-pty']:
                d=E/v/ref/(k+suffix)
                assert (d/'exit').read_text()=='0' and not (d/'timeout').exists(),d
                s=(d/('terminal.txt' if suffix else 'stdout')).read_text()
                if k in ['existing','array','append','append_array']:
                    if ref=='base':assert 'niubash_hook_dispatch_preexec' in s,d
                    else:
                        assert 'HOOK __bp_install' not in s and 'HOOK history' not in s and 'HOOK unset' not in s,d
                        assert 'HOOK echo first\nfirst\nHOOK echo "$_"\nfirst' in s and 'HOOK echo $_\necho' in s,d
