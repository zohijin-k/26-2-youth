"""Single-host, cross-worker serialization of applicant writes.

Locks are advisory OS file locks (flock on macOS/Linux, msvcrt byte-range locks
on Windows): all workers must share this local lock namespace and database.
Multi-host/remote-database deployments require database row/advisory locking
instead. Lock files are deliberately never unlinked.
"""
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from hashlib import sha256
import asyncio
from collections import deque
import os
from pathlib import Path
import tempfile
import time

from . import models

_active = ContextVar('application_write_guards', default=frozenset())
#: 신청 쓰기 잠금을 기다리는 비동기 요청의 줄(이 프로세스, 잠금 키별, 도착 순서). 이벤트 루프 스레드에서만 만진다.
_waiting: dict = {}

if os.name == 'nt':
    import msvcrt

    def _try_lock(fd: int) -> bool:
        """Take the exclusive lock without waiting. False if another handle holds it."""
        # Lock the first byte; Windows allows locking past end of file.
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _unlock(fd: int) -> None:
        # Windows releases locks of a closed handle only eventually; unlock first.
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass

    def _lock_blocking(fd: int) -> None:
        # msvcrt.LK_LOCK gives up after ~10 seconds, so poll instead.
        while not _try_lock(fd):
            time.sleep(.01)

    def _user_tag() -> str:
        import getpass
        try:
            user = getpass.getuser()
        except Exception:  # no USERNAME etc.; %TEMP% is per user anyway
            user = 'user'
        return 'win-' + sha256(user.encode('utf-8')).hexdigest()[:12]
else:
    import fcntl

    def _try_lock(fd: int) -> bool:
        """Take the exclusive lock without waiting. False if another descriptor holds it."""
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True

    def _unlock(fd: int) -> None:
        # flock is released by os.close (also on exceptions/process termination).
        pass

    def _lock_blocking(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX)

    def _user_tag() -> str:
        return str(os.getuid())


def _key(application_id: int) -> str:
    url = models.engine.url
    database = str(url)
    if url.get_backend_name() == 'sqlite' and url.database and url.database != ':memory:':
        database = str(url.set(database=str(Path(url.database).resolve())))
    return sha256(database.encode()).hexdigest() + '-' + str(application_id)


def _open(key: str):
    directory = Path(tempfile.gettempdir()) / f'jeonbuk-application-writes-{_user_tag()}'
    directory.mkdir(mode=0o700, exist_ok=True)
    return os.open(directory / (key + '.lock'), os.O_CREAT | os.O_RDWR, 0o600)


@contextmanager
def application_write(application_id: int):
    if models._session_bind.get() is not None:
        # An outer SQLite writer already serializes this service composition.
        # Never acquire a file guard in DB -> file order.
        yield
        return
    key = _key(application_id)
    if key in _active.get():
        yield
        return
    fd = _open(key)
    token = None
    try:
        _lock_blocking(fd)
        token = _active.set(_active.get() | {key})
        yield
    finally:
        if token is not None:
            _active.reset(token)
            _unlock(fd)
        os.close(fd)


@asynccontextmanager
async def async_application_write(application_id: int):
    if models._session_bind.get() is not None:
        # An outer SQLite writer already serializes this service composition.
        # Never acquire a file guard in DB -> file order.
        yield
        return
    key = _key(application_id)
    if key in _active.get():
        yield
        return
    fd = _open(key)
    token = None
    # 11-28: 이 프로세스 안에서는 도착한 순서대로 잠금을 받는다. 전에는 기다리는 요청들이 각자 10ms마다 잠금을 시도해
    # 먼저 시도한 쪽이 받았다 — 같은 신청에 두 요청이 함께 기다리면 나중에 온 요청이 먼저 처리되고 먼저 온 요청이 그 뒤에
    # 덮어쓸 수 있었다. 여러 서버 프로세스 사이의 순서는 여전히 OS 파일 잠금이 정한다(도착 순서 보장 없음).
    queue = _waiting.setdefault(key, deque())
    turn = object()
    queue.append(turn)
    try:
        while queue[0] is not turn or not _try_lock(fd):
            await asyncio.sleep(.01)
        token = _active.set(_active.get() | {key})
        yield
    finally:
        queue.remove(turn)
        if not queue:
            _waiting.pop(key, None)
        if token is not None:
            _active.reset(token)
            _unlock(fd)
        os.close(fd)


def guarded_write(function):
    """Also protect internal calls which do not pass through ASGI middleware."""
    from functools import wraps
    from inspect import iscoroutinefunction, signature
    parameters = signature(function)
    def identifier(args, kwargs):
        values = parameters.bind(*args, **kwargs).arguments
        if 'application_id' in values:
            return values['application_id']
        return values['app'].id or 0
    if iscoroutinefunction(function):
        @wraps(function)
        async def asynchronous(*args, **kwargs):
            async with async_application_write(identifier(args, kwargs)):
                return await function(*args, **kwargs)
        return asynchronous
    @wraps(function)
    def synchronous(*args, **kwargs):
        with application_write(identifier(args, kwargs)):
            return function(*args, **kwargs)
    return synchronous
