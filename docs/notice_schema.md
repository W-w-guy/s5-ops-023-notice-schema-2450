# 通知文案输出 Schema · 字段说明（全部虚构）

> 本文件是 `schemas/ops/notice_copy.v1.json` 的人可读说明，供买家核对字段约束；
> 生成脚本 `tools/build_notice_schema.py`，数据源 `config/ops/notice_templates.yaml`。
> 逐条验收见 `ACCEPTANCE.md`，验证矩阵见 `docs/VERIFICATION_MATRIX.md`。

## 一、生成链路

```
config/ops/notice_templates.yaml
        ↓ tools/build_notice_schema.py
schemas/ops/notice_copy.v1.json
        ↓ tools/ci_check.py（10 条一致性检查）
```

> yaml 解析走双轨：装了 PyYAML 就用官方库，否则走内置受限解析器；
> 两条路径结论不一致直接报错（本次实测路径：PyYAML 6.0.3（已与内置解析器交叉验证一致））。

## 二、notice_type 取值（5 种）

| 序号 | notice_type | 名称 | 字段数 |
| --- | --- | --- | --- |
| 1 | activity_remind | 活动报名提醒 | 3 |
| 2 | member_review | 入会审核结果 | 3 |
| 3 | lease_expire | 租约到期提醒 | 3 |
| 4 | repair_progress | 报修处理进度 | 3 |
| 5 | visit_invite | 参观邀约 | 3 |

## 三、四类字段约束

| 类型 | 约束 | Schema 关键字 |
| --- | --- | --- |
| thing | ≤ 20 字 | maxLength |
| phrase | ≤ 5 个汉字 | maxLength + pattern ^[一-龥]+$ |
| character_string | ≤ 32 位字母数字 | maxLength + pattern ^[A-Za-z0-9]+$ |
| time | ISO 8601 | format=date-time + pattern |

## 四、in_app 三个长度

| 字段 | 上限 | 说明 |
| --- | --- | --- |
| title | ≤ 30 字 | 应用内通知标题 |
| body | ≤ 200 字 | 应用内通知正文 |
| action_text | ≤ 6 字 | 按钮文案 |

## 五、事实字段黑名单（不得出现在 fields 里）

| 序号 | 字段名 | 说明 |
| --- | --- | --- |
| 1 | activity_time | 由系统填，模型不得撰写 |
| 2 | contract_no | 由系统填，模型不得撰写 |
| 3 | ticket_no | 由系统填，模型不得撰写 |
| 4 | amount | 由系统填，模型不得撰写 |
| 5 | fee | 由系统填，模型不得撰写 |
| 6 | price | 由系统填，模型不得撰写 |

## 六、顶层结构

| 字段 | 必填 | 类型 | 说明 |
| --- | --- | --- | --- |
| notice_type | 是 | string(enum 5) | 5 种通知类型之一 |
| subscribe_message | 是 | object | 含 template_key 与 fields，按 key if/then 绑定 |
| in_app | 是 | object | 含 title / body / action_text |
| lint_issues | 否 | array(string) | 可选，非阻塞提示 |

> 所有对象一律 `additionalProperties: false`；顶层不允许出现上述四项之外的字段。

## 七、10 份虚构样例

### thing1（activity_remind.thing1）

| 项 | 值 |
| --- | --- |
| notice_type | activity_remind |
| 字段名 | thing1 |
| 类型 | thing |
| 上限 | 20 |
| 允许字符 | 任意 |
| 是否事实字段 | 否 |

结果：**activity_remind.thing1** / 类型 **thing** / 上限 **20** / 允许 **任意**

### time2（activity_remind.time2）

| 项 | 值 |
| --- | --- |
| notice_type | activity_remind |
| 字段名 | time2 |
| 类型 | time |
| 上限 | —（ISO 8601 不按长度限） |
| 允许字符 | ISO8601 |
| 是否事实字段 | 否 |

结果：**activity_remind.time2** / 类型 **time** / 上限 **0** / 允许 **ISO8601**

### phrase3（activity_remind.phrase3）

| 项 | 值 |
| --- | --- |
| notice_type | activity_remind |
| 字段名 | phrase3 |
| 类型 | phrase |
| 上限 | 5 |
| 允许字符 | 汉字 |
| 是否事实字段 | 否 |

结果：**activity_remind.phrase3** / 类型 **phrase** / 上限 **5** / 允许 **汉字**

### thing1（member_review.thing1）

| 项 | 值 |
| --- | --- |
| notice_type | member_review |
| 字段名 | thing1 |
| 类型 | thing |
| 上限 | 20 |
| 允许字符 | 任意 |
| 是否事实字段 | 否 |

结果：**member_review.thing1** / 类型 **thing** / 上限 **20** / 允许 **任意**

### phrase2（member_review.phrase2）

