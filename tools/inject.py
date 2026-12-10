# -*- coding: utf-8 -*-
"""注入测试：往【交付物】里注入缺陷，每处都必须让 verify 变红。

与 mutate.py 的分工：
  · mutate.py 改**引擎/yaml 口径**，改完先跑 gen 再断言；
  · inject.py 改**已生成的交付物**（删 Schema、删样例、改坏文档、让取值 helper 失明），
    **绝不先跑 gen** —— 否则注入会被重新生成覆盖，全部静默通过。

★ 其中 3 类属于「让检查器本身失明」（把 helper 改成恒返回期望值）：
  这类缺陷正向断言抓不到，只有冗余断言能发现。本单的冗余来自
  「内置校验器 + 官方 jsonschema 双轨对照」与「10 份样例逐份核对」。
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

# (编号, 说明, 相对路径, 方式, 参数, 类型)
#   d=删除文件  z=截断到 N 字节  t=文本替换（锚点必须存在）
INJECTIONS = [
    ("I01", "删除生成的 Schema 文件", "schemas/ops/notice_copy.v1.json", "d", "", "产物缺失"),
    ("I02", "删除数据源 yaml", "config/ops/notice_templates.yaml", "d", "", "产物缺失"),
    ("I03", "删除生成脚本", "tools/build_notice_schema.py", "d", "", "产物缺失"),
    ("I04", "删除一份合法样例", "data/samples/valid_01_activity_remind.json", "d", "", "产物缺失"),
    ("I05", "删除一份非法样例", "data/samples/invalid_02_member_review_bad_phrase.json", "d", "", "产物缺失"),
    ("I06", "把 CI 失败输出证据截成 100 字节（空壳文档）", "docs/CI_FAILURE_EVIDENCE.md", "z", "100", "空壳产物"),
    ("I07", "把样例索引截成 50 字节", "docs/samples_index.md", "z", "50", "空壳产物"),
    ("I08", "取值 helper 恒返回空 schema（检查器失明）",
     "pkg/checks.py", "t", "BLIND_SCHEMA", "检查器失明"),
    ("I09", "事实字段黑名单被清空（检查器失明）",
     "pkg/checks.py", "t", "BLIND_FACTS", "检查器失明"),
    ("I10", "内置校验器恒返回通过（检查器失明）",
     "pkg/engine.py", "t", "BLIND_VALIDATE", "检查器失明"),
]

PATCH = {
    # 恒返回一个「什么都放行」的空 schema —— 这样 AC3/AC4 里「必须判失败」的断言会失效，
    # 是可观测的失明（若只是恒返回盘上原件，产品本身没坏，就等于没有缺陷，测不出东西）。
    "BLIND_SCHEMA": (
        "def _load_schema():\n    return json.loads(",
        "def _load_schema():\n    return {'type': 'object'}  # 注入：恒返回空 schema\n    return json.loads("),
    # 把字面量名单改成空列表 —— 模拟「黑名单被清空」，此时若不硬编码数量断言，
    # 6 个字段的逐个核对会空转、断言恒真（本单 I09 首轮就是这样 MISSED 的）。
    "BLIND_FACTS": (
        '    FACT_LITERAL = ["activity_time", "contract_no", "ticket_no", "amount", "fee", "price"]',
        "    FACT_LITERAL = []  # 注入：黑名单被清空"),
    "BLIND_VALIDATE": (
        "def validate(instance, schema):\n    \"\"\"内置校验：返回 (ok, errors)。\"\"\"",
        "def validate(instance, schema):\n    \"\"\"内置校验：返回 (ok, errors)。\"\"\"\n    return True, []  # 注入：恒通过"),
}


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


def _run(root):
    """跑 verify。★ 不跑 gen：注入改的就是产物，先 gen 会把注入覆盖掉。"""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", AGENT_SKIP_SHOTS="1")
    env.pop("CLAWHUNT_REQUIRE_BROWSER", None)
    r = subprocess.run([sys.executable, os.path.join("tools", "verify.py")], cwd=root, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (r.stdout or "").strip().splitlines()
    fails = [l for l in lines if l.startswith("[FAIL]")]
    return r.returncode, (fails[:1] or lines[-1:]), len(fails)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    before = _sha_tree(root)

    tmp = tempfile.mkdtemp(prefix="inj_")
    base = os.path.join(tmp, "base")
    shutil.copytree(root, base, ignore=shutil.ignore_patterns(
        "__pycache__", "*.zip", "report", ".pytest_cache", ".git"))
    rc, tail, nf = _run(base)
    ok = rc == 0
    print("[%s] 原件必须全绿 rc=%d%s" % ("OK" if ok else "FAIL", rc, "" if ok else "  " + str(tail)))
    bad = 0 if ok else 1
    invalid = 0

    for iid, desc, rel, how, arg, kind in INJECTIONS:
        d2 = tempfile.mkdtemp(prefix="inj1_")
        cand = os.path.join(d2, "c")
        shutil.copytree(root, cand, ignore=shutil.ignore_patterns(
            "__pycache__", "*.zip", "report", ".pytest_cache", ".git"))
        fp = os.path.join(cand, rel.replace("/", os.sep))
        changed = False

        if how == "d":
            if os.path.exists(fp):
                os.remove(fp)
                changed = True
        elif how == "z":
            if os.path.exists(fp):
                raw = open(fp, "rb").read()[:int(arg)]
                open(fp, "wb").write(raw)
                changed = os.path.getsize(fp) == int(arg)
        elif how == "t":
            old, new = PATCH[arg]
            if os.path.exists(fp):
                src = open(fp, encoding="utf-8").read()
                if old in src:
                    open(fp, "w", encoding="utf-8", newline="\n").write(src.replace(old, new, 1))
                    changed = True

        if not changed:
            print("[INVALID] %s %s -> 注入没生效（锚点未命中或文件不存在）" % (iid, desc))
            invalid += 1
            continue

        rc, tail, nf = _run(cand)
        caught = rc != 0
        strong = caught and nf > 0
        print("[%s] %s %s -> %s  %s"
              % (" OK " if strong else ("WEAK" if caught else "FAIL"), iid, desc,
                 "被抓到（%d 条 FAIL）" % nf if strong else ("仅非零退出" if caught else "未被抓到"),
                 (tail[0][:88] if tail else "")))
        bad += 0 if strong else 1

    after = _sha_tree(root)
    same = before == after
    diff = sorted(set(before) ^ set(after)) or [k for k in before if before.get(k) != after.get(k)]
    print("[%s] 交付树只读校验（注入全程不得改动交付树）差异=%d %s"
          % (" OK " if same else "FAIL", len(diff), diff[:5]))
    bad += 0 if same else 1

    print("INJECT SUMMARY  抓到 %d/%d，未抓 %d，失效 %d"
          % (len(INJECTIONS) - bad, len(INJECTIONS), bad, invalid))
    return 0 if (bad == 0 and invalid == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
