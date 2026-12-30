import atexit
import os
import threading
from contextlib import contextmanager
from psycopg import OperationalError
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout

URL = os.environ.get("DATABASE_URL", "")
_pool = None
_lock = threading.Lock()


def pool():
    global _pool
    with _lock:
        if _pool is None:
            if not URL:
                raise RuntimeError("DATABASE_URL is not set")
            # prepare_threshold=None keeps Supabase's connection pooler happy
            # the keepalives stop a quiet line from being dropped on the way, and notice within seconds if it was
            _pool = ConnectionPool(URL, min_size=3, max_size=8, open=True,
                                   kwargs={"row_factory": dict_row, "prepare_threshold": None, "autocommit": True, "keepalives": 1, "keepalives_idle": 20,
                                           "keepalives_interval": 5, "keepalives_count": 3, "tcp_user_timeout": 15000})
        return _pool


atexit.register(lambda: _pool and _pool.close())


def cut_off(e):
    """True when the line to the database had been closed. Asking again on a new line then works.
    Testing every line before use would also work, but costs each page an extra trip to the database."""
    return isinstance(e, OperationalError) and not isinstance(e, PoolTimeout)


def renew(old):
    """One closed line usually means they all are, so all are replaced."""
    global _pool
    with _lock:
        if _pool is not old:
            return   # someone else has just done it
        _pool = None
    threading.Thread(target=old.close, daemon=True).start()


@contextmanager
def read():
    """For looking things up. Every statement is one trip to the database, with none spent on opening and closing a transaction."""
    p = pool()
    try:
        with p.connection() as c:
            yield c
    except OperationalError as e:
        if cut_off(e):
            renew(p)
        raise


def again(f):
    """Run a lookup, and once more if the line had been closed. Only for lookups: a change might be made twice."""
    try:
        return f()
    except OperationalError as e:
        if not cut_off(e):
            raise
        return f()


@contextmanager
def tx():
    """For changes: all of them are saved, or none."""
    for last in (False, True):
        p = pool()
        with p.connection() as c:
            work = c.transaction()
            try:
                work.__enter__()
            except OperationalError as e:
                renew(p)   # nothing has been asked for yet, so it is safe to start again
                if last or not cut_off(e):
                    raise
                continue
            with work_done(work):
                yield c
            return


@contextmanager
def work_done(work):
    try:
        yield
    except BaseException as e:
        if not work.__exit__(type(e), e, e.__traceback__):
            raise
    else:
        work.__exit__(None, None, None)


def next_version(c):
    # one writer at a time, so a lower version number can never commit after a higher one
    return c.execute("""with mine as materialized (select pg_advisory_xact_lock(424242))
                        select nextval('cbci.change_seq') v from mine""").fetchone()["v"]
