"""Versioned schema changes. Each runs once; add new ones at the end.

Every step is safe on a database that was created by hand from database2.sql.
"""
import re

import mysql.connector

from .db import connection_settings, sqlite_connection

TABLE_OPTIONS = "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"


def _base_tables(cursor):
    cursor.execute(
        f"""CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            phone VARCHAR(15) NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) {TABLE_OPTIONS}"""
    )
    cursor.execute(
        f"""CREATE TABLE IF NOT EXISTS emergency_contacts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            contact_name VARCHAR(100) NOT NULL,
            phone VARCHAR(15) NOT NULL,
            relationship VARCHAR(50),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) {TABLE_OPTIONS}"""
    )
    cursor.execute(
        f"""CREATE TABLE IF NOT EXISTS sos_alerts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            latitude DECIMAL(10,7) NOT NULL,
            longitude DECIMAL(10,7) NOT NULL,
            accuracy FLOAT,
            status VARCHAR(30) DEFAULT 'Recorded',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) {TABLE_OPTIONS}"""
    )
    cursor.execute(
        f"""CREATE TABLE IF NOT EXISTS safety_tips (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(150) NOT NULL,
            description TEXT NOT NULL
        ) {TABLE_OPTIONS}"""
    )


def _exists(cursor, source, column, table, value):
    cursor.execute(
        f"SELECT 1 FROM information_schema.{source} WHERE table_schema = DATABASE() "
        f"AND table_name = %s AND {column} = %s LIMIT 1",
        (table, value),
    )
    return bool(cursor.fetchall())


def _sos_accuracy_and_indexes(cursor):
    if not _exists(cursor, "columns", "column_name", "sos_alerts", "accuracy"):
        cursor.execute("ALTER TABLE sos_alerts ADD COLUMN accuracy FLOAT AFTER longitude")
    for name, columns in (("idx_sos_user_time", "user_id, created_at"), ("idx_sos_time", "created_at")):
        if not _exists(cursor, "statistics", "index_name", "sos_alerts", name):
            cursor.execute(f"CREATE INDEX {name} ON sos_alerts ({columns})")


def _password_resets(cursor):
    cursor.execute(
        f"""CREATE TABLE IF NOT EXISTS password_resets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token_hash CHAR(64) NOT NULL UNIQUE,
            expires_at DATETIME NOT NULL,
            used_at DATETIME NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) {TABLE_OPTIONS}"""
    )


MIGRATIONS = (
    (1, _base_tables),
    (2, _sos_accuracy_and_indexes),
    (3, _password_resets),
)


_ID = "id INTEGER PRIMARY KEY AUTOINCREMENT"
_OWNER = "user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE"

# Keep the version numbers in step with MIGRATIONS above.
SQLITE_MIGRATIONS = (
    (1, (
        f"""CREATE TABLE IF NOT EXISTS users (
            {_ID},
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            phone VARCHAR(15) NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(20) DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        f"""CREATE TABLE IF NOT EXISTS emergency_contacts (
            {_ID},
            {_OWNER},
            contact_name VARCHAR(100) NOT NULL,
            phone VARCHAR(15) NOT NULL,
            relationship VARCHAR(50)
        )""",
        f"""CREATE TABLE IF NOT EXISTS sos_alerts (
            {_ID},
            {_OWNER},
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            accuracy REAL,
            status VARCHAR(30) DEFAULT 'Recorded',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        f"""CREATE TABLE IF NOT EXISTS safety_tips (
            {_ID},
            title VARCHAR(150) NOT NULL,
            description TEXT NOT NULL
        )""",
    )),
    (2, (
        "CREATE INDEX IF NOT EXISTS idx_sos_user_time ON sos_alerts (user_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_sos_time ON sos_alerts (created_at)",
        "CREATE INDEX IF NOT EXISTS idx_contacts_user ON emergency_contacts (user_id)",
    )),
    (3, (
        f"""CREATE TABLE IF NOT EXISTS password_resets (
            {_ID},
            {_OWNER},
            token_hash CHAR(64) NOT NULL UNIQUE,
            expires_at DATETIME NOT NULL,
            used_at DATETIME NULL
        )""",
    )),
)


def _migrate_sqlite(config):
    conn = sqlite_connection(config)
    try:
        # Lets pages be read while another request is writing.
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INTEGER PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        )
        done = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
        applied = []
        for version, statements in SQLITE_MIGRATIONS:
            if version not in done:
                for statement in statements:
                    conn.execute(statement)
                conn.execute("INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)", (version,))
                conn.commit()
                applied.append(version)
        return applied
    finally:
        conn.close()


def migrate(config):
    """Create the database if needed and apply pending migrations. Returns their numbers."""
    if config["DB_ENGINE"] == "sqlite":
        return _migrate_sqlite(config)
    name = config["DB_NAME"]
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError("DB_NAME may contain only letters, numbers and underscores.")

    conn = mysql.connector.connect(**connection_settings(config, with_database=False))
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", (name,))
        if not cursor.fetchall():
            cursor.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")
        cursor.execute(f"USE `{name}`")
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version INT PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        )
        cursor.execute("SELECT version FROM schema_migrations")
        done = {row[0] for row in cursor.fetchall()}
        applied = []
        for version, step in MIGRATIONS:
            if version not in done:
                step(cursor)
                cursor.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
                conn.commit()
                applied.append(version)
        return applied
    finally:
        conn.close()
