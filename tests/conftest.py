import logging
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from voice_assistant.logging_setup import setup_logging


@pytest.fixture(scope="session", autouse=True)
def _quiet_redacting_logging():
    setup_logging(level=logging.CRITICAL, file_logging=False)


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
