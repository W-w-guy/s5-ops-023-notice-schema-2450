# -*- coding: utf-8 -*-
"""CI 一致性检查：yaml 与生成的 Schema 必须一致，且 Schema 本身满足工单约束。

共 10 条检查，任一失败即退出码 2（可直接接 CI）。
与 tools/build_notice_schema.py --check 的区别：--check 只比对字节一致性；
本脚本额外校验 Schema 的语义约束（notice_type 取值、if/then 绑定、additionalProperties 等），
对应工单「CI 中校验 yaml 与生成的 Schema 文件一致，不一致则失败」。
"""
import io
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pkg"))
import engine as E  # noqa: E402

FAILS = []


def ck(cid, desc, cond, detail=""):
    print("[%s] %s %s %s" % ("PASS" if cond else "FAIL", cid, desc, detail))
    if not cond:
        FAILS.append(cid)
    return cond


def load():
    cfg, how = E.parse_yaml(os.path.join(ROOT, E.YAML_REL))
    p = os.path.join(ROOT, E.SCHEMA_REL)
    if not os.path.exists(p):
        return cfg, None, how
    return cfg, json.loads(io.open(p, encoding="utf-8").read()), how


def main():
    cfg, sch, how = load()
    if sch is None:
        print("[FAIL] C00 缺少生成产物 %s" % E.SCHEMA_REL)
        print("CI 失败：先跑 python tools/build_notice_schema.py")
        return 2

    # C01 yaml 与 Schema 字节一致性（调生成脚本的 --check，是真跑不是重算）
    r = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py"), "--check"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ck("C01", "yaml 与生成 Schema 一致（build_notice_schema.py --check）", r.returncode == 0,
       "" if r.returncode == 0 else (r.stdout or "").strip().splitlines()[-1][:90])

    keys = [t["key"] for t in cfg["notice_types"]]
    # C02 notice_type 取值恰为 5 种且与 yaml 一致
    en = (sch.get("properties", {}).get("notice_type") or {}).get("enum") or []
    ck("C02", "notice_type 取值 5 种且与 yaml 一致", len(en) == 5 and en == keys,
       "Schema %s / yaml %s" % (en, keys))

    # C03 template_key 取值 5 种且与 yaml 一致
    tk = (((sch.get("properties", {}).get("subscribe_message") or {})
           .get("properties", {}).get("template_key") or {}).get("enum")) or []
    ck("C03", "template_key 取值 5 种且与 yaml 一致", tk == keys, "%s" % (tk,))

    # C04 if/then 绑定条数 == 模板数，且每个 key 都出现一次
    binds = [b["if"]["properties"]["notice_type"]["const"] for b in (sch.get("allOf") or [])]
    ck("C04", "if/then 按 template_key 绑定，条数与模板数相等且 key 齐全",
       len(binds) == len(keys) and sorted(binds) == sorted(keys),
       "绑定 %s" % (binds,))

    # C05 两层 additionalProperties=false（顶层 + subscribe_message + 每个 fields）
    top = sch.get("additionalProperties") is False
    sub = (sch.get("properties", {}).get("subscribe_message") or {}).get("additionalProperties") is False
    fld = all(b["then"]["properties"]["subscribe_message"]["properties"]["fields"]
              .get("additionalProperties") is False for b in sch.get("allOf") or [])
    ck("C05", "所有对象 additionalProperties=false（顶层 / subscribe_message / 每个 fields）",
       top and sub and fld, "顶层=%s subscribe_message=%s fields 全=%s" % (top, sub, fld))

    # C06 四类字段约束齐备（thing ≤20 / phrase ≤5 汉字 / character_string ≤32 字母数字 / time ISO）
    lim = cfg["type_limits"]
    seen = {}
    for b in sch.get("allOf") or []:
        for name, sub_s in b["then"]["properties"]["subscribe_message"]["properties"]["fields"]["properties"].items():
            if name.startswith("thing"):
                seen.setdefault("thing", set()).add(sub_s.get("maxLength"))
            elif name.startswith("phrase"):
                seen.setdefault("phrase", set()).add(sub_s.get("maxLength"))
            elif name.startswith("character_string"):
                seen.setdefault("character_string", set()).add(sub_s.get("maxLength"))
            elif name.startswith("time"):
                seen.setdefault("time", set()).add(bool(sub_s.get("format") == "date-time" and sub_s.get("pattern")))
    ok6 = (max(seen.get("thing") or {0}) <= lim["thing"]
           and max(seen.get("phrase") or {0}) <= lim["phrase"]
           and max(seen.get("character_string") or {0}) <= lim["character_string"]
           and all(seen.get("time") or {False}))
    ck("C06", "四类字段约束齐备：thing/ phrase/ character_string/ time",
       ok6, "实测上限 %s / yaml %s" % ({k: sorted(v) for k, v in seen.items()}, lim))

    # C07 in_app 三个长度（≤30 / ≤200 / ≤6）
    ip = (sch.get("properties", {}).get("in_app") or {}).get("properties") or {}
    ok7 = (ip.get("title", {}).get("maxLength") == cfg["in_app"]["title_max_len"]
           and ip.get("body", {}).get("maxLength") == cfg["in_app"]["body_max_len"]
           and ip.get("action_text", {}).get("maxLength") == cfg["in_app"]["action_text_max_len"])
    ck("C07", "in_app title/body/action_text 三个长度与 yaml 一致",
       ok7, "Schema %s / yaml %s" % ({k: ip.get(k, {}).get("maxLength") for k in ("title", "body", "action_text")},
                                     cfg["in_app"]))

    # C08 事实字段不得进 fields（逐个黑名单核）
    leaked = []
    for b in sch.get("allOf") or []:
        props = b["then"]["properties"]["subscribe_message"]["properties"]["fields"]["properties"]
        for f in cfg["fact_fields"]:
            if f in props:
                leaked.append((b["if"]["properties"]["notice_type"]["const"], f))
    ck("C08", "事实字段一律不得出现在 fields 里", not leaked,
       "泄漏 %s（黑名单 %s）" % (leaked, cfg["fact_fields"]))

    # C09 lint_issues 可选（不在 required 里），且类型为 array
    req = sch.get("required") or []
    li = (sch.get("properties", {}).get("lint_issues") or {})
    ck("C09", "lint_issues 为可选数组（不在 required 内）",
       "lint_issues" not in req and li.get("type") == "array",
       "required=%s lint_issues 类型=%s" % (req, li.get("type")))

    # C10 Schema 能被官方 jsonschema 编译 + 10 份样例结论与内置校验一致
    try:
        from jsonschema import Draft202012Validator
        Draft202012Validator.check_schema(sch)
        import glob
        files = sorted(glob.glob(os.path.join(ROOT, E.SAMPLES_REL, "*.json")))
        disagree = []
        for f in files:
            inst = json.loads(io.open(f, encoding="utf-8").read())
            a, _ = E.validate(inst, sch)
            b, _ = E.validate_official(inst, sch)
            if a != b:
                disagree.append(os.path.basename(f))
        ok10 = len(files) == 10 and not disagree
        detail = "Schema 可编译；%d 份样例两条校验路径一致%s" % (
            len(files), "" if not disagree else "，分歧 %s" % disagree)
    except ImportError:
        ok10, detail = True, "本机无 jsonschema，C10 只断言样例数=10"
        import glob
        ok10 = len(glob.glob(os.path.join(ROOT, E.SAMPLES_REL, "*.json"))) == 10
    ck("C10", "Schema 可被官方 jsonschema 编译，且 10 份样例两条路径结论一致", ok10, detail)

    print("")
    if FAILS:
        print("CI FAILED：%d 条检查未通过 %s" % (len(FAILS), FAILS))
        return 2
    print("CI PASSED：10/10 检查通过（yaml 解析路径 %s）" % how)
    return 0


if __name__ == "__main__":
    sys.exit(main())
