import sqlite3
from contextlib import closing
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "scores.db"


def _run(sql, args=()):
    with closing(sqlite3.connect(PATH)) as con, con:
        return con.execute(sql, args).fetchall()


def init():
    _run("CREATE TABLE IF NOT EXISTS scores("
         "guild INTEGER, user INTEGER, points INTEGER, PRIMARY KEY(guild, user))")


def add_point(guild, user):
    _run("INSERT INTO scores VALUES(?,?,1) "
         "ON CONFLICT(guild, user) DO UPDATE SET points = points + 1", (guild, user))


def points(guild, user):
    rows = _run("SELECT points FROM scores WHERE guild=? AND user=?", (guild, user))
    return rows[0][0] if rows else 0


def top(guild, limit=10):
    return _run("SELECT user, points FROM scores WHERE guild=? "
                "ORDER BY points DESC LIMIT ?", (guild, limit))
