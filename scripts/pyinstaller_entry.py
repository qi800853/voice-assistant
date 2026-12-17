"""PyInstaller 打包入口：启动语音助手。"""

import multiprocessing

from voice_assistant.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
