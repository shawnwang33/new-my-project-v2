#!/usr/bin/env python3
import re
import subprocess
import sys
from pathlib import Path


START_ID = 1013
END_ID = 1112


def parse_db_config(yml_path: Path):
    text = yml_path.read_text(encoding="utf-8")
    url_m = re.search(r"url:\s*jdbc:mysql://([^:/]+):(\d+)/([^\s]+)", text)
    user_m = re.search(r"username:\s*([^\s]+)", text)
    pwd_m = re.search(r"password:\s*([^\s]+)", text)
    if not (url_m and user_m and pwd_m):
        raise RuntimeError("无法从 application.yml 解析数据库配置。")
    return {
        "host": url_m.group(1),
        "port": url_m.group(2),
        "db": url_m.group(3),
        "user": user_m.group(1),
        "password": pwd_m.group(1),
    }


def run_mysql(db_cfg, sql: str):
    cmd = [
        "mysql",
        "--default-character-set=utf8mb4",
        f"-h{db_cfg['host']}",
        f"-P{db_cfg['port']}",
        f"-u{db_cfg['user']}",
        f"-p{db_cfg['password']}",
        db_cfg["db"],
        "-N",
        "-e",
        sql,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=False)
    stdout = proc.stdout.decode("utf-8", errors="ignore")
    stderr = proc.stderr.decode("utf-8", errors="ignore")
    if proc.returncode != 0:
        raise RuntimeError(stderr.strip() or "mysql 执行失败")
    return stdout.strip()


def main():
    root = Path(__file__).resolve().parents[1]
    db_cfg = parse_db_config(root / "src" / "main" / "resources" / "application.yml")
    before = run_mysql(db_cfg, f"SELECT COUNT(1) FROM news_article WHERE id BETWEEN {START_ID} AND {END_ID};")
    run_mysql(db_cfg, f"DELETE FROM news_article WHERE id BETWEEN {START_ID} AND {END_ID};")
    after = run_mysql(db_cfg, f"SELECT COUNT(1) FROM news_article WHERE id BETWEEN {START_ID} AND {END_ID};")
    print(f"删除前数量: {before}")
    print(f"删除后数量: {after}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
