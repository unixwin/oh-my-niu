"""Run with python3 tools/smoke_preexec.py /path/to/niu."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        plugin = home / "plugins/check/check.plugin.niu"
        plugin.parent.mkdir(parents=True)
        plugin.write_text(
            'record_command() { echo "hook: $NIU_PREEXEC_COMMAND"; }\n'
            'niubash_add_preexec_hook record_command\n'
        )
        rc = home / "rc"
        for prompt, tail in (
            ("'history -a; echo prompt;'", ""),
            ("('history -a' 'echo prompt')", ""),
            ("'history -a'", 'PROMPT_COMMAND="$PROMPT_COMMAND; echo prompt"'),
            ("('history -a')", "PROMPT_COMMAND+=('echo prompt')"),
            ("''", "PROMPT_COMMAND='echo prompt'"),
        ):
            rc.write_text(
                f"PROMPT_COMMAND={prompt}\n"
                'NIU_CUSTOM="$HOME"\n'
                'NIU_PLUGINS=(check)\n'
                'NIU_THEME=\n'
                'source "$NIUBASH/oh-my-niu.niu"\n'
                f"{tail}\n"
                ': rc-tail\n'
            )
            result = subprocess.run(
                [sys.argv[1], "--rcfile", str(rc), "-C", 'echo first; echo "$_"'],
                env=dict(os.environ, HOME=tmp, NIUBASH=str(ROOT)),
                capture_output=True, text=True, check=True, timeout=15,
            )
            expected = ['prompt', 'hook: echo first', 'first', 'hook: echo "$_"', 'first']
            if result.stdout.splitlines() != expected:
                raise SystemExit(f"PROMPT_COMMAND={prompt} {tail}\n{result.stdout}{result.stderr}")
    print("preexec smoke ok")


if __name__ == "__main__":
    main()
