"""调用 Inno Setup 编译安装包。"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISS = ROOT / "packaging" / "installer.iss"
DIST_EXE = ROOT / "dist" / "VoiceAssistant" / "VoiceAssistant.exe"
INSTALLER = ROOT / "dist" / "installer" / "VoiceAssistant-Setup-0.1.0.exe"


def find_iscc() -> Path | None:
    env_path = (os.environ.get("ISCC_PATH") or "").strip()
    if env_path and Path(env_path).is_file():
        return Path(env_path)
    for name in ("ISCC.exe", "ISCC", "iscc.exe", "iscc"):
        found = shutil.which(name)
        if found:
            return Path(found)
    for candidate in (
        Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
        Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    ):
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    if not DIST_EXE.is_file():
        print(f"RESULT: FAIL - 未找到 {DIST_EXE}，请先运行 scripts/build_dist.py")
        return 1
    iscc = find_iscc()
    if iscc is None:
        print("RESULT: FAIL - 未找到 Inno Setup 的 ISCC.exe，请安装 Inno Setup 6 或设置 ISCC_PATH")
        return 1
    if not (ROOT / "packaging" / "languages" / "ChineseSimplified.isl").is_file():
        print("RESULT: FAIL - 缺少 packaging/languages/ChineseSimplified.isl")
        return 1
    command = [str(iscc), str(ISS)]
    print("running:", " ".join(command))
    completed = subprocess.run(command, cwd=ROOT / "packaging", capture_output=True)
    raw = (completed.stdout or b"") + (completed.stderr or b"")
    output = raw.decode("utf-8", errors="replace")
    if "锟" in output or "\ufffd" in output:
        output = raw.decode("gbk", errors="replace")
    print(output[-3000:])
    if completed.returncode != 0:
        print("RESULT: FAIL - ISCC 编译失败")
        return 1
    if not INSTALLER.is_file():
        print(f"RESULT: FAIL - 未生成安装包：{INSTALLER}")
        return 1
    size_mb = INSTALLER.stat().st_size / (1024 * 1024)
    print(f"installer: {INSTALLER} ({size_mb:.1f} MiB)")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
