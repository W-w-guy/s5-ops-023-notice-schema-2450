# -*- coding: utf-8 -*-
"""4 条 AC 的断言器。每条都**真跑**一遍相关流程，不读注释、不读文档。

本单的 AC 全部是「行为类」要求（改了 yaml 会怎样、不一致会怎样、样例判得对不对），
所以断言不能只读文件存在，必须现场制造条件再观察结果：
  AC1 在临时副本里把 max_len 4→7，重新生成，看 Schema 里的 maxLength 是否跟着变；
  AC2 在临时副本里把 yaml 改坏，跑 --check，看退出码与失败输出；
  AC3 把 6 个事实字段逐个塞进 fields，看是否每个都被拒；
  AC4 逐份校验 10 份样例，看是否恰好 5 过 5 败。
所有临时操作都在 tempfile 里做，交付树 sha256 前后必须一致。
"""
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import engine as E
from kitlib import checks as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YAML = os.path.join(ROOT, E.YAML_REL.replace("/", os.sep))


def _load_cfg():
    return E.parse_yaml(YAML)[0]


def _load_schema():
    return json.loads(io.open(os.path.join(ROOT, E.SCHEMA_REL.replace("/", os.sep)),
                              encoding="utf-8").read())


def _fields_props(sch, key):
    """取某模板的 fields 子 Schema；找不到返回 {}（不许抛异常——
    M7 清空 allOf 时曾让断言器崩成 KeyError，那是「抓错人」不是干净失败）。"""
    for b in (sch.get("allOf") or []):
        if (b.get("if", {}).get("properties", {}).get("notice_type", {}).get("const") == key):
            return (b.get("then", {}).get("properties", {}).get("subscribe_message", {})
                    .get("properties", {}).get("fields", {}).get("properties", {})) or {}
    return {}


