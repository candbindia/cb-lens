import atexit
import os
from contextlib import contextmanager
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

URL = os.environ.get("DATABASE_URL", "")
_pool = None


def pool():
    global _pool
    if _pool is None:
        if not URL:
            raise RuntimeError("DATABASE_URL is not set")
        # prepare_threshold=None keeps Supabase's connection pooler happy
        # an online database closes quiet connections; each one is checked before use, so nobody meets a dead one
        _pool = ConnectionPool(URL, min_size=1, max_size=8, open=True, check=ConnectionPool.check_connection,
                               kwargs={"row_factory": dict_row, "prepare_threshold": None})
        atexit.register(_pool.close)
    return _pool


@contextmanager
def tx():
    with pool().connection() as c:
        with c.transaction():
            yield c


def next_version(c):
    # one writer at a time, so a lower version number can never commit after a higher one
    c.execute("select pg_advisory_xact_lock(424242)")
    return c.execute("select nextval('cbci.change_seq') v").fetchone()["v"]
