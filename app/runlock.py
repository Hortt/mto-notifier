import fcntl
from contextlib import contextmanager


class AlreadyRunningError(Exception):
    pass


@contextmanager
def exclusive_run(lock_path: str):
    with open(lock_path, "w") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise AlreadyRunningError(lock_path) from error
        yield
