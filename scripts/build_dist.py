"""构建 PyInstaller 目录产物并校验内容。"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "packaging" / "voice_assistant.spec"
DIST_DIR = ROOT / "dist" / "VoiceAssistant"
FORBIDDEN_NAMES = {".env", "config.json"}


def validate_dist(dist_dir: Path) -> list[str]:
    problems: list[str] = []
    exe = dist_dir / "VoiceAssistant.exe"
    if not exe.is_file():
        problems.append(f"缺少可执行文件：{exe}")
    sounds = dist_dir / "_internal" / "assets" / "sounds"
    if not (sounds / "voice-start.wav").is_file() or not (sounds / "voice-end.wav").is_file():
        problems.append("缺少打包后的音效资源 assets/sounds")
    if not (dist_dir / "使用说明.txt").is_file():
        problems.append("缺少使用说明.txt")
    for path in dist_dir.rglob("*"):
        if path.name in FORBIDDEN_NAMES or path.name.startswith(".env.") or path.suffix.lower() == ".key":
            problems.append(f"构建产物中不得包含敏感或用户文件：{path.relative_to(dist_dir)}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-build", action="store_true", help="只校验现有产物")
    parser.add_argument("--log-level", default="WARN")
    args = parser.parse_args()
    if not args.skip_build:
        command = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(ROOT / "dist"),
            "--workpath",
            str(ROOT / "build" / "pyinstaller"),
            "--log-level",
            args.log_level,
            str(SPEC),
        ]
        print("running:", " ".join(command))
        subprocess.run(command, cwd=ROOT, check=True)
        guidance = ROOT / "packaging" / "使用说明.txt"
        if guidance.is_file():
            DIST_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(guidance, DIST_DIR / "使用说明.txt")
    problems = validate_dist(DIST_DIR)
    if problems:
        print("RESULT: FAIL")
        for problem in problems:
            print(" -", problem)
        return 1
    exe = DIST_DIR / "VoiceAssistant.exe"
    total_bytes = sum(path.stat().st_size for path in DIST_DIR.rglob("*") if path.is_file())
    print(f"dist: {DIST_DIR}")
    print(f"exe: {exe} ({exe.stat().st_size} bytes)")
    print(f"total size: {total_bytes / (1024 * 1024):.1f} MiB")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
