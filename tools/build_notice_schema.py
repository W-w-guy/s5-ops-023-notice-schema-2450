# -*- coding: utf-8 -*-
"""按 config/ops/notice_templates.yaml 生成 schemas/ops/notice_copy.v1.json。

用法：
    python tools/build_notice_schema.py            # 生成并写盘
    python tools/build_notice_schema.py --check    # 只比对，不一致则退出码 2（CI 用）
"""
import argparse
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pkg"))
import engine as E  # noqa: E402


def render(cfg):
    return json.dumps(E.build_schema(cfg), ensure_ascii=False, indent=2) + "\n"


def main():
    ap = argparse.ArgumentParser(prog="build_notice_schema")
    ap.add_argument("--check", action="store_true", help="只比对不写盘；不一致退出码 2")
    a = ap.parse_args()

    yaml_path = os.path.join(ROOT, E.YAML_REL)
    out_path = os.path.join(ROOT, E.SCHEMA_REL)

    cfg, how = E.parse_yaml(yaml_path)
    body = render(cfg)
    print("YAML %s（%s）" % (E.YAML_REL, how))

    if a.check:
        if not os.path.exists(out_path):
            print("[FAIL] 缺少生成产物 %s —— 先跑 python tools/build_notice_schema.py" % E.SCHEMA_REL)
            return 2
        disk = io.open(out_path, encoding="utf-8", newline="").read()
        if disk != body:
            print("[FAIL] %s 与 %s 不一致 —— 有人手改过 Schema 或改了 yaml 没重新生成" % (E.SCHEMA_REL, E.YAML_REL))
            # 给出第一处差异，便于定位
            dl, bl = disk.split("\n"), body.split("\n")
            for i in range(max(len(dl), len(bl))):
                x = dl[i] if i < len(dl) else "<缺行>"
                y = bl[i] if i < len(bl) else "<缺行>"
                if x != y:
                    print("  第 %d 行：盘上 %r / 应为 %r" % (i + 1, x[:80], y[:80]))
                    break
            return 2
        print("[OK] %s 与 yaml 一致（%d 字节）" % (E.SCHEMA_REL, len(body.encode("utf-8"))))
        return 0

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with io.open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    sch = E.build_schema(cfg)
    print("WROTE %s %d bytes" % (E.SCHEMA_REL, os.path.getsize(out_path)))
    print("notice_type %d 种 / allOf 绑定 %d 条 / 字段合计 %d 个"
          % (len(sch["properties"]["notice_type"]["enum"]), len(sch["allOf"]),
             sum(len(t["fields"]) for t in cfg["notice_types"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
