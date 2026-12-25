"""Скорость Диска: сколько секунд занимает одна команда rclone и сколько раз Google просит подождать («Проверка Диска», what = speed).
25.12 одна команда шла 15–20 с: раскладка двенадцати роликов заняла больше получаса. В журнал — только секунды и счётчики."""
from __future__ import annotations

import re
import subprocess
import sys
import time

LIMIT = re.compile(r"rate ?limit|quota exceeded", re.I)
ASK = {"папки Done": ["lsjson", "gdrive:Done", "--dirs-only"], "все папки Done": ["lsjson", "gdrive:Done", "-R", "--dirs-only", "--fast-list"],
       "маленький файл": ["cat", "gdrive:_autoedit_state/film/shelf.json"], "файлы проб": ["lsjson", "gdrive:_autoedit_state/previews", "--files-only"]}
SERVER = {"папки Done": ["operations/list", "fs=gdrive:", "remote=Done"], "файлы проб": ["operations/list", "fs=gdrive:", "remote=_autoedit_state/previews"]}


def measured(cmd: list[str]) -> tuple[float, int, int]:
    """→ секунды, отказы «слишком часто», код возврата."""
    t = time.time()
    res = subprocess.run(["rclone", *cmd, "-vv"], capture_output=True, text=True, timeout=600)
    return time.time() - t, len(LIMIT.findall(res.stderr)), res.returncode


def main(times: int = 4) -> int:
    for name, cmd in ASK.items():
        got = [measured(cmd) for _ in range(times)]
        print(f"{name}: {', '.join(f'{s:.1f}' for s, _, _ in got)} с; отказов «слишком часто»: {', '.join(str(n) for _, n, _ in got)}"
              + ("" if not any(c for *_, c in got) else f"; коды {[c for *_, c in got]}"), flush=True)
    with open("/tmp/rcd.log", "w", encoding="utf-8") as log:       # один процесс на все команды: вход и папки помнит
        srv = subprocess.Popen(["rclone", "rcd", "--rc-no-auth", "--rc-addr", "127.0.0.1:5572", "-vv"], stdout=log, stderr=log)
        try:
            time.sleep(3)
            for name, cmd in SERVER.items():
                got = []
                for _ in range(times):
                    t = time.time()
                    res = subprocess.run(["rclone", "rc", "--rc-addr", "127.0.0.1:5572", *cmd], capture_output=True, text=True, timeout=600)
                    got.append((time.time() - t, res.returncode))
                print(f"один процесс, {name}: {', '.join(f'{s:.1f}' for s, _ in got)} с" + ("" if not any(c for _, c in got) else f"; коды {[c for _, c in got]}"), flush=True)
        finally:
            srv.terminate()
            srv.wait(20)
    print(f"один процесс: отказов «слишком часто» {len(LIMIT.findall(open('/tmp/rcd.log', encoding='utf-8').read()))}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
