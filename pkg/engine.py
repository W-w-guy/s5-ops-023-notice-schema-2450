# -*- coding: utf-8 -*-
"""通知文案 Schema 引擎（本单唯一实现，零依赖路径）。

职责：
  1) parse_yaml()       —— 读 config/ops/notice_templates.yaml（装了 PyYAML 就自动改用官方库，
                           否则走内置受限解析器；两条路径结论必须一致，由 checks 交叉验证）
  2) build_schema()     —— 由配置合成 schemas/ops/notice_copy.v1.json
  3) validate()         —— 内置 JSON Schema 子集校验器（零依赖路径）
     validate_official() —— 装了 jsonschema 就用官方库校验；两条路径结论必须一致
  4) load_samples()     —— 10 份虚构样例（5 合法 5 非法）

为什么双轨：工单点名 yaml 与 Schema 校验，但两个平台上的库版本不同
（Windows yaml 6.0.3 / jsonschema 4.26.0；Ubuntu yaml 6.0.1 / jsonschema 4.10.3）。
核心结论不能依赖特定版本，所以内置实现为主、官方库为对照，两者不一致即判失败。
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YAML_REL = "config/ops/notice_templates.yaml"
SCHEMA_REL = "schemas/ops/notice_copy.v1.json"
SAMPLES_REL = "data/samples"

NOTICE_TYPES = ["activity_remind", "member_review", "lease_expire",
                "repair_progress", "visit_invite"]

# ── 内置受限 YAML 解析器 ─────────────────────────────────────
# 只支持本单 yaml 用到的子集：缩进嵌套 map / list / 字符串 / 整数 / 行内注释。
# 不支持 anchor、多文档、块标量 —— 遇到就显式报错，绝不静默给出错结果。


def _strip_comment(line):
    """去掉行尾注释，但保留引号内的 #。"""
    out, q = [], None
    for ch in line:
        if q:
            out.append(ch)
            if ch == q:
                q = None
            continue
        if ch in ("'", '"'):
            q = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(tok):
    tok = tok.strip()
    if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ("'", '"'):
        return tok[1:-1]
    if tok in ("true", "false"):
        return tok == "true"
    if tok == "":
        return None
    try:
        return int(tok)
    except ValueError:
        return tok


def parse_yaml_builtin(text):
    """内置解析器：返回 dict。结构不合法时抛 ValueError（不猜）。"""
    lines = []
    for raw in text.split("\n"):
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        body = _strip_comment(raw)
        if not body.strip():
            continue
        if "<<" in body or body.strip().startswith("---"):
            raise ValueError("内置解析器不支持 anchor/多文档：%r" % body.strip()[:40])
        lines.append((len(body) - len(body.lstrip(" ")), body.strip()))

    pos = [0]

    def parse_block(indent):
        """解析同缩进的一组行；返回 dict 或 list。"""
        if pos[0] >= len(lines):
            return {}
        first_ind, first_txt = lines[pos[0]]
        is_list = first_txt.startswith("- ")
        out = [] if is_list else {}
        while pos[0] < len(lines):
            ind, txt = lines[pos[0]]
            if ind < indent:
                break
            if ind > indent:
                raise ValueError("缩进异常：%r" % txt[:40])
            if is_list:
                if not txt.startswith("- "):
                    break
                item = txt[2:].strip()
                pos[0] += 1
                if item == "":
                    out.append(parse_block(lines[pos[0]][0]) if pos[0] < len(lines) else None)
                elif ":" in item and not item.startswith(("'", '"')):
                    # 列表里的 map 首行：- key: value，后续同缩进+2 的行继续该 map
                    k, _, v = item.partition(":")
                    m = {k.strip(): _scalar(v)}
                    sub_ind = lines[pos[0]][0] if pos[0] < len(lines) else indent + 2
                    if pos[0] < len(lines) and sub_ind > indent and not lines[pos[0]][1].startswith("- "):
                        m.update(parse_block(sub_ind))
                    out.append(m)
                else:
                    out.append(_scalar(item))
            else:
                if txt.startswith("- "):
                    break
                k, _, v = txt.partition(":")
                key = k.strip()
                pos[0] += 1
                if v.strip() == "":
                    if pos[0] < len(lines) and lines[pos[0]][0] > indent:
                        out[key] = parse_block(lines[pos[0]][0])
                    else:
                        out[key] = None
                else:
                    out[key] = _scalar(v)
        return out

    return parse_block(lines[0][0]) if lines else {}


def parse_yaml(path):
    """返回 (配置 dict, 用的是哪条路径)。两条路径都跑，不一致就抛错。"""
    text = open(path, encoding="utf-8").read()
    builtin = parse_yaml_builtin(text)
    try:
        import yaml  # noqa: F401
        official = yaml.safe_load(text)
        if _norm(official) != _norm(builtin):
            diff = _first_diff(_norm(official), _norm(builtin), "")
            raise ValueError("PyYAML 与内置解析器结论不一致：%s" % diff)
        return official, "PyYAML %s（已与内置解析器交叉验证一致）" % getattr(yaml, "__version__", "?")
    except ImportError:
        return builtin, "内置解析器（本机无 PyYAML）"


