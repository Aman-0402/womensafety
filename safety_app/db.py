"""Pooled MySQL access."""
from contextlib import contextmanager

from flask import current_app
from mysql.connector import pooling


def init_app(app):
    app.extensions["db_pool"] = None


def connection_settings(config, with_database=True):
    settings = {
        "host": config["DB_HOST"],
        "port": config["DB_PORT"],
        "user": config["DB_USER"],
        "password": config["DB_PASSWORD"],
        "charset": "utf8mb4",
        "connection_timeout": 5,
        "read_timeout": 15,
        "write_timeout": 15,
    }
    if with_database:
        settings["database"] = config["DB_NAME"]
    return settings


def _pool():
    pool = current_app.extensions["db_pool"]
    if pool is None:
        pool = pooling.MySQLConnectionPool(
            pool_size=current_app.config["DB_POOL_SIZE"],
            **connection_settings(current_app.config),
        )
        current_app.extensions["db_pool"] = pool
    return pool


@contextmanager
def transaction():
    """Yield a dictionary cursor. Commits on success and rolls back on any error."""
    conn = _pool().get_connection()
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True, buffered=True)
        # Timestamps are stored and read in UTC; the browser shows local time.
        cursor.execute("SET time_zone = '+00:00'")
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        conn.close()


def query_one(sql, params=()):
    with transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


def query_all(sql, params=()):
    with transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def execute(sql, params=()):
    """Run one write and return the number of affected rows."""
    with transaction() as cursor:
        cursor.execute(sql, params)
        return cursor.rowcount
