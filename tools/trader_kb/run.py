"""Windows: refresh catalogs and drain queue, keeping the index current."""
import sys, subprocess, time, msvcrt
from catalog import root


def launch(name, *args):
    with (root / (name + ".log")).open("ab") as log:
        return subprocess.Popen(
            [sys.executable, "-X", "utf8", "-u", str(root / (name + ".py")), *args],
            cwd=root,
            stdout=log,
            stderr=subprocess.STDOUT,
        )


if __name__ == "__main__":
    with (root / "run.lock").open("ab") as handle:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        (root / "catalog.done").unlink(missing_ok=True)
        catalog = launch("catalog", *sys.argv[1:])
        worker = launch("collect")
        while True:
            if launch("kb", "sync").wait():
                raise SystemExit("Index error")
            if worker.poll() is not None:
                if worker.returncode:
                    raise SystemExit("Worker error")
                if launch("kb", "sync").wait():
                    raise SystemExit("Index error")
                break
            if catalog.poll() not in (None, 0):
                (root / "catalog.done").touch()
            time.sleep(90)
