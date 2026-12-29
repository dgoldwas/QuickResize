import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Always, whatever the shell says: no test window, sound or clipboard use may reach the real desktop.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
# A test that forgets the settings_file fixture still never reaches the real settings.
os.environ["APPDATA"] = tempfile.mkdtemp(prefix="quickresize-tests-")


@pytest.fixture(autouse=True)
def private_update_folder(tmp_path, monkeypatch):
    """Opening a window reads and clears the last update's result, which must not be the real one."""
    from qr import updates

    monkeypatch.setattr(updates, "work_folder", lambda: tmp_path / "update")
