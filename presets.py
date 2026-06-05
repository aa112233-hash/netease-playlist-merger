#!/usr/bin/env python3
"""网易云音乐歌单预设管理器

来源类型:
    daily_recommend  每日推荐 (API接口)
    playlist         歌单 (按ID)
    djradio          播客 (按ID)

用法:
    python presets.py list                              列出所有方案
    python presets.py show <name>                       查看方案详情
    python presets.py create <name>                      创建空方案
    python presets.py delete <name>                     删除方案
    python presets.py add-source <name> <type> [id]      向方案追加来源
    python presets.py remove-source <name> <index>       按序号移除来源
    python presets.py reorder <name> <i1> <i2> ...      重排来源顺序
"""

import json
import os
import sys
from datetime import datetime

PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")

SOURCE_LABELS = {
    "daily_recommend": "每日推荐",
    "playlist": "歌单",
    "djradio": "播客电台",
    "djprogram": "播客单集",
}


def load():
    if not os.path.exists(PRESETS_FILE):
        return {}
    with open(PRESETS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save(data):
    with open(PRESETS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fmt_source(src, idx=None):
    t = src.get("type", "unknown")
    sid = src.get("id", "")
    label = SOURCE_LABELS.get(t, t)
    prefix = f"{idx}. " if idx is not None else ""
    if sid:
        return f"{prefix}{label} (ID:{sid})"
    return f"{prefix}{label}"


def cmd_list():
    presets = load()
    if not presets:
        print("暂无预设方案")
        return
    print(f"共 {len(presets)} 个方案:\n")
    for name, info in presets.items():
        sources = info.get("sources", [])
        desc = info.get("description", "")
        created = info.get("created_at", "未知")
        extra = f" — {desc}" if desc else ""
        print(f"  {name} ({len(sources)} 个来源){extra}")
        print(f"    创建于: {created}")
        for i, src in enumerate(sources, 1):
            print(f"    {i}. {fmt_source(src)}")
        print()


def cmd_show(name):
    presets = load()
    if name not in presets:
        print(f"方案 '{name}' 不存在")
        return
    info = presets[name]
    print(f"方案: {name}")
    print(f"创建于: {info.get('created_at', '未知')}")
    if info.get("updated_at"):
        print(f"更新于: {info['updated_at']}")
    if info.get("description"):
        print(f"描述: {info['description']}")
    sources = info.get("sources", [])
    print(f"来源数量: {len(sources)}")
    for i, src in enumerate(sources, 1):
        print(f"  {i}. {fmt_source(src)}")


def cmd_create(name):
    presets = load()
    if name in presets:
        print(f"方案 '{name}' 已存在")
        return
    presets[name] = {
        "sources": [],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "description": "",
    }
    save(presets)
    print(f"方案 '{name}' 已创建（空）")


def cmd_delete(name):
    presets = load()
    if name not in presets:
        print(f"方案 '{name}' 不存在")
        return
    del presets[name]
    save(presets)
    print(f"方案 '{name}' 已删除")


def cmd_add_source(name, stype, sid=None):
    presets = load()
    if name not in presets:
        print(f"方案 '{name}' 不存在")
        return
    if stype not in SOURCE_LABELS:
        print(f"未知来源类型: {stype}，支持: {', '.join(SOURCE_LABELS.keys())}")
        return
    src = {"type": stype}
    if sid:
        src["id"] = sid
    presets[name]["sources"].append(src)
    presets[name]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    save(presets)
    print(f"已向方案 '{name}' 追加: {fmt_source(src)}")


def cmd_remove_source(name, index):
    presets = load()
    if name not in presets:
        print(f"方案 '{name}' 不存在")
        return
    sources = presets[name]["sources"]
    idx = int(index) - 1
    if idx < 0 or idx >= len(sources):
        print(f"序号 {index} 超出范围 (1-{len(sources)})")
        return
    removed = sources.pop(idx)
    presets[name]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    save(presets)
    print(f"已从方案 '{name}' 移除: {fmt_source(removed)}")


def cmd_reorder(name, indices):
    presets = load()
    if name not in presets:
        print(f"方案 '{name}' 不存在")
        return
    sources = presets[name]["sources"]
    new_indices = [int(i) - 1 for i in indices]
    if sorted(new_indices) != list(range(len(sources))):
        print(f"需要 {len(sources)} 个序号 (1-{len(sources)}) 各出现一次")
        return
    presets[name]["sources"] = [sources[i] for i in new_indices]
    presets[name]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    save(presets)
    print(f"方案 '{name}' 顺序已更新:")
    for i, src in enumerate(presets[name]["sources"], 1):
        print(f"  {i}. {fmt_source(src)}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1]
    args = sys.argv[2:]

    if cmd == "list":
        cmd_list()
    elif cmd == "show":
        if not args:
            print("用法: python presets.py show <name>")
            return
        cmd_show(args[0])
    elif cmd == "create":
        if not args:
            print("用法: python presets.py create <name>")
            return
        cmd_create(args[0])
    elif cmd == "delete":
        if not args:
            print("用法: python presets.py delete <name>")
            return
        cmd_delete(args[0])
    elif cmd == "add-source":
        if len(args) < 2:
            print("用法: python presets.py add-source <name> <type> [id]")
            return
        cmd_add_source(args[0], args[1], args[2] if len(args) > 2 else None)
    elif cmd == "remove-source":
        if len(args) < 2:
            print("用法: python presets.py remove-source <name> <index>")
            return
        cmd_remove_source(args[0], args[1])
    elif cmd == "reorder":
        if len(args) < 2:
            print("用法: python presets.py reorder <name> <i1> <i2> ...")
            return
        cmd_reorder(args[0], args)
    else:
        print(f"未知命令: {cmd}")
        print(__doc__)


if __name__ == "__main__":
    main()
