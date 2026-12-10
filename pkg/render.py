# -*- coding: utf-8 -*-
"""Markdown 渲染：Schema 说明 + 每字段一小节（供 MD ↔ CSV 一致性核对）。"""
import engine as E
from kitlib import tables as T


def md_head():
    cfg, how = E.parse_yaml(E.os.path.join(E.ROOT, E.YAML_REL))
    sch = E.build_schema(cfg)
    L = ["# 通知文案输出 Schema · 字段说明（全部虚构）", "",
         "> 本文件是 `schemas/ops/notice_copy.v1.json` 的人可读说明，供买家核对字段约束；",
         "> 生成脚本 `tools/build_notice_schema.py`，数据源 `config/ops/notice_templates.yaml`。",
         "> 逐条验收见 `ACCEPTANCE.md`，验证矩阵见 `docs/VERIFICATION_MATRIX.md`。", "",
         "## 一、生成链路", "",
         "```", "config/ops/notice_templates.yaml", "        ↓ tools/build_notice_schema.py",
         "schemas/ops/notice_copy.v1.json", "        ↓ tools/ci_check.py（10 条一致性检查）",
         "```", "",
         "> yaml 解析走双轨：装了 PyYAML 就用官方库，否则走内置受限解析器；",
         "> 两条路径结论不一致直接报错（本次实测路径：%s）。" % how, "",
         "## 二、notice_type 取值（5 种）", ""]
    L += T.grid(["序号", "notice_type", "名称", "字段数"],
                [[i + 1, t["key"], t["name"], len(t["fields"])]
                 for i, t in enumerate(cfg["notice_types"])])
    L += ["", "## 三、四类字段约束", ""]
    L += T.grid(["类型", "约束", "Schema 关键字"], [
        ["thing", "≤ %d 字" % cfg["type_limits"]["thing"], "maxLength"],
        ["phrase", "≤ %d 个汉字" % cfg["type_limits"]["phrase"], "maxLength + pattern ^[\u4e00-\u9fa5]+$"],
        ["character_string", "≤ %d 位字母数字" % cfg["type_limits"]["character_string"], "maxLength + pattern ^[A-Za-z0-9]+$"],
        ["time", "ISO 8601", "format=date-time + pattern"],
    ])
    L += ["", "## 四、in_app 三个长度", ""]
    L += T.grid(["字段", "上限", "说明"], [
        ["title", "≤ %d 字" % cfg["in_app"]["title_max_len"], "应用内通知标题"],
        ["body", "≤ %d 字" % cfg["in_app"]["body_max_len"], "应用内通知正文"],
        ["action_text", "≤ %d 字" % cfg["in_app"]["action_text_max_len"], "按钮文案"],
    ])
    L += ["", "## 五、事实字段黑名单（不得出现在 fields 里）", ""]
    L += T.grid(["序号", "字段名", "说明"],
                [[i + 1, f, "由系统填，模型不得撰写"] for i, f in enumerate(cfg["fact_fields"])])
    L += ["", "## 六、顶层结构", ""]
    L += T.grid(["字段", "必填", "类型", "说明"], [
        ["notice_type", "是", "string(enum 5)", "5 种通知类型之一"],
        ["subscribe_message", "是", "object", "含 template_key 与 fields，按 key if/then 绑定"],
        ["in_app", "是", "object", "含 title / body / action_text"],
        ["lint_issues", "否", "array(string)", "可选，非阻塞提示"],
    ])
    L += ["", "> 所有对象一律 `additionalProperties: false`；顶层不允许出现上述四项之外的字段。", "",
          "## 七、10 份虚构样例", ""]
    return L


def md_section(c):
    L = ["### %s（%s）" % (c["field_name"], c["field_id"]), "",
         "| 项 | 值 |", "| --- | --- |",
         "| notice_type | %s |" % c["notice_type"],
         "| 字段名 | %s |" % c["field_name"],
         "| 类型 | %s |" % c["field_type"],
         "| 上限 | %s |" % (c["max_len"] if c["max_len"] else "—（ISO 8601 不按长度限）"),
         "| 允许字符 | %s |" % c["allowed_chars"],
         "| 是否事实字段 | %s |" % c["is_fact_field"], "",
         "结果：**%s** / 类型 **%s** / 上限 **%s** / 允许 **%s**"
         % (c["field_id"], c["field_type"], c["max_len"], c["allowed_chars"]), ""]
    return L
