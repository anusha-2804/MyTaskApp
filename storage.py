"""Safe reading and writing of the app's JSON data files."""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path


def atomic_write_json(path, data):
    """Write JSON so a crash or power loss never leaves a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=path.parent,
        delete=False
    )
    try:
        with handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(handle.name, path)
    except BaseException:
        Path(handle.name).unlink(missing_ok=True)
        raise


def quarantine_file(path):
    """Move a damaged file aside so it is kept but no longer loaded."""
    path = Path(path)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.stem}.corrupt-{stamp}{path.suffix}")
    counter = 1
    while target.exists():
        target = path.with_name(
            f"{path.stem}.corrupt-{stamp}-{counter}{path.suffix}"
        )
        counter += 1
    path.replace(target)
    return target


class LoadResult:
    """The data read from a file, plus a message if it had to be reset."""

    def __init__(self, data, warning=None, writable=True):
        self.data = data
        self.warning = warning
        # False when a damaged file could not be moved aside: saving would
        # overwrite it, so the caller should keep changes in memory only.
        self.writable = writable


def load_json(path, default, expected_type):
    """Read a JSON file, setting a damaged one aside instead of failing.

    Returns a LoadResult. If the file is missing, ``data`` is ``default``.
    If it cannot be parsed or has the wrong top-level type, it is renamed to
    ``<name>.corrupt-<timestamp>.json``, ``data`` is ``default`` and
    ``warning`` explains what happened. Never raises for a bad file.
    """
    path = Path(path)
    if not path.exists():
        return LoadResult(default)
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        problem = f"could not be read ({error})"
    else:
        if isinstance(data, expected_type):
            return LoadResult(data)
        problem = "has an unexpected format"

    try:
        moved_to = quarantine_file(path)
    except OSError as error:
        return LoadResult(
            default,
            f"{path.name} {problem}, and it could not be moved aside "
            f"({error}). Changes will not be saved until the app restarts.",
            writable=False
        )
    return LoadResult(
        default,
        f"{path.name} {problem}. It was saved as {moved_to.name} "
        "and the app started without it."
    )
