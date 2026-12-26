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
assert meta[-1].split()==['990a8af88d8c665ffc811943cc3eeb29e0df5431','e62230eabd3335ab4b82a1360f25ee91e022b65f','a61d4961fa99e81d3e7535da3b75e0d1fa7afad7']
assert meta[-2].split()[0]=='53e7dee9d41a7d47e268f447bed2d9444273ab89'
bp=E/'bash-preexec.sh'
urllib.request.urlretrieve('https://raw.githubusercontent.com/rcaloras/bash-preexec/5ae4758c36e8391fb3932e6ae68c283489fc813d/bash-preexec.sh',bp)
digest=hashlib.sha256(bp.read_bytes()).hexdigest()
print('bash-preexec',digest)
assert digest=='33de4e70ee84981d46e7d8a0e3105f1dd9affc9c4178594446cd96e7ef3b2752'
prompt="PROMPT_COMMAND='history -a; echo PROMPT'"
cases={'existing':(prompt,''),'replace':('',prompt)}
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
precmd() {{ echo BP_PRECMD; }}
preexec() {{ echo "BP_EXEC $1"; }}
{before}
source "$NIUBASH/oh-my-niu.niu"
{after}
source "{bp.as_posix()}"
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
        print(v,ref,k,'pty',p.exitstatus,(d/'terminal.txt').read_bytes())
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
            try:run(exe,v,ref,k,True)
            except Exception:traceback.print_exc()
for v in ['1.5.2','1.5.9']:
    for ref in ['base','candidate']:
        for k in cases:
            d=E/v/ref/(k+'-pty')
            assert (d/'exit').read_text()=='0' and not (d/'timeout').exists(),d
            s=(d/'terminal.txt').read_text()
            print(v,ref,k,'callbacks',[x.splitlines()[0] for x in s.split('HOOK ')[1:]])
            assert 'BP_PRECMD' in s and 'BP_EXEC echo first' in s,d
            assert 'HOOK echo first\nfirst\nHOOK echo "$_"\nfirst' in s and 'HOOK echo $_\necho' in s,d
            if ref=='base':
                assert 'HOOK __bp_' in s,d
            else:
                expected=['echo first','echo "$_"','echo','echo $_']
                hooks=[x.splitlines()[0] for x in s.split('HOOK ')[1:]]
                assert hooks in (expected,expected+['exit']),d
                assert 'HOOK ' not in s.split('READY>')[0] and s.count('BP_PRECMD')==3,d
            print('checked',v,ref,k,'hooks',s.count('HOOK '),'BP_PRECMD',s.count('BP_PRECMD'))
