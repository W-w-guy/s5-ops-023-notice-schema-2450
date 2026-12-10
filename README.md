# 通知文案输出 Schema：按订阅消息模板自动生成字段约束

本包按工单【本单范围】交付：① 生成脚本 tools/build_notice_schema.py 读取 config/ops/notice_templates.yaml 为每个订阅消息模板生成字段约束（thing ≤20 字、phrase ≤5 个汉字、character_string ≤32 位字母数字、time 为 ISO 8601），合成 schemas/ops/notice_copy.v1.json；② notice_type 取值 5 种；subscribe_message 含 template_key 与 fields，按 template_key 用 if/then 绑定对应模板子 Schema，只允许模型撰写的提示类字段；③ in_app 含 title ≤30 字、body ≤200 字、action_text ≤6 字；④ 顶层可选 lint_issues；⑤ additionalProperties=false；⑥ CI 校验 yaml 与生成的 Schema 一致，不一致即失败；⑦ 每种通知类型各 1 份合法与 1 份非法虚构样例（共 10 份）。校验通过的内容只进复核队列、不得直接对外发送，AI 不计算金额，样例全部虚构。

## 一条命令复跑

```
python tools/gen.py             # 重新生成 docs/ 下全部交付物
python tools/verify.py          # 逐条断言 AC（29 条），任何一条失败即非零退出
python -m pytest tests -q       # 用例逐条比对 CSV 期望值
python tools/mutate.py          # 变异测试：改坏引擎 14 处，每处都必须让 verify 变红
python tools/build_docs.py      # 由实跑结果重生成 README / DATA_PROVENANCE / ACCEPTANCE
python tools/make_zip.py        # 打包 + SHA256SUMS
```

## 目录

| 路径 | 内容 |
| --- | --- |
| `pkg/engine.py` | 业务规则引擎 + 示例定义 + 情形编号 |
| `pkg/render.py` | 逐例 Markdown 渲染 |
| `tools/verify.py` | AC 断言器（29 条，非零退出可接 CI） |
| `tools/mutate.py` | 变异测试（14 处） |
| `tools/pii_scan.py` | PII 扫描（手机 / 邮箱 / 身份证 / 银行卡） |
| `report/` | 本次双平台实跑日志（打包时快照，不参与校验和） |

## 口径说明

- config/ops/notice_templates.yaml 是唯一数据源；schemas/ops/notice_copy.v1.json 必须由 tools/build_notice_schema.py 从它生成，不得手改。
- notice_type 取值恰为 5 种：activity_remind / member_review / lease_expire / repair_progress / visit_invite。
- subscribe_message 必含 template_key 与 fields；template_key 必须是 5 个已知 key 之一。
- fields 按 template_key 用 if/then 绑定：只有当前 template_key 对应模板声明的字段才允许出现，additionalProperties=false 兜底。
- fields 只允许模型撰写的提示类字段；事实字段（如活动时间 activity_time、合同编号 contract_no、报修单号 ticket_no、金额 amount）一律不得出现在 fields 里。
- thing 类型：≤20 字（maxLength=20）。
- phrase 类型：≤5 个汉字（maxLength=5 且 pattern 限定汉字）。
- character_string 类型：≤32 位字母数字（maxLength=32 且 pattern 限定 [A-Za-z0-9]）。
- time 类型：ISO 8601 字符串（format=date-time 且 pattern 校验 YYYY-MM-DDTHH:MM:SS+时区）。
- in_app 必含 title（≤30 字）、body（≤200 字）、action_text（≤6 字），三者皆必填。
- 顶层字段只允许 notice_type / subscribe_message / in_app / lint_issues 四个，lint_issues 可选。
- 所有对象一律 additionalProperties=false。
- CI 检查必须有 10 条：yaml 与 Schema 一致性、notice_type 取值、template_key 取值、if/then 绑定存在、additionalProperties=false、4 类类型约束、in_app 三个长度、事实字段禁止、lint_issues 可选性、Schema 可被 jsonschema 校验。
- 校验通过的内容只进复核队列：样例里 queue_state 必须是 pending_review，不得出现 sent / delivered。
- AI 不计算金额：fields 与 in_app 中不得出现 amount / fee / price / 金额 类字段或取值。
