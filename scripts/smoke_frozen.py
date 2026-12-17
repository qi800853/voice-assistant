"""冒烟测试打包后的 exe：隔离配置目录启动，检查本地日志写出启动与热键监听。"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXE = ROOT / "dist" / "VoiceAssistant" / "VoiceAssistant.exe"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", default=str(DEFAULT_EXE))
    parser.add_argument("--timeout", type=float, default=20.0)
    parser.add_argument("--keep-config", action="store_true")
    args = parser.parse_args()
    exe = Path(args.exe).resolve()
    if not exe.is_file():
        print(f"RESULT: FAIL - exe not found: {exe}")
        return 1
    work_dir = Path(tempfile.mkdtemp(prefix="va-frozen-smoke-"))
    cfg_dir = work_dir / "config"
    env = dict(os.environ)
    env["VOICE_ASSISTANT_CONFIG_DIR"] = str(cfg_dir)
    env.pop("VOICE_ASSISTANT_LOG_DIR", None)
    env.pop("DEEPSEEK_API_KEY", None)
    log_path = cfg_dir / "logs" / "voice-assistant.log"
    proc = subprocess.Popen(
        [str(exe)],
        cwd=str(work_dir),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    deadline = time.monotonic() + args.timeout
    content = ""
    ok = False
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            break
        if log_path.is_file():
            try:
                content = log_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            if "启动语音助手" in content and "全局热键已监听" in content:
                ok = True
                break
        time.sleep(0.2)
    alive = proc.poll() is None
    if alive:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
            proc.wait()
    stdout, stderr = proc.communicate()
    print(f"exe: {exe}")
    print(f"config dir: {cfg_dir}")
    print(f"log path: {log_path} exists={log_path.is_file()}")
    print("log tail:")
    print(content[-800:] if content else "<empty>")
    if stdout:
        print("stdout:", stdout.decode("utf-8", errors="replace")[:400])
    if stderr:
        print("stderr:", stderr.decode("utf-8", errors="replace")[:400])
    print(f"process alive at check: {alive}, exit code after stop: {proc.returncode}")
    if not args.keep_config:
        shutil.rmtree(work_dir, ignore_errors=True)
    if ok and alive:
        print("RESULT: PASS")
        return 0
    print("RESULT: FAIL")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