| 项 | 值 |
| --- | --- |
| notice_type | member_review |
| 字段名 | phrase2 |
| 类型 | phrase |
| 上限 | 5 |
| 允许字符 | 汉字 |
| 是否事实字段 | 否 |

结果：**member_review.phrase2** / 类型 **phrase** / 上限 **5** / 允许 **汉字**

### character_string3（member_review.character_string3）

| 项 | 值 |
| --- | --- |
| notice_type | member_review |
| 字段名 | character_string3 |
| 类型 | character_string |
| 上限 | 32 |
| 允许字符 | 字母数字 |
| 是否事实字段 | 否 |

结果：**member_review.character_string3** / 类型 **character_string** / 上限 **32** / 允许 **字母数字**

### thing1（lease_expire.thing1）

| 项 | 值 |
| --- | --- |
| notice_type | lease_expire |
| 字段名 | thing1 |
| 类型 | thing |
| 上限 | 20 |
| 允许字符 | 任意 |
| 是否事实字段 | 否 |

结果：**lease_expire.thing1** / 类型 **thing** / 上限 **20** / 允许 **任意**

### time2（lease_expire.time2）

| 项 | 值 |
| --- | --- |
| notice_type | lease_expire |
| 字段名 | time2 |
| 类型 | time |
| 上限 | —（ISO 8601 不按长度限） |
| 允许字符 | ISO8601 |
| 是否事实字段 | 否 |

结果：**lease_expire.time2** / 类型 **time** / 上限 **0** / 允许 **ISO8601**

### phrase3（lease_expire.phrase3）

| 项 | 值 |
| --- | --- |
| notice_type | lease_expire |
| 字段名 | phrase3 |
| 类型 | phrase |
| 上限 | 4 |
| 允许字符 | 汉字 |
| 是否事实字段 | 否 |

结果：**lease_expire.phrase3** / 类型 **phrase** / 上限 **4** / 允许 **汉字**

### thing1（repair_progress.thing1）

| 项 | 值 |
| --- | --- |
| notice_type | repair_progress |
| 字段名 | thing1 |
| 类型 | thing |
| 上限 | 20 |
| 允许字符 | 任意 |
| 是否事实字段 | 否 |

结果：**repair_progress.thing1** / 类型 **thing** / 上限 **20** / 允许 **任意**

### phrase2（repair_progress.phrase2）

| 项 | 值 |
| --- | --- |
| notice_type | repair_progress |
| 字段名 | phrase2 |
| 类型 | phrase |
| 上限 | 5 |
| 允许字符 | 汉字 |
| 是否事实字段 | 否 |

结果：**repair_progress.phrase2** / 类型 **phrase** / 上限 **5** / 允许 **汉字**

### character_string3（repair_progress.character_string3）

| 项 | 值 |
| --- | --- |
| notice_type | repair_progress |
| 字段名 | character_string3 |
| 类型 | character_string |
| 上限 | 32 |
| 允许字符 | 字母数字 |
| 是否事实字段 | 否 |

结果：**repair_progress.character_string3** / 类型 **character_string** / 上限 **32** / 允许 **字母数字**

### thing1（visit_invite.thing1）

| 项 | 值 |
| --- | --- |
| notice_type | visit_invite |
| 字段名 | thing1 |
| 类型 | thing |
| 上限 | 20 |
| 允许字符 | 任意 |
| 是否事实字段 | 否 |

结果：**visit_invite.thing1** / 类型 **thing** / 上限 **20** / 允许 **任意**

### time2（visit_invite.time2）

| 项 | 值 |
| --- | --- |
| notice_type | visit_invite |
| 字段名 | time2 |
| 类型 | time |
| 上限 | —（ISO 8601 不按长度限） |
| 允许字符 | ISO8601 |
| 是否事实字段 | 否 |

结果：**visit_invite.time2** / 类型 **time** / 上限 **0** / 允许 **ISO8601**

### thing3（visit_invite.thing3）

| 项 | 值 |
| --- | --- |
| notice_type | visit_invite |
| 字段名 | thing3 |
| 类型 | thing |
| 上限 | 20 |
| 允许字符 | 任意 |
| 是否事实字段 | 否 |

结果：**visit_invite.thing3** / 类型 **thing** / 上限 **20** / 允许 **任意**

## 5 种通知类型与字段覆盖对照

| 编号 | 情形 | 示例 |
| --- | --- | --- |
| activity_remind | activity_remind 字段 | activity_remind.thing1、activity_remind.time2、activity_remind.phrase3 |
| member_review | member_review 字段 | member_review.thing1、member_review.phrase2、member_review.character_string3 |
| lease_expire | lease_expire 字段 | lease_expire.thing1、lease_expire.time2、lease_expire.phrase3 |
| repair_progress | repair_progress 字段 | repair_progress.thing1、repair_progress.phrase2、repair_progress.character_string3 |
| visit_invite | visit_invite 字段 | visit_invite.thing1、visit_invite.time2、visit_invite.thing3 |
