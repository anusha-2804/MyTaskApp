import copy
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

os.environ.setdefault("KIVY_NO_ARGS", "1")
os.environ.setdefault("KIVY_NO_CONSOLELOG", "1")
os.environ.setdefault("KIVY_NO_FILELOG", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import task_data  # noqa: E402
import task_manager  # noqa: E402
import time_off  # noqa: E402
from task_manager import TaskManager  # noqa: E402

SEED_TASKS = copy.deepcopy(task_data.TASKS)


class FakeToday:
    """Controls what the task logic believes today's date is."""

    def __init__(self, value):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, days=1):
        self.value += timedelta(days=days)


@pytest.fixture
def today(monkeypatch):
    clock = FakeToday(date(2026, 12, 9))
    monkeypatch.setattr(task_manager, "_today", clock)
    return clock


def load_store(path):
    """Start the task store from scratch, as the app does at launch."""
    TaskManager._storage_loaded = False
    TaskManager.load_warning = None
    task_data.TASKS.clear()
    task_data.TASKS.update(copy.deepcopy(SEED_TASKS))
    TaskManager.configure_storage(path)
    return TaskManager()


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path


@pytest.fixture
def store(data_dir, today):
    manager = load_store(data_dir / "task_history.json")
    time_off.configure_storage(data_dir / "days_off.json")
    yield manager
    TaskManager._storage_loaded = False
    TaskManager._storage_path = None
    task_data.TASKS.clear()
    task_data.TASKS.update(copy.deepcopy(SEED_TASKS))
