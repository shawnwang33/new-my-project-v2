#!/usr/bin/env python3
import re
import subprocess
from pathlib import Path


def db_cfg():
    yml = Path(__file__).resolve().parents[1] / "src" / "main" / "resources" / "application.yml"
    text = yml.read_text(encoding="utf-8")
    host, port, db = re.search(r"url:\s*jdbc:mysql://([^:/]+):(\d+)/([^\s]+)", text).groups()
    user = re.search(r"username:\s*([^\s]+)", text).group(1)
    pwd = re.search(r"password:\s*([^\s]+)", text).group(1)
    return host, port, db, user, pwd


def run(sql: str):
    host, port, db, user, pwd = db_cfg()
    cmd = [
        "mysql",
        "--default-character-set=utf8mb4",
        f"-h{host}",
        f"-P{port}",
        f"-u{user}",
        f"-p{pwd}",
        db,
        "-N",
        "-e",
        sql,
    ]
    p = subprocess.run(cmd, capture_output=True, text=False)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", errors="ignore"))
    return p.stdout.decode("utf-8", errors="ignore").strip()


if __name__ == "__main__":
    run(
        "UPDATE news_article a JOIN (SELECT id FROM news_article ORDER BY id DESC LIMIT 100) t "
        "ON a.id=t.id SET a.view_count=0;"
    )
    ok = run(
        "SELECT COUNT(1) FROM news_article a JOIN (SELECT id FROM news_article ORDER BY id DESC LIMIT 100) t "
        "ON a.id=t.id WHERE a.view_count=0;"
    )
    print(ok)
