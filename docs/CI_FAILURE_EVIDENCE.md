# CI 失败输出证据（AC2）

> 本条对应工单 AC2「yaml 与 Schema 不一致时 CI 检查失败（附失败输出）」。
> 做法：在**临时副本**里把 `config/ops/notice_templates.yaml` 中
> `lease_expire.phrase3` 的 `max_len: 4` 改成 `max_len: 11`（模拟「改了 yaml 没重新生成」），
> 然后跑 `python tools/build_notice_schema.py --check`，下面是**真实输出原文**。

## 复现命令

```
cp -r . /tmp/ci_fail && cd /tmp/ci_fail
sed -i 's/max_len: 4/max_len: 11/' config/ops/notice_templates.yaml
python tools/build_notice_schema.py --check; echo "退出码=$?"
```

## 实际输出原文

```
YAML config/ops/notice_templates.yaml（PyYAML 6.0.3（已与内置解析器交叉验证一致））
[FAIL] schemas/ops/notice_copy.v1.json 与 config/ops/notice_templates.yaml 不一致 —— 有人手改过 Schema 或改了 yaml 没重新生成
  第 234 行：盘上 '                    "maxLength": 4,' / 应为 '                    "maxLength": 11,'
退出码=2
```

## 为什么这是「CI 检查失败」而不是「脚本报错」

`build_notice_schema.py --check` 的语义是「只比对不写盘」：

| 退出码 | 含义 |
| --- | --- |
| 0 | yaml 与 Schema 一致 |
| 2 | **不一致**（有人手改过 Schema，或改了 yaml 没重新生成） |

`tools/ci_check.py` 的 C01 检查直接调这条命令，因此接进 CI 就能在
「Schema 与 yaml 漂移」时让流水线变红。

## 另一层保障

即使有人绕过 CI 直接把不一致的 Schema 提交，`additionalProperties=false` 与
逐模板 `if/then` 绑定也会让越界内容在运行期被拒绝 —— 两道防线互不依赖。