def _norm(x):
    """归一化：以便两条路径可比（dict 键排序、None/空统一）。"""
    if isinstance(x, dict):
        return {k: _norm(v) for k, v in sorted(x.items())}
    if isinstance(x, list):
        return [_norm(v) for v in x]
    return x


def _first_diff(a, b, path):
    if type(a) is not type(b):
        return "%s 类型不同 %s vs %s" % (path or "/", type(a).__name__, type(b).__name__)
    if isinstance(a, dict):
        for k in set(a) | set(b):
            if k not in a:
                return "%s/%s 只在内置解析结果里" % (path, k)
            if k not in b:
                return "%s/%s 只在 PyYAML 结果里" % (path, k)
            d = _first_diff(a[k], b[k], path + "/" + str(k))
            if d:
                return d
        return ""
    if isinstance(a, list):
        if len(a) != len(b):
            return "%s 长度不同 %d vs %d" % (path, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, "%s[%d]" % (path, i))
            if d:
                return d
        return ""
    return "" if a == b else "%s 值不同 %r vs %r" % (path, a, b)


# ── Schema 合成 ──────────────────────────────────────────────
RE_HAN = "^[\\u4e00-\\u9fa5]+$"
RE_ALNUM = "^[A-Za-z0-9]+$"
RE_ISO = "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(Z|[+-]\\d{2}:\\d{2})$"


def field_schema(ftype, max_len):
    """按类型给出子 Schema。max_len 来自 yaml（字段级优先、类型级兜底）。"""
    if ftype == "thing":
        return {"type": "string", "minLength": 1, "maxLength": int(max_len)}
    if ftype == "phrase":
        return {"type": "string", "minLength": 1, "maxLength": int(max_len),
                "pattern": RE_HAN, "description": "phrase：不超过 %d 个汉字" % int(max_len)}
    if ftype == "character_string":
        return {"type": "string", "minLength": 1, "maxLength": int(max_len),
                "pattern": RE_ALNUM, "description": "character_string：不超过 %d 位字母数字" % int(max_len)}
    if ftype == "time":
        return {"type": "string", "format": "date-time", "pattern": RE_ISO,
                "description": "time：ISO 8601"}
    raise ValueError("未知字段类型：%r" % ftype)


def fields_of(cfg, tpl_key):
    for t in cfg["notice_types"]:
        if t["key"] == tpl_key:
            return t["fields"]
    raise KeyError("未知 template_key：%r" % tpl_key)


def build_schema(cfg):
    """由配置合成完整 JSON Schema。"""
    limits = cfg["type_limits"]
    inapp = cfg["in_app"]
    keys = [t["key"] for t in cfg["notice_types"]]

    props = {
        "notice_type": {"type": "string", "enum": list(keys)},
        "subscribe_message": {
            "type": "object",
            "additionalProperties": False,
            "required": ["template_key", "fields"],
            "properties": {
                "template_key": {"type": "string", "enum": list(keys)},
                "fields": {"type": "object"},
            },
        },
        "in_app": {
            "type": "object",
            "additionalProperties": False,
            "required": ["title", "body", "action_text"],
            "properties": {
                "title": {"type": "string", "minLength": 1,
                          "maxLength": int(inapp["title_max_len"])},
                "body": {"type": "string", "minLength": 1,
                         "maxLength": int(inapp["body_max_len"])},
                "action_text": {"type": "string", "minLength": 1,
                                "maxLength": int(inapp["action_text_max_len"])},
            },
        },
        "lint_issues": {"type": "array", "items": {"type": "string"}},
    }

    all_of = []
    for t in cfg["notice_types"]:
        sub_props, required = {}, []
        for f in t["fields"]:
            ml = f.get("max_len", limits.get(f["type"], 0))
            sub_props[f["name"]] = field_schema(f["type"], ml)
            required.append(f["name"])
        # 事实字段就算被写进 yaml 也不能进 Schema（双保险：additionalProperties=false 兜底）
        if any(n in cfg["fact_fields"] for n in sub_props):
            raise ValueError("模板 %s 的 fields 里出现了事实字段" % t["key"])
        all_of.append({
            "if": {"properties": {"notice_type": {"const": t["key"]}},
                   "required": ["notice_type"]},
            "then": {"properties": {"subscribe_message": {
                "properties": {
                    "template_key": {"const": t["key"]},
                    "fields": {"type": "object", "additionalProperties": False,
                               "required": required, "properties": sub_props},
                },
                "required": ["template_key", "fields"],
            }}},
        })

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": cfg.get("schema_id", "notice_copy.v1"),
        "title": "通知文案输出 Schema（由 notice_templates.yaml 生成，请勿手改）",
        "type": "object",
        "additionalProperties": False,
        "required": ["notice_type", "subscribe_message", "in_app"],
        "properties": props,
        "allOf": all_of,
    }


