#!/usr/bin/env python3
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path


TOTAL = 100

CATEGORY_MAP = {
    1: "时政新闻",
    2: "经济新闻",
    3: "社会新闻",
    4: "文化新闻",
    5: "体育新闻",
    6: "科技新闻",
    7: "国际新闻",
}

TOPICS = [
    "城市治理数字化",
    "新能源产业升级",
    "民生服务优化",
    "教育资源协同",
    "医疗服务提质",
    "人工智能应用",
    "体育赛事筹备",
    "文旅消费增长",
    "跨境合作项目",
    "绿色低碳转型",
]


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


def sql_escape(value: str):
    return value.replace("\\", "\\\\").replace("'", "\\'")


def make_rows():
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    rows = []
    for i in range(1, TOTAL + 1):
        category_id = ((i - 1) % 7) + 1
        topic = TOPICS[(i - 1) % len(TOPICS)]
        category_name = CATEGORY_MAP[category_id]
        title = f"{category_name}：{topic}进展通报（第{i}期）"
        summary = f"围绕“{topic}”的阶段性工作持续推进，相关部门发布第{i}期进展信息。"
        content = (
            f"{topic}相关工作在本阶段取得积极进展，统筹推进项目落地、流程优化与服务提升。"
            f"各执行单位围绕目标任务细化分工，形成闭环管理机制，确保重点事项按计划推进。"
            f"下一步将继续强化资源协同与风险预警，提升整体执行效率与公众获得感。"
        )
        cover_url = f"https://picsum.photos/seed/news{i}/800/450"
        source = "系统生成新闻库"
        publish_time = (now - timedelta(hours=i * 3)).strftime("%Y-%m-%d %H:%M:%S")
        view_count = 500 + i * 37
        recommend_score = min(100, 45 + i // 2)
        status = 1
        rows.append(
            {
                "title": title,
                "summary": summary,
                "content": content,
                "cover_url": cover_url,
                "source": source,
                "category_id": category_id,
                "publish_time": publish_time,
                "view_count": view_count,
                "recommend_score": recommend_score,
                "status": status,
            }
        )
    return rows


def build_sql(rows):
    values = []
    for row in rows:
        values.append(
            "("
            + f"'{sql_escape(row['title'])}', "
            + f"'{sql_escape(row['summary'])}', "
            + f"'{sql_escape(row['content'])}', "
            + f"'{sql_escape(row['cover_url'])}', "
            + f"'{sql_escape(row['source'])}', "
            + f"{row['category_id']}, "
            + f"'{row['publish_time']}', "
            + f"{row['view_count']}, "
            + f"{row['recommend_score']}, "
            + f"{row['status']}"
            + ")"
        )
    return (
        "SET NAMES utf8mb4;\n"
        "INSERT INTO news_article "
        "(title, summary, content, cover_url, source, category_id, publish_time, view_count, recommend_score, status)\n"
        "VALUES\n"
        + ",\n".join(values)
        + ";\n"
        "SELECT COUNT(1) AS seeded_count FROM news_article WHERE source = '系统生成新闻库';\n"
    )


def run_mysql(db_cfg, sql_text: str):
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
        sql_text,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "mysql 执行失败")
    return proc.stdout.strip()


def main():
    root = Path(__file__).resolve().parents[1]
    yml_path = root / "src" / "main" / "resources" / "application.yml"
    db_cfg = parse_db_config(yml_path)
    rows = make_rows()
    sql_text = build_sql(rows)
    out_sql = root / "sql" / "seed_news_article_100.sql"
    out_sql.write_text(sql_text, encoding="utf-8")
    output = run_mysql(db_cfg, sql_text)
    print("已生成并写入 100 条新闻数据。")
    print(f"SQL 文件: {out_sql}")
    if output:
        print(f"当前 source='系统生成新闻库' 的总记录数: {output.splitlines()[-1]}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
