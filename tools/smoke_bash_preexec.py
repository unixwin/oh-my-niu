"""python3 tools/smoke_bash_preexec.py /path/to/niu /path/to/bash-preexec.sh

Use rcaloras/bash-preexec at 5ae4758c36e8391fb3932e6ae68c283489fc813d.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    niu, bp = map(Path, sys.argv[1:])
    if hashlib.sha256(bp.read_bytes()).hexdigest() != (
        '33de4e70ee84981d46e7d8a0e3105f1dd9affc9c4178594446cd96e7ef3b2752'
    ):
        raise SystemExit(__doc__)
    framework = 'source "$NIUBASH/oh-my-niu.niu"'
    third = 'source "$BP"'
    scalar = "PROMPT_COMMAND='history -a; echo PROMPT'"
    array = "PROMPT_COMMAND=('history -a' 'echo PROMPT')"
    for lines in (
        (scalar, third, framework),
        (scalar, framework, third),
        (array, framework, third),
        (framework, scalar, third),
        (framework, array, third),
    ):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            plugin = home / 'plugins/check/check.plugin.niu'
            plugin.parent.mkdir(parents=True)
            plugin.write_bytes(
                b'record() { echo "HOOK $NIU_PREEXEC_COMMAND"; }\n'
                b'niubash_add_preexec_hook record\n'
            )
            rc = home / 'rc'
            rc.write_bytes((
                'NIU_CUSTOM="$HOME"\nNIU_THEME=\nNIU_PLUGINS=(check)\n'
                'precmd() { echo BP_PRECMD; }\n'
                'preexec() { echo "BP_EXEC $1"; }\n'
                + '\n'.join(lines) + '\n: rc-tail\nPS1="READY> "\n'
            ).encode())
            result = subprocess.run(
                [str(niu.resolve()), '--rcfile', str(rc), '--noediting', '-i'],
                input='echo FIRST; echo "$_"\necho ;echo $_\necho LAST\nexit\n',
                env=dict(os.environ, HOME=home.as_posix(), NIUBASH=ROOT.as_posix(),
                         BP=bp.resolve().as_posix(), TERM='dumb'),
                cwd=home, capture_output=True, text=True, check=True, timeout=15,
            )
            hooks = [s for s in result.stdout.splitlines() if s.startswith('HOOK ')]
            if (hooks != ['HOOK echo FIRST', 'HOOK echo "$_"', 'HOOK echo',
                          'HOOK echo $_', 'HOOK echo LAST', 'HOOK exit']
                    or 'HOOK ' in result.stderr
                    or result.stdout.count('BP_PRECMD') != 4
                    or 'BP_EXEC echo FIRST' not in result.stderr
                    or 'HOOK echo $_\necho\n' not in result.stdout):
                raise SystemExit(f'{lines}\n{result.stdout}\n{result.stderr}')
    print('bash-preexec smoke ok (5 cases)')


if __name__ == '__main__':
    main()
