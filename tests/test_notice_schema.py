# -*- coding: utf-8 -*-
"""单元测试：AC1（改 max_len 后 maxLength 随之变）、AC3（事实字段进 fields 必失败）、
AC4（10 份样例 5 通过 5 失败）。

★ 全部从磁盘读产物、不 import 被测的 engine 数据源之外的东西，作为 verify 之外的第二条路径。
★ AC1 必须在**临时副本**里改 yaml 再重新生成，绝不动交付树。
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pkg"))
import engine as E  # noqa: E402

YAML_REL = E.YAML_REL
SCHEMA_REL = E.SCHEMA_REL


def read_schema():
    return json.loads(io.open(os.path.join(ROOT, SCHEMA_REL), encoding="utf-8").read())


def fields_props(sch, tpl_key):
    for b in sch["allOf"]:
        if b["if"]["properties"]["notice_type"]["const"] == tpl_key:
            return b["then"]["properties"]["subscribe_message"]["properties"]["fields"]["properties"]
    raise AssertionError("Schema 里找不到 %s 的 if/then 绑定" % tpl_key)


def copy_pkg(dst):
    """把交付件复制到临时目录（只复制生成所需的最小集）。"""
    for rel in ("config/ops/notice_templates.yaml", "pkg/engine.py",
                "tools/build_notice_schema.py", "schemas/ops/notice_copy.v1.json"):
        s = os.path.join(ROOT, rel.replace("/", os.sep))
        d = os.path.join(dst, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
    os.makedirs(os.path.join(dst, "kitlib"), exist_ok=True)


# ═════════ AC1：修改 yaml 中某字段 max_len 后重新生成，maxLength 随之改变 ═════════
def test_ac1_field_max_len_change_propagates():
    """改 lease_expire 的 phrase3 max_len 4 → 7，重新生成后 Schema 里必须是 7。"""
    before = fields_props(read_schema(), "lease_expire")["phrase3"]["maxLength"]
    assert before == 4, "基线应为 yaml 里写的 4，实为 %r" % before

    tmp = tempfile.mkdtemp(prefix="ac1_")
    copy_pkg(tmp)
    y = os.path.join(tmp, YAML_REL.replace("/", os.sep))
    txt = io.open(y, encoding="utf-8").read()
    assert "max_len: 4" in txt
    io.open(y, "w", encoding="utf-8", newline="\n").write(txt.replace("max_len: 4", "max_len: 7"))

    r = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py")],
                       cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, "重新生成失败：%s" % (r.stdout or "") + (r.stderr or "")

    after = json.loads(io.open(os.path.join(tmp, SCHEMA_REL.replace("/", os.sep)), encoding="utf-8").read())
    got = fields_props(after, "lease_expire")["phrase3"]["maxLength"]
    assert got == 7, "改 max_len 4→7 后 Schema 应为 7，实为 %r" % got


def test_ac1_type_level_max_len_change_propagates():
    """改 type_limits.thing 20 → 23，所有 thing 字段的 maxLength 都要跟着变。"""
    tmp = tempfile.mkdtemp(prefix="ac1b_")
    copy_pkg(tmp)
    y = os.path.join(tmp, YAML_REL.replace("/", os.sep))
    txt = io.open(y, encoding="utf-8").read()
    assert "thing: 20" in txt
    io.open(y, "w", encoding="utf-8", newline="\n").write(txt.replace("thing: 20", "thing: 23"))
    r = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py")],
                       cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0
    after = json.loads(io.open(os.path.join(tmp, SCHEMA_REL.replace("/", os.sep)), encoding="utf-8").read())
    things = []
    for t in ("activity_remind", "member_review", "lease_expire", "repair_progress", "visit_invite"):
        for name, sub in fields_props(after, t).items():
            if name.startswith("thing"):
                things.append((t, name, sub["maxLength"]))
    assert things, "没找到任何 thing 字段"
    bad = [x for x in things if x[2] != 23]
    assert not bad, "以下 thing 字段未跟着变成 23：%s" % bad


def test_ac1_stale_schema_fails_ci():
    """改了 yaml 但不重新生成 → build_notice_schema.py --check 必须失败（退出码 2）。"""
    tmp = tempfile.mkdtemp(prefix="ac1c_")
    copy_pkg(tmp)
    y = os.path.join(tmp, YAML_REL.replace("/", os.sep))
    txt = io.open(y, encoding="utf-8").read()
    io.open(y, "w", encoding="utf-8", newline="\n").write(txt.replace("max_len: 4", "max_len: 9"))
    r = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py"), "--check"],
                       cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 2, "yaml 与 Schema 不一致时 --check 应返回 2，实为 %d" % r.returncode
    assert "不一致" in out, "失败输出里应说明不一致，实测：%s" % out[:200]


# ═════════ AC3：fields 中出现事实字段的样例校验失败 ═════════
FACT_CASES = ["activity_time", "contract_no", "ticket_no", "amount", "fee", "price"]


@pytest.mark.parametrize("fact", FACT_CASES)
def test_ac3_fact_field_in_fields_fails(fact):
    """把任一事实字段塞进 fields，校验必须失败（每个黑名单字段都试一遍，不是只试一个）。"""
    sch = read_schema()
    inst = {
        "notice_type": "activity_remind",
        "subscribe_message": {"template_key": "activity_remind", "fields": {
            "thing1": "示例产业园区春季对接会",
            "time2": "2026-03-10T14:00:00+08:00",
            "phrase3": "请准时到场",
            fact: "2026-03-10T14:00:00+08:00",
        }},
        "in_app": {"title": "活动报名提醒", "body": "活动即将开始，请提前到场。",
                   "action_text": "查看详情"},
    }
    ok, errs = E.validate(inst, sch)
    ok2, errs2 = E.validate_official(inst, sch)
    assert ok is False, "事实字段 %r 进 fields 应判失败，实际通过" % fact
    assert ok2 is False, "官方 jsonschema 也应判失败（%r），实际通过" % fact
    assert any(fact in e for e in errs), "错误信息应点名 %r，实测：%s" % (fact, errs)


def test_ac3_without_fact_field_passes():
    """同一条样例去掉事实字段后必须通过 —— 证明失败原因是事实字段，不是别的原因。"""
    sch = read_schema()
    inst = {
        "notice_type": "activity_remind",
        "subscribe_message": {"template_key": "activity_remind", "fields": {
            "thing1": "示例产业园区春季对接会",
            "time2": "2026-03-10T14:00:00+08:00",
            "phrase3": "请准时到场",
        }},
        "in_app": {"title": "活动报名提醒", "body": "活动即将开始，请提前到场。",
                   "action_text": "查看详情"},
    }
    ok, errs = E.validate(inst, sch)
    assert ok is True, "去掉事实字段后应通过，实测错误：%s" % errs


# ═════════ AC4：10 份样例中合法 5 份通过、非法 5 份失败 ═════════
def _samples():
    d = os.path.join(ROOT, E.SAMPLES_REL)
    return sorted(f for f in os.listdir(d) if f.endswith(".json"))


def test_ac4_ten_samples_five_pass_five_fail():
    sch = read_schema()
    valid = [f for f in _samples() if f.startswith("valid_")]
    invalid = [f for f in _samples() if f.startswith("invalid_")]
    assert len(valid) == 5, "合法样例应 5 份，实为 %d：%s" % (len(valid), valid)
    assert len(invalid) == 5, "非法样例应 5 份，实为 %d：%s" % (len(invalid), invalid)

    bad = []
    for f in valid:
        inst = json.loads(io.open(os.path.join(ROOT, E.SAMPLES_REL, f), encoding="utf-8").read())
        ok, errs = E.validate(inst, sch)
        ok2, _ = E.validate_official(inst, sch)
        if not ok or not ok2:
            bad.append((f, "应通过但失败", errs[:2]))
    for f in invalid:
        inst = json.loads(io.open(os.path.join(ROOT, E.SAMPLES_REL, f), encoding="utf-8").read())
        ok, _ = E.validate(inst, sch)
        ok2, _ = E.validate_official(inst, sch)
        if ok or ok2:
            bad.append((f, "应失败但通过", []))
    assert not bad, "样例结论不符预期：%s" % bad


@pytest.mark.parametrize("fname", ["valid_01_activity_remind.json", "valid_02_member_review.json",
                                   "valid_03_lease_expire.json", "valid_04_repair_progress.json",
                                   "valid_05_visit_invite.json"])
def test_ac4_each_valid_sample_passes(fname):
    sch = read_schema()
    inst = json.loads(io.open(os.path.join(ROOT, E.SAMPLES_REL, fname), encoding="utf-8").read())
    ok, errs = E.validate(inst, sch)
    assert ok is True, "%s 应通过，实测错误：%s" % (fname, errs)


@pytest.mark.parametrize("fname", ["invalid_01_activity_remind_fact_field.json",
                                   "invalid_02_member_review_bad_phrase.json",
                                   "invalid_03_lease_expire_bad_time.json",
                                   "invalid_04_repair_progress_cross_template.json",
                                   "invalid_05_visit_invite_bad_action.json"])
def test_ac4_each_invalid_sample_fails(fname):
    sch = read_schema()
    inst = json.loads(io.open(os.path.join(ROOT, E.SAMPLES_REL, fname), encoding="utf-8").read())
    ok, errs = E.validate(inst, sch)
    assert ok is False, "%s 应失败，实际通过" % fname
    assert errs, "%s 失败时必须给出错误说明" % fname


# ═════════ 双轨一致性（本包的可移植性证据） ═════════
def test_dual_path_yaml_parsers_agree():
    """PyYAML 与内置解析器对同一份 yaml 的结论必须一致（不一致会抛错）。"""
    cfg, how = E.parse_yaml(os.path.join(ROOT, YAML_REL))
    assert "交叉验证一致" in how or "内置解析器" in how, "解析路径说明异常：%s" % how


def test_dual_path_validators_agree_on_all_samples():
    """内置校验器与官方 jsonschema 在 10 份样例上结论必须完全一致。"""
    sch = read_schema()
    disagree = []
    for f in _samples():
        inst = json.loads(io.open(os.path.join(ROOT, E.SAMPLES_REL, f), encoding="utf-8").read())
        a, _ = E.validate(inst, sch)
        b, _ = E.validate_official(inst, sch)
        if b is None:
            pytest.skip("本机无 jsonschema，跳过双路径比对")
        if a != b:
            disagree.append(f)
    assert not disagree, "两条校验路径结论分歧：%s" % disagree