def _tmp_pkg():
    """把生成所需最小集复制到临时目录。"""
    tmp = tempfile.mkdtemp(prefix="ck_")
    for rel in (E.YAML_REL, "pkg/engine.py", "tools/build_notice_schema.py", E.SCHEMA_REL):
        s = os.path.join(ROOT, rel.replace("/", os.sep))
        d = os.path.join(tmp, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
    return tmp


def _sha_tree(root):
    out = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ("__pycache__", "report", ".pytest_cache",
                                              ".git", ".hypothesis")]
        for fn in fns:
            p = os.path.join(dp, fn)
            out[os.path.relpath(p, root).replace(os.sep, "/")] = \
                hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def main():
    cfg = _load_cfg()
    sch = _load_schema()

    # ═════ AC1：修改 yaml 中某字段 max_len 后重新生成，Schema 中对应 maxLength 随之改变 ═════
    _lp = _fields_props(sch, "lease_expire")
    base_ml = _lp.get("phrase3", {}).get("maxLength")
    tmp = _tmp_pkg()
    y = os.path.join(tmp, E.YAML_REL.replace("/", os.sep))
    txt = io.open(y, encoding="utf-8").read()
    io.open(y, "w", encoding="utf-8", newline="\n").write(txt.replace("max_len: 4", "max_len: 7"))
    r = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py")],
                       cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
    new_sch = json.loads(io.open(os.path.join(tmp, E.SCHEMA_REL.replace("/", os.sep)),
                                 encoding="utf-8").read())
    new_ml = _fields_props(new_sch, "lease_expire").get("phrase3", {}).get("maxLength")
    K.check("[AC1] 改 yaml 中某字段 max_len（4→7）重新生成后，Schema 对应 maxLength 随之改变",
            base_ml == 4 and new_ml == 7,
            "改动前 maxLength=%s（读交付树 Schema）｜ 改 yaml max_len: 4→7 后重新生成 maxLength=%s（须为 7）｜ 生成脚本退出码=%s"
            % (base_ml, new_ml, r.returncode))

    # 类型级上限同样要跟着变（不只字段级覆盖这一条路）
    tmp2 = _tmp_pkg()
    y2 = os.path.join(tmp2, E.YAML_REL.replace("/", os.sep))
    t2 = io.open(y2, encoding="utf-8").read()
    io.open(y2, "w", encoding="utf-8", newline="\n").write(t2.replace("thing: 20", "thing: 23"))
    subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py")],
                   cwd=tmp2, capture_output=True, text=True, encoding="utf-8", errors="replace")
    sch2 = json.loads(io.open(os.path.join(tmp2, E.SCHEMA_REL.replace("/", os.sep)),
                              encoding="utf-8").read())
    things = []
    for key in E.NOTICE_TYPES:
        for name, sub in _fields_props(sch2, key).items():
            if name.startswith("thing"):
                things.append((key, name, sub["maxLength"]))
    miss = [x for x in things if x[2] != 23]
    K.check("[AC1] 改 yaml 类型级上限 thing 20→23 后，全部 thing 字段的 maxLength 都跟着变",
            len(things) >= 5 and not miss,
            "共 %s 个 thing 字段，全部变为 23=%s（未变的：%s）"
            % (len(things), not miss, miss if miss else "无"))

    # 反证：只改 yaml 不重新生成 → --check 必须失败（证明「跟着变」不是碰巧）
    tmp3 = _tmp_pkg()
    y3 = os.path.join(tmp3, E.YAML_REL.replace("/", os.sep))
    t3 = io.open(y3, encoding="utf-8").read()
    io.open(y3, "w", encoding="utf-8", newline="\n").write(t3.replace("max_len: 4", "max_len: 9"))
    rc3 = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py"), "--check"],
                         cwd=tmp3, capture_output=True, text=True, encoding="utf-8",
                         errors="replace").returncode
    K.check("[AC1] 反证-只改 yaml 不重新生成时 --check 必须失败（否则「随之改变」无从证明）",
            rc3 == 2, "改 yaml 未重新生成 → --check 退出码=%d（须为 2）" % rc3)
    print("")

    # ═════ AC2：yaml 与 Schema 不一致时 CI 检查失败（附失败输出） ═════
    tmp4 = _tmp_pkg()
    y4 = os.path.join(tmp4, E.YAML_REL.replace("/", os.sep))
    t4 = io.open(y4, encoding="utf-8").read()
    io.open(y4, "w", encoding="utf-8", newline="\n").write(t4.replace("max_len: 4", "max_len: 11"))
    p4 = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py"), "--check"],
                        cwd=tmp4, capture_output=True, text=True, encoding="utf-8",
                        errors="replace")
    out4 = (p4.stdout or "") + (p4.stderr or "")
    K.check("[AC2] yaml 与 Schema 不一致时 CI 检查失败（退出码非 0）",
            p4.returncode == 2,
            "改坏 yaml 后 build_notice_schema.py --check 退出码=%d（须为 2）" % p4.returncode)
    K.check("[AC2] 失败输出明确指出不一致，并给出第一处差异行号与内容",
            ("不一致" in out4) and ("行" in out4),
            "失败输出原文：%s" % [l.strip()[:88] for l in out4.strip().splitlines() if l.strip()][-1])
    # 一致性成立时必须返回 0（否则「失败」不构成信号）
    p5 = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py"), "--check"],
                        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                        errors="replace")
    K.check("[AC2] 反证-一致时 --check 必须返回 0（证明非 0 才是有意义的失败信号）",
            p5.returncode == 0,
            "未改动的交付树 → --check 退出码=%d（须为 0）｜ 输出：%s"
            % (p5.returncode, (p5.stdout or "").strip().splitlines()[-1][:70]))
    # CI 十条检查全过（这才叫「CI 检查」而不只是一个脚本）
    p6 = subprocess.run([sys.executable, os.path.join("tools", "ci_check.py")],
                        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                        errors="replace")
    n_pass = len([l for l in (p6.stdout or "").splitlines() if l.startswith("[PASS]")])
    n_fail = len([l for l in (p6.stdout or "").splitlines() if l.startswith("[FAIL]")])
    K.check("[AC2] tools/ci_check.py 十条检查全部通过",
            p6.returncode == 0 and n_pass == 10 and n_fail == 0,
            "CI 退出码=%d ｜ PASS=%d FAIL=%d（须 10/0）" % (p6.returncode, n_pass, n_fail))
    print("")

    # ═════ AC3：fields 中出现事实字段（如活动时间）的样例校验失败 ═════
    # ★ 硬编码 6 个事实字段字面量（工单 yaml 里就这 6 个），不读 cfg 也不读 engine。
    #   为什么必须写死：若从 cfg["fact_fields"] 取，黑名单被清空时循环空转、
    #   hit=[] → bad3=[] → 断言恒真（I09 注入实测就是这样 MISSED 的）。
    FACT_LITERAL = ["activity_time", "contract_no", "ticket_no", "amount", "fee", "price"]
    hit = []
    for fact in FACT_LITERAL:
        inst = {
            "notice_type": "activity_remind",
            "subscribe_message": {"template_key": "activity_remind", "fields": {
                "thing1": "示例产业园区春季对接会",
                "time2": "2026-03-10T14:00:00+08:00",
                "phrase3": "请准时到场",
                fact: "2026-03-10T14:00:00+08:00",
            }},
            "in_app": {"title": "活动报名提醒", "body": "活动即将开始。", "action_text": "查看"},
        }
        ok, errs = E.validate(inst, sch)
        ok2, _ = E.validate_official(inst, sch)
        hit.append((fact, ok, ok2))
    bad3 = [x for x in hit if x[1] is not False or x[2] is not False]
    tested = [h[0] for h in hit]
    K.check("[AC3] 确实逐个测了全部 6 个事实字段（数量与名单双重核对，防循环空转）",
            len(hit) == 6 and tested == FACT_LITERAL,
            "实测测试了 %d 个字段 %s（须恰为 6 个、名单与字面量逐字相同）" % (len(hit), tested))
    K.check("[AC3] 6 个事实字段逐个塞进 fields，每个都必须校验失败（内置 + 官方两条路径）",
            len(hit) == 6 and not bad3,
            "逐个结果（字段,内置通过?,官方通过?）：%s ｜ 未拒的：%s"
            % ([(f, a, b) for f, a, b in hit], bad3 if bad3 else "无"))

    # 具体指名 AC 原文举的「活动时间」这一例，给出可读证据
    inst_at = {
        "notice_type": "activity_remind",
        "subscribe_message": {"template_key": "activity_remind", "fields": {
            "thing1": "示例产业园区春季对接会", "time2": "2026-03-10T14:00:00+08:00",
            "phrase3": "请准时到场", "activity_time": "2026-03-10T14:00:00+08:00"}},
        "in_app": {"title": "活动报名提醒", "body": "活动即将开始。", "action_text": "查看"},
    }
    ok_at, errs_at = E.validate(inst_at, sch)
    K.check("[AC3] 「活动时间」进 fields 的样例被拒，且错误信息点名该字段",
            ok_at is False and any("activity_time" in e for e in errs_at),
            "校验结果=%s ｜ 错误原文=%s" % (ok_at, errs_at[:2]))

    # 归因分离：同一份样例只删掉那个事实字段 → 必须通过（证明被拒原因是它，不是别的）
    inst_ok = json.loads(json.dumps(inst_at))
    inst_ok["subscribe_message"]["fields"].pop("activity_time")
    ok_clean, errs_clean = E.validate(inst_ok, sch)
    K.check("[AC3] 归因分离-同一份样例仅删掉该事实字段后必须通过",
            ok_clean is True,
            "删掉 activity_time 后校验结果=%s（须 True）｜ 残留错误=%s"
            % (ok_clean, errs_clean[:2]))
    print("")

    # ═════ AC4：10 份样例中合法 5 份通过、非法 5 份失败 ═════
    sdir = os.path.join(ROOT, E.SAMPLES_REL.replace("/", os.sep))
    files = sorted(os.path.basename(f) for f in glob.glob(os.path.join(sdir, "*.json")))
    valid = [f for f in files if f.startswith("valid_")]
    invalid = [f for f in files if f.startswith("invalid_")]
    K.check("[AC4] 样例共 10 份，合法 5 份、非法 5 份（数量与命名都对）",
            len(files) == 10 and len(valid) == 5 and len(invalid) == 5,
            "共 %d 份：合法 %d 非法 %d ｜ 清单 %s" % (len(files), len(valid), len(invalid), files))

    detail = []
    n_pass, n_fail, mismatch = 0, 0, []
    for f in files:
        inst = json.loads(io.open(os.path.join(sdir, f), encoding="utf-8").read())
        ok, _ = E.validate(inst, sch)
        ok2, _ = E.validate_official(inst, sch)
        want = f.startswith("valid_")
        if ok:
            n_pass += 1
        else:
            n_fail += 1
        if ok != want or ok2 != want:
            mismatch.append((f, want, ok, ok2))
        detail.append("%s=%s" % (f.split("_", 1)[0] + f[6:9], "过" if ok else "拒"))
    K.check("[AC4] 合法 5 份全部通过、非法 5 份全部失败（逐份核对，不是只数总数）",
            n_pass == 5 and n_fail == 5 and not mismatch,
            "实测 通过 %d 份 / 失败 %d 份 ｜ 不符预期的：%s"
            % (n_pass, n_fail, mismatch if mismatch else "无"))

    # 每种通知类型各 1 合法 1 非法（覆盖工单「每种通知类型各 1 份」）
    per_type = {}
    for f in files:
        inst = json.loads(io.open(os.path.join(sdir, f), encoding="utf-8").read())
        per_type.setdefault(inst["notice_type"], []).append(f.startswith("valid_"))
    bad_types = {k: v for k, v in per_type.items() if len(v) != 2 or True not in v or False not in v}
    K.check("[AC4] 每种 notice_type 各 1 份合法 + 1 份非法（5 类全覆盖）",
            len(per_type) == 5 and not bad_types,
            "覆盖 %d 类 %s ｜ 缺配对的：%s" % (len(per_type), sorted(per_type), bad_types if bad_types else "无"))

    # 两条校验路径在 10 份样例上结论必须完全一致（跨库版本可移植证据）
    disagree = [f for f in files
                if E.validate(json.loads(io.open(os.path.join(sdir, f), encoding="utf-8").read()), sch)[0]
                != E.validate_official(json.loads(io.open(os.path.join(sdir, f), encoding="utf-8").read()), sch)[0]]
    K.check("[AC4] 内置零依赖校验器与官方 jsonschema 在 10 份样例上结论完全一致",
            not disagree,
            "两条路径分歧的样例：%s（0 条才算一致）" % (disagree if disagree else "无"))
    print("")

    print("")

    # ═════ [范围] 四类字段约束各自能吃住「长度合法但字符类不合法」的输入 ═════
    # 为什么单独一组：工单【本单范围】点名了 phrase ≤5 个汉字、character_string ≤32 位字母数字，
    # 而 10 份样例里没有「长度合规但字符类违规」的用例（phrase 全是汉字、character_string 全是字母数字），
    # 于是「删掉 pattern」的变异抓不到（M2/M3 首轮 MISSED）。这里逐类构造临界输入补齐。
    # 标 [范围] 而不是自立 AC 号（工单只有 4 条 AC）。
    def _one(key, fname, value):
        inst = {
            "notice_type": key,
            "subscribe_message": {"template_key": key, "fields": {}},
            "in_app": {"title": "标题", "body": "正文", "action_text": "确定"},
        }
        # 把该模板必填字段全部填成合法值，再把目标字段替换成待测值
        base = {"thing1": "示例名称", "phrase2": "通过", "phrase3": "提示",
                "character_string3": "AB12", "time2": "2026-03-10T14:00:00+08:00",
                "thing3": "注意事项"}
        for k in _fields_props(sch, key):
            inst["subscribe_message"]["fields"][k] = base.get(k, "示例")
        inst["subscribe_message"]["fields"][fname] = value
        a, _ = E.validate(inst, sch)
        b, _ = E.validate_official(inst, sch)
        return a, b

    # phrase：3 个拉丁字母 —— 长度 ≤5 合法，但不是汉字，必须拒
    a, b = _one("member_review", "phrase2", "ABC")
    K.check("[范围] phrase 字段填 3 个拉丁字母（长度合规、非汉字）必须被判失败",
            a is False and b is False,
            "phrase2='ABC' 长度 3 ≤5 但非汉字 ｜ 内置=%s 官方=%s（都须 False）" % (a, b))
    # phrase 对照：3 个汉字必须通过（证明拒的是字符类不是长度）
    a2, b2 = _one("member_review", "phrase2", "通过审")
    K.check("[范围] 归因分离-phrase 填 3 个汉字（同长度）必须通过",
            a2 is True and b2 is True,
            "phrase2='通过审' ｜ 内置=%s 官方=%s（都须 True）→ 证明拒因是字符类而非长度" % (a2, b2))

    # character_string：3 个汉字 —— 长度 ≤32 合法，但不是字母数字，必须拒
    a, b = _one("member_review", "character_string3", "申请单")
    K.check("[范围] character_string 字段填汉字（长度合规、非字母数字）必须被判失败",
            a is False and b is False,
            "character_string3='申请单' 长度 3 ≤32 但非字母数字 ｜ 内置=%s 官方=%s" % (a, b))
    a2, b2 = _one("member_review", "character_string3", "AB12")
    K.check("[范围] 归因分离-character_string 填字母数字（同长度）必须通过",
            a2 is True and b2 is True,
            "character_string3='AB12' ｜ 内置=%s 官方=%s" % (a2, b2))

    # time：中文日期 —— 长度合法但不是 ISO 8601，必须拒
    a, b = _one("activity_remind", "time2", "2026年3月10日")
    K.check("[范围] time 字段填中文日期（非 ISO 8601）必须被判失败",
            a is False and b is False,
            "time2='2026年3月10日' ｜ 内置=%s 官方=%s" % (a, b))
    a2, b2 = _one("activity_remind", "time2", "2026-03-10T14:00:00+08:00")
    K.check("[范围] 归因分离-time 填标准 ISO 8601 必须通过",
            a2 is True and b2 is True,
            "time2='2026-03-10T14:00:00+08:00' ｜ 内置=%s 官方=%s" % (a2, b2))

    # thing：21 个汉字 —— 超 1 个字（压边界：20 过 / 21 拒）
    a20, _ = _one("visit_invite", "thing1", "示" * 20)
    a21, _ = _one("visit_invite", "thing1", "示" * 21)
    K.check("[范围] thing 字段压边界：20 字通过、21 字被拒（差一）",
            a20 is True and a21 is False,
            "thing1 长度 20 → %s（须 True）｜ 长度 21 → %s（须 False）" % (a20, a21))

    # ═════ 交付物存在性（工单【交付物】5 项逐项点名） ═════
    need = [("tools/build_notice_schema.py", 2000, "生成脚本"),
            ("schemas/ops/notice_copy.v1.json", 5000, "生成的 Schema 文件"),
            ("tools/ci_check.py", 3000, "CI 一致性检查"),
            ("docs/CI_FAILURE_EVIDENCE.md", 800, "CI 失败输出证据"),
            ("docs/samples_index.md", 800, "10 份样例索引"),
            ("config/ops/notice_templates.yaml", 1000, "数据源 yaml"),
            ("tests/test_notice_schema.py", 5000, "单元测试")]
    for rel, minsz, label in need:
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        ok = os.path.exists(p) and os.path.getsize(p) >= minsz
        K.check("[交付物] %s（%s）" % (label, rel), ok,
                "存在=%s 字节=%s（阈值 %d）"
                % (os.path.exists(p), os.path.getsize(p) if os.path.exists(p) else 0, minsz))
    print("")


if __name__ == "__main__":
    sys.exit(K.run(main))
