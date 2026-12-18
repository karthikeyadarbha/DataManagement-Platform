"""Database connection for the local spike only. Holds no secret.

Settings are read from environment variables, never from a file.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)  # keeps the password out of logs


def settings_from_env(env=None):
    if env is None:
        env = os.environ
    password = env.get("SPIKE_DB_PASSWORD")
    if not password:
        raise RuntimeError(
            "SPIKE_DB_PASSWORD is not set. Load prototype/spike/.env first."
        )
    return DbSettings(
        host=env.get("SPIKE_DB_HOST", "127.0.0.1"),
        port=int(env.get("SPIKE_DB_PORT", "5433")),
        name=env.get("SPIKE_DB_NAME", "spike"),
        user=env.get("SPIKE_DB_USER", "spike"),
        password=password,
    )


def connect(name=None):
    import psycopg

    settings = settings_from_env()
    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=name or settings.name,
        user=settings.user,
        password=settings.password,
    )


def reset_schema(conn):
    """Run sql/schema.sql. The caller commits."""
    sql = (Path(__file__).parent / "sql" / "schema.sql").read_text(encoding="utf-8")
    with conn.cursor() as cursor:
        cursor.execute(sql)
