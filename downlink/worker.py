"""Isolated yt-dlp entry point. Only the parent supplies the job through a pipe."""

import builtins
import getpass
import json
import os
import sys


def main(empty):
    control = sys.stdin.buffer
    job = json.loads(control.readline())
    sys.argv = ["yt-dlp", *job["args"]]

    def prompt(text="", secret=False):
        request = json.dumps([str(text), secret])
        print("\n" + job["marker"] + request, file=sys.stderr, flush=True)
        reply = control.readline()
        if not reply:
            raise KeyboardInterrupt
        return json.loads(reply)

    if job["interactive"]:
        # Native config files must not consume the parent control stream.
        sys.stdin = empty
        builtins.input = prompt
        getpass.getpass = lambda prompt_text="Password", *a, **kw: prompt(
            kw.get("prompt", prompt_text), True
        )
    if job["output"]:
        with open(job["output"], "xb") as sink:
            os.dup2(sink.fileno(), 1)
    import yt_dlp

    yt_dlp.main()


if __name__ == "__main__":
    with open(os.devnull, encoding="utf8") as empty:
        main(empty)
