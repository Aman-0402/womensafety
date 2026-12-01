"""Database access for SQLite and MySQL.

Queries use %s placeholders and UTC_TIMESTAMP() on both engines.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import mysql.connector
from flask import current_app
from mysql.connector import pooling

ENGINES = ("sqlite", "mysql")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# Catch these instead of a driver's own exception classes.
DatabaseError = (sqlite3.Error, mysql.connector.Error)
IntegrityError = (sqlite3.IntegrityError, mysql.connector.IntegrityError)


def _parse_time(value):
    return datetime.fromisoformat(value.decode())


sqlite3.register_converter("TIMESTAMP", _parse_time)
sqlite3.register_converter("DATETIME", _parse_time)


def utc_now():
    return datetime.now(timezone.utc).strftime(TIME_FORMAT)


def init_app(app):
    app.extensions["db_pool"] = None


def connection_settings(config, with_database=True):
    """MySQL connection arguments."""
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


def sqlite_connection(config):
    path = Path(config["SQLITE_PATH"])
    path.parent.mkdir(parents=True, exist_ok=True)
    # timeout: wait this many seconds for another writer to finish.
    conn = sqlite3.connect(path, timeout=10, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = lambda cursor, row: {
        column[0]: value for column, value in zip(cursor.description, row)
    }
    conn.create_function("UTC_TIMESTAMP", 0, utc_now)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class _SQLiteCursor:
    """Makes a sqlite3 cursor accept the same SQL as the MySQL one."""

    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=()):
        self._cursor.execute(sql.replace("%s", "?"), params)

    def __getattr__(self, name):
        return getattr(self._cursor, name)


def _pool():
    pool = current_app.extensions["db_pool"]
    if pool is None:
        pool = pooling.MySQLConnectionPool(
            pool_size=current_app.config["DB_POOL_SIZE"],
            **connection_settings(current_app.config),
        )
        current_app.extensions["db_pool"] = pool
    return pool


def _open():
    if current_app.config["DB_ENGINE"] == "sqlite":
        conn = sqlite_connection(current_app.config)
        return conn, _SQLiteCursor(conn.cursor())
    conn = _pool().get_connection()
    try:
        cursor = conn.cursor(dictionary=True, buffered=True)
        # Timestamps are stored and read in UTC; the browser shows local time.
        cursor.execute("SET time_zone = '+00:00'")
    except Exception:
        conn.close()
        raise
    return conn, cursor


@contextmanager
def transaction():
    """Yield a dictionary cursor. Commits on success and rolls back on any error."""
    conn, cursor = _open()
    try:
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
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
