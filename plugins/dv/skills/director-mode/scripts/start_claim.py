"""Durable start journal on the single Skills authority host."""
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("the durable evidence contains duplicate fields")
    return obj


class StartClaim:
    def __init__(self, folder, ticket, *, existing_only=False):
        self.folder = Path(folder)
        self.path = self.folder / (ticket + ".json")
        lock_path = self.folder / (ticket + ".lock")
        if existing_only:
            if not os.path.lexists(self.path):
                raise FileNotFoundError("there is no original claim to reconcile")
        else:
            self.folder.mkdir(mode=0o700, exist_ok=True)
            sync_directory(self.folder.parent)
        info = self.folder.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError("the claim directory is not owner-controlled")
        flags = os.O_RDONLY if existing_only else os.O_RDWR | os.O_CREAT
        self.lock = self.open_owned(lock_path, flags)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if existing_only or os.path.lexists(self.path):
                with self.open_owned(self.path) as record:
                    self.record = json.load(record, object_pairs_hook=unique_fields)
            else:
                self.record = None
        except BaseException:
            self.lock.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.lock.close()

    @staticmethod
    def open_owned(path, flags=os.O_RDONLY):
        fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        stream = os.fdopen(fd, "w" if flags & os.O_WRONLY else "r", encoding="utf-8")
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            stream.close()
            raise ValueError("the existing claim file is not owner-controlled")
        return stream

    def save(self, **changes):
        record = {**(self.record or {}), **changes}
        # Sync both the record and the directory entry before starting an Orca mutation.
        with tempfile.NamedTemporaryFile(mode="w", dir=self.folder, delete=False) as stream:
            try:
                json.dump(record, stream)
                stream.flush()
                os.fsync(stream.fileno())
                os.replace(stream.name, self.path)
            finally:
                if os.path.exists(stream.name):
                    os.unlink(stream.name)
        sync_directory(self.folder)
        self.record = record

    def receipt_path(self, phase):
        return self.path.with_suffix("." + phase + ".json")

    def mutate(self, phase, argv, timeout):
        self.save(phase=phase)
        # If the caller dies, the original Orca process can still write its reply. Its
        # inherited descriptor keeps reconciliation from racing that in-flight process.
        reply_path = self.receipt_path(phase)
        error_path = reply_path.with_suffix(".stderr")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        with self.open_owned(reply_path, flags) as reply, self.open_owned(error_path, flags) as error:
            proc = subprocess.run(argv, stdout=reply, stderr=error, text=True,
                                  stdin=subprocess.DEVNULL, pass_fds=(self.lock.fileno(),),
                                  start_new_session=True, timeout=timeout)
            os.fsync(reply.fileno())
        sync_directory(self.folder)
        return subprocess.CompletedProcess(argv, proc.returncode, reply_path.read_text(),
                                           error_path.read_text())

    def receipt(self, phase):
        try:
            path = self.receipt_path(phase)
            with self.open_owned(path) as receipt:
                data = json.load(receipt, object_pairs_hook=unique_fields)
            if (data.get("ok") is True and data.get("error") is None and isinstance(data.get("result"), dict)
                    and data.get("_meta", {}).get("runtimeId") == self.record["destination"]["runtimeId"]):
                return data["result"]
        except (OSError, ValueError, AttributeError):
            pass
        return None
