"""Keep two distinct score snapshots per bound game account."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime


def snapshot(path, uid, rating, songs, mode):
    path.mkdir(exist_ok=True, parents=True)
    rows = {
        json.dumps([s["uid"], s["chart"]]): [
            s["name"],
            s["dif"],
            s["acc"],
            s["score"],
            s["ptt"],
            s["role"],
            s["pat"],
        ]
        for s in songs.values()
    }
    data = json.dumps([rating, rows], ensure_ascii=False, sort_keys=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with closing(sqlite3.connect(path / "scores.sqlite3")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS scores(uid TEXT PRIMARY KEY, stamp TEXT, current TEXT, prevstamp TEXT, previous TEXT)"
        )
        old = db.execute(
            "SELECT stamp,current,prevstamp,previous FROM scores WHERE uid=?", (uid,)
        ).fetchone()
        if old and old[1] == data:
            prevstamp, previous = old[2:]
        else:
            prevstamp, previous = old[:2] if old else (None, None)
            db.execute(
                "INSERT OR REPLACE INTO scores VALUES(?,?,?,?,?)",
                (uid, now, data, prevstamp, previous),
            )
    if mode == "档案":
        best = list(rows.values())
        lines = [
            f"Muse Dash · {now}",
            f"水平值 {rating:.3f}　收录 {len(best)} 张谱面",
            f"平均准确率 {sum(s[2] for s in best) / len(best):.2%}　满准 {sum(s[2] >= 1 for s in best)}",
        ]
        lines.extend(
            f"{i}. {s[0]} [{s[1]}] · {s[2]:.2%} · {s[4]:.3f}"
            for i, s in enumerate(best[:5], 1)
        )
        return "\n".join(lines)
    if not previous:
        return "已保存首次成绩。成绩变化后发送 md 对比 查看进步。"
    old_rating, prior = json.loads(previous)
    lines = [f"对比 {prevstamp} · 水平值 {rating:.3f} ({rating - old_rating:+.3f})"]
    for key, row in rows.items():
        before = prior.get(key)
        if before is None:
            delta = "新入榜"
        elif before[2:5] != row[2:5]:
            delta = f"准确率 {(row[2] - before[2]) * 100:+.2f} 个百分点 · 分数 {int(row[3]) - int(before[3]):+d}"
        else:
            continue
        lines.append(f"{row[0]} [{row[1]}] · {delta}")
    return "\n".join(lines[:13]) + (
        f"\n另有 {len(lines) - 13} 条变化" if len(lines) > 13 else ""
    )
