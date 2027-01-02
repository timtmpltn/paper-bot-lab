"""Single-instance flock guard (plumbing, added 2027-01-01 duplicate audit).

Duplicate bot processes from supervisor/relaunch races double-logged trades
(312 extra rows in crypto_multi_log.csv). State was not double-counted
(last writer won), but logs/recents/insights were distorted. Each long-
running lab process now holds an exclusive flock for its lifetime; a second
copy exits immediately instead of trading/logging in parallel.
"""
import fcntl, os, sys

_fds = []  # keep lock fds open for process lifetime


def acquire(name):
    path = f"/tmp/paper-bot-lab-{name}.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"{name}: another instance holds {path}, exiting", flush=True)
        sys.exit(0)
    os.ftruncate(fd, 0)
    os.write(fd, f"{os.getpid()}\n".encode())
    _fds.append(fd)
    return fd