# ── 内置 JSON Schema 子集校验器（零依赖路径） ─────────────────
def _is_type(v, t):
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    if t == "string":
        return isinstance(v, str)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "boolean":
        return isinstance(v, bool)
    return True


def _check(v, s, path, errs):
    """递归校验；把错误追加到 errs（形如 '/subscribe_message/fields/amount 不允许出现'）。"""
    if not isinstance(s, dict):
        return
    if "type" in s and not _is_type(v, s["type"]):
        errs.append("%s 类型应为 %s，实为 %s" % (path or "/", s["type"], type(v).__name__))
        return
    if "const" in s and v != s["const"]:
        errs.append("%s 应恰为 %r，实为 %r" % (path or "/", s["const"], v))
    if "enum" in s and v not in s["enum"]:
        errs.append("%s 取值 %r 不在枚举 %s 内" % (path or "/", v, s["enum"]))
    if isinstance(v, str):
        if "minLength" in s and len(v) < s["minLength"]:
            errs.append("%s 长度 %d < minLength %d" % (path, len(v), s["minLength"]))
        if "maxLength" in s and len(v) > s["maxLength"]:
            errs.append("%s 长度 %d > maxLength %d（实际内容 %r）"
                        % (path, len(v), s["maxLength"], v))
        if "pattern" in s:
            import re as _re
            if not _re.search(s["pattern"], v):
                errs.append("%s 值 %r 不匹配 pattern %s" % (path, v, s["pattern"]))
        if s.get("format") == "date-time":
            import re as _re
            if not _re.match(RE_ISO, v):
                errs.append("%s 值 %r 不是 ISO 8601" % (path, v))
    if isinstance(v, dict):
        req = s.get("required") or []
        for k in req:
            if k not in v:
                errs.append("%s 缺少必填字段 %r" % (path or "/", k))
        props = s.get("properties") or {}
        if s.get("additionalProperties") is False:
            for k in v:
                if k not in props:
                    errs.append("%s 不允许出现字段 %r（additionalProperties=false）"
                                % (path or "/", k))
        for k, sub in props.items():
            if k in v:
                _check(v[k], sub, (path + "/" + k) if path else "/" + k, errs)
    if isinstance(v, list) and "items" in s:
        for i, it in enumerate(v):
            _check(it, s["items"], "%s[%d]" % (path, i), errs)
    for sub in (s.get("allOf") or []):
        _check(v, sub, path, errs)
    if "if" in s and "then" in s:
        probe = []
        _check(v, s["if"], path, probe)
        if not probe:
            _check(v, s["then"], path, errs)
    if "anyOf" in s:
        ok = False
        for sub in s["anyOf"]:
            probe = []
            _check(v, sub, path, probe)
            if not probe:
                ok = True
                break
        if not ok:
            errs.append("%s 不满足 anyOf 任一支" % (path or "/"))
    return errs


def validate(instance, schema):
    """内置校验：返回 (ok, errors)。"""
    errs = _check(instance, schema, "", [])
    return (len(errs) == 0), errs


def validate_official(instance, schema):
    """用官方 jsonschema 校验；未安装返回 (None, ['UNAVAILABLE'])。"""
    try:
        import jsonschema
        from jsonschema import Draft202012Validator
    except ImportError:
        return None, ["UNAVAILABLE: 本机无 jsonschema"]
    v = Draft202012Validator(schema)
    errs = [e.message + " @" + "/".join(str(x) for x in e.path) for e in v.iter_errors(instance)]
    return (len(errs) == 0), errs


# ── 字段清单（供 gen.py 生成 docs/fields_expected.csv 与覆盖表） ──
def _field_rows(cfg=None):
    cfg = cfg or parse_yaml(os.path.join(ROOT, YAML_REL))[0]
    rows = []
    for t in cfg["notice_types"]:
        for f in t["fields"]:
            ml = f.get("max_len", cfg["type_limits"].get(f["type"], 0))
            if f["type"] == "phrase":
                ac = "汉字"
            elif f["type"] == "character_string":
                ac = "字母数字"
            elif f["type"] == "time":
                ac = "ISO8601"
            else:
                ac = "任意"
            rows.append({
                "field_id": "%s.%s" % (t["key"], f["name"]),
                "notice_type": t["key"],
                "template_key": t["key"],
                "field_name": f["name"],
                "field_type": f["type"],
                "max_len": ml,
                "allowed_chars": ac,
                "is_fact_field": "是" if f["name"] in cfg["fact_fields"] else "否",
            })
    return rows


CASES = _field_rows()


def case_id(c):
    return c["field_id"]


def cats_of(c):
    return [c["notice_type"]]


def row_of(c):
    return dict(c)


CATS = [(k, "%s 字段" % k) for k in NOTICE_TYPES]
