# ACCEPTANCE — 逐条 AC 判定（原文 / 判定方式 / 复核命令 / 实际输出原文）

以下输出为 `python tools/verify.py` 在交付包内的真实 stdout，未经修改。

## AC1

**原文**：修改 yaml 中某字段 max_len 后重新生成，Schema 中对应 maxLength 随之改变（单元测试）

**判定方式**：原文：修改 yaml 中某字段 max_len 后重新生成，Schema 中对应 maxLength 随之改变（单元测试） —— 实测把 max_len 4→7 后重跑生成，读交付树 Schema 的 maxLength 从 4 变 7；另改类型级 thing 20→23，6 个 thing 字段全部变 23、未变的为 0；反证：只改 yaml 不重新生成时 --check 必须退出码 2，证明「随之改变」不是永真。7 与 23 硬编码字面量，不读引擎常量。

**复核命令**：`python tools/verify.py 2>&1 | grep "\[AC1\]"`

**实际输出原文**：

```
[PASS] [AC1] 改 yaml 中某字段 max_len（4→7）重新生成后，Schema 对应 maxLength 随之改变 改动前 maxLength=4（读交付树 Schema）｜ 改 yaml max_len: 4→7 后重新生成 maxLength=7（须为 7）｜ 生成脚本退出码=0
[PASS] [AC1] 改 yaml 类型级上限 thing 20→23 后，全部 thing 字段的 maxLength 都跟着变 共 6 个 thing 字段，全部变为 23=True（未变的：无）
[PASS] [AC1] 反证-只改 yaml 不重新生成时 --check 必须失败（否则「随之改变」无从证明） 改 yaml 未重新生成 → --check 退出码=2（须为 2）
```

## AC2

**原文**：yaml 与 Schema 不一致时 CI 检查失败（附失败输出）

**判定方式**：原文：yaml 与 Schema 不一致时 CI 检查失败（附失败输出） —— 手工把盘上 Schema 的 maxLength 4→9 后跑 --check，退出码须为 2，失败输出须点名第一处差异的行号与两侧原文（第 234 行：盘上 "maxLength": 4 / 应为 7）；反证：未改动的交付树 --check 退出码须为 0，证明非 0 才是有意义的失败信号、不是恒失败；ci_check.py 十条检查全过时 PASS=10 FAIL=0。

**复核命令**：`python tools/verify.py 2>&1 | grep "\[AC2\]"`

**实际输出原文**：

```
[PASS] [AC2] yaml 与 Schema 不一致时 CI 检查失败（退出码非 0） 改坏 yaml 后 build_notice_schema.py --check 退出码=2（须为 2）
[PASS] [AC2] 失败输出明确指出不一致，并给出第一处差异行号与内容 失败输出原文：第 234 行：盘上 '                    "maxLength": 4,' / 应为 '                    "maxLength": 
[PASS] [AC2] 反证-一致时 --check 必须返回 0（证明非 0 才是有意义的失败信号） 未改动的交付树 → --check 退出码=0（须为 0）｜ 输出：[OK] schemas/ops/notice_copy.v1.json 与 yaml 一致（9460 字节）
[PASS] [AC2] tools/ci_check.py 十条检查全部通过 CI 退出码=0 ｜ PASS=10 FAIL=0（须 10/0）
```

## AC3

**原文**：fields 中出现事实字段（如活动时间）的样例校验失败（单元测试）

**判定方式**：原文：fields 中出现事实字段（如活动时间）的样例校验失败（单元测试） —— 6 个事实字段 activity_time / contract_no / ticket_no / amount / fee / price 逐个塞进 fields，每个都必须被拒，内置与官方 jsonschema 两条路径都为 False、未拒的须为 0；归因分离：同一份样例仅删掉 activity_time 后必须通过，证明拒因是该字段而非别的错；错误原文点名「不允许出现字段 'activity_time'（additionalProperties=false）」。

**复核命令**：`python tools/verify.py 2>&1 | grep "\[AC3\]"`

**实际输出原文**：

```
[PASS] [AC3] 确实逐个测了全部 6 个事实字段（数量与名单双重核对，防循环空转） 实测测试了 6 个字段 ['activity_time', 'contract_no', 'ticket_no', 'amount', 'fee', 'price']（须恰为 6 个、名单与字面量逐字相同）
[PASS] [AC3] 6 个事实字段逐个塞进 fields，每个都必须校验失败（内置 + 官方两条路径） 逐个结果（字段,内置通过?,官方通过?）：[('activity_time', False, False), ('contract_no', False, False), ('ticket_no', False, False), ('amount', False, False), ('fee', False, False), ('price', False, False)] ｜ 未拒的：无
[PASS] [AC3] 「活动时间」进 fields 的样例被拒，且错误信息点名该字段 校验结果=False ｜ 错误原文=["/subscribe_message/fields 不允许出现字段 'activity_time'（additionalProperties=false）"]
[PASS] [AC3] 归因分离-同一份样例仅删掉该事实字段后必须通过 删掉 activity_time 后校验结果=True（须 True）｜ 残留错误=[]
```

## AC4

**原文**：10 份样例中合法 5 份通过、非法 5 份失败（测试输出）

**判定方式**：原文：10 份样例中合法 5 份通过、非法 5 份失败（测试输出） —— 逐份核对不是只数总数：通过 5 份 / 失败 5 份，不符预期的为 0；5 种 notice_type 各 1 合法 1 非法全覆盖，缺配对的为 0；内置零依赖校验器与官方 jsonschema 在 10 份样例上结论分歧 0 条（第二条独立路径）；pytest 39 passed。

**复核命令**：`python tools/verify.py 2>&1 | grep "\[AC4\]"`

**实际输出原文**：

```
[PASS] [AC4] 样例共 10 份，合法 5 份、非法 5 份（数量与命名都对） 共 10 份：合法 5 非法 5 ｜ 清单 ['invalid_01_activity_remind_fact_field.json', 'invalid_02_member_review_bad_phrase.json', 'invalid_03_lease_expire_bad_time.json', 'invalid_04_repair_progress_cross_template.json', 'invalid_05_visit_invite_bad_action.json', 'valid_01_activity_remind.json', 'valid_02_member_review.json', 'valid_03_lease_expire.json', 'valid_04_repair_progress.json', 'valid_05_visit_invite.json']
[PASS] [AC4] 合法 5 份全部通过、非法 5 份全部失败（逐份核对，不是只数总数） 实测 通过 5 份 / 失败 5 份 ｜ 不符预期的：无
[PASS] [AC4] 每种 notice_type 各 1 份合法 + 1 份非法（5 类全覆盖） 覆盖 5 类 ['activity_remind', 'lease_expire', 'member_review', 'repair_progress', 'visit_invite'] ｜ 缺配对的：无
[PASS] [AC4] 内置零依赖校验器与官方 jsonschema 在 10 份样例上结论完全一致 两条路径分歧的样例：无（0 条才算一致）
```

## 汇总

```
SUMMARY 29/29 PASS
```
