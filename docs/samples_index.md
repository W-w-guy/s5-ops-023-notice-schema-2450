# 10 份虚构样例索引（5 合法 + 5 非法）

> 每条通知类型各 1 份合法与 1 份非法。下表两列结论分别由
> **内置零依赖校验器**与**官方 jsonschema** 各自算出，两列必须一致。

| 样例文件 | notice_type | 标注 | 内置校验 | 官方校验 | 失败原因 |
| --- | --- | --- | --- | --- | --- |
| invalid_01_activity_remind_fact_field.json | activity_remind | 非法 | 失败 | 失败 | /subscribe_message/fields 不允许出现字段 'activity_time'（additional |
| invalid_02_member_review_bad_phrase.json | member_review | 非法 | 失败 | 失败 | /subscribe_message/fields/phrase2 长度 9 > maxLength 5（实际内容 '审 |
| invalid_03_lease_expire_bad_time.json | lease_expire | 非法 | 失败 | 失败 | /subscribe_message/fields/time2 值 '2026年6月30日' 不匹配 pattern ^ |
| invalid_04_repair_progress_cross_template.json | repair_progress | 非法 | 失败 | 失败 | /subscribe_message/fields 不允许出现字段 'thing4'（additionalPropert |
| invalid_05_visit_invite_bad_action.json | visit_invite | 非法 | 失败 | 失败 | /in_app/action_text 长度 9 > maxLength 6（实际内容 '确认到场不接受改期'） |
| valid_01_activity_remind.json | activity_remind | 合法 | 通过 | 通过 | — |
| valid_02_member_review.json | member_review | 合法 | 通过 | 通过 | — |
| valid_03_lease_expire.json | lease_expire | 合法 | 通过 | 通过 | — |
| valid_04_repair_progress.json | repair_progress | 合法 | 通过 | 通过 | — |
| valid_05_visit_invite.json | visit_invite | 合法 | 通过 | 通过 | — |

> 样例内容全部虚构（企业名、活动名、单号一律「示例」开头），不含任何金额字段（AI 不计算金额），不含真实个人信息。

