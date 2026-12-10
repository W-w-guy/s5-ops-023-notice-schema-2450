# -*- coding: utf-8 -*-
"""附加交付物：schemas/（已由 build_notice_schema 生成）+ 10 份样例 + CI 失败输出证据。"""
import io
import json
import os
import subprocess
import sys

import engine as E
from kitlib import tables as T


def write_extras(docs):
    root = os.path.dirname(docs)
    out = []

    # 1) 10 份样例按类型汇总成一张人可读的索引
    samp = os.path.join(root, E.SAMPLES_REL)
    sch = json.loads(io.open(os.path.join(root, E.SCHEMA_REL), encoding="utf-8").read())
    rows = []
    for fn in sorted(os.listdir(samp)):
        if not fn.endswith(".json"):
            continue
        inst = json.loads(io.open(os.path.join(samp, fn), encoding="utf-8").read())
        ok, errs = E.validate(inst, sch)
        ok2, _ = E.validate_official(inst, sch)
        rows.append([fn, inst.get("notice_type", ""),
                     "合法" if fn.startswith("valid_") else "非法",
                     "通过" if ok else "失败",
                     "通过" if ok2 else "失败",
                     (errs[0][:60] if errs else "—")])
    p = T.write_text(os.path.join(docs, "samples_index.md"),
                     ["# 10 份虚构样例索引（5 合法 + 5 非法）", "",
                      "> 每条通知类型各 1 份合法与 1 份非法。下表两列结论分别由",
                      "> **内置零依赖校验器**与**官方 jsonschema** 各自算出，两列必须一致。", ""]
                     + T.grid(["样例文件", "notice_type", "标注", "内置校验", "官方校验", "失败原因"], rows)
                     + ["", "> 样例内容全部虚构（企业名、活动名、单号一律「示例」开头），"
                        "不含任何金额字段（AI 不计算金额），不含真实个人信息。", ""])
    out.append(p)

    # 2) CI 失败输出证据：在临时副本里改坏 yaml，抓真实失败输出
    out.append(_ci_failure_evidence(root, docs))
    return out


def _ci_failure_evidence(root, docs):
    """真跑一次「yaml 与 Schema 不一致」，把真实失败输出存成文档。

    ★ 必须在临时副本里做：直接改交付树会破坏一致性，且会被注入测试误判。
    """
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="ci_fail_")
    for rel in (E.YAML_REL, "pkg/engine.py", "tools/build_notice_schema.py", E.SCHEMA_REL):
        s = os.path.join(root, rel.replace("/", os.sep))
        d = os.path.join(tmp, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)
    y = os.path.join(tmp, E.YAML_REL.replace("/", os.sep))
    txt = io.open(y, encoding="utf-8").read()
    io.open(y, "w", encoding="utf-8", newline="\n").write(txt.replace("max_len: 4", "max_len: 11"))
    r = subprocess.run([sys.executable, os.path.join("tools", "build_notice_schema.py"), "--check"],
                       cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
    body = (r.stdout or "") + (r.stderr or "")
    L = ["# CI 失败输出证据（AC2）", "",
         "> 本条对应工单 AC2「yaml 与 Schema 不一致时 CI 检查失败（附失败输出）」。",
         "> 做法：在**临时副本**里把 `config/ops/notice_templates.yaml` 中",
         "> `lease_expire.phrase3` 的 `max_len: 4` 改成 `max_len: 11`（模拟「改了 yaml 没重新生成」），",
         "> 然后跑 `python tools/build_notice_schema.py --check`，下面是**真实输出原文**。", "",
         "## 复现命令", "", "```",
         "cp -r . /tmp/ci_fail && cd /tmp/ci_fail",
         "sed -i 's/max_len: 4/max_len: 11/' config/ops/notice_templates.yaml",
         "python tools/build_notice_schema.py --check; echo \"退出码=$?\"",
         "```", "",
         "## 实际输出原文", "", "```", body.strip(), "退出码=%d" % r.returncode, "```", "",
         "## 为什么这是「CI 检查失败」而不是「脚本报错」", "",
         "`build_notice_schema.py --check` 的语义是「只比对不写盘」：",
         "",
         "| 退出码 | 含义 |",
         "| --- | --- |",
         "| 0 | yaml 与 Schema 一致 |",
         "| 2 | **不一致**（有人手改过 Schema，或改了 yaml 没重新生成） |",
         "",
         "`tools/ci_check.py` 的 C01 检查直接调这条命令，因此接进 CI 就能在",
         "「Schema 与 yaml 漂移」时让流水线变红。", "",
         "## 另一层保障", "",
         "即使有人绕过 CI 直接把不一致的 Schema 提交，`additionalProperties=false` 与",
         "逐模板 `if/then` 绑定也会让越界内容在运行期被拒绝 —— 两道防线互不依赖。", ""]
    return T.write_text(os.path.join(docs, "CI_FAILURE_EVIDENCE.md"), L)
