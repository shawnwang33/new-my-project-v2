#!/usr/bin/env python3
import re
import subprocess
import sys
from pathlib import Path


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


def main():
    root = Path(__file__).resolve().parents[1]
    db_cfg = parse_db_config(root / "src" / "main" / "resources" / "application.yml")
    sql = (
        "SET @has_like := (SELECT COUNT(1) FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name='news_article' AND column_name='like_count');"
        "SET @sql_like := IF(@has_like=1, 'ALTER TABLE news_article DROP COLUMN like_count', 'SELECT 1');"
        "PREPARE s1 FROM @sql_like; EXECUTE s1; DEALLOCATE PREPARE s1;"
        "SET @has_fav := (SELECT COUNT(1) FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name='news_article' AND column_name='favorite_count');"
        "SET @sql_fav := IF(@has_fav=1, 'ALTER TABLE news_article DROP COLUMN favorite_count', 'SELECT 1');"
        "PREPARE s2 FROM @sql_fav; EXECUTE s2; DEALLOCATE PREPARE s2;"
        "SELECT COLUMN_NAME FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name='news_article' "
        "AND COLUMN_NAME IN ('like_count','favorite_count');"
    )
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
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "执行失败")
    if proc.stdout.strip():
        raise RuntimeError(f"仍存在字段: {proc.stdout.strip()}")
    print("已删除 like_count 和 favorite_count 字段。")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
