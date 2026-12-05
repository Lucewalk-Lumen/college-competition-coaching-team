#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gates.py — college-competition-coaching-team 包级门禁（零第三方依赖）。

**只做平台与工程相关的 11 项检查**（随包交付）；知识内容类检查（kb-* 共 10 项）已在
三轮重构中整体迁出至 run 目录 `04-门禁/gates_dev.py`——那是开发期工具，**不随包交付**。
  composition  成员 agent 结构六要素（角色定义/擅长领域/分析框架/数据获取/结构化输出/回传要求）
  length       主文件 <= 18000 字符（平台注入上限口径，CRLF 计 2）
  shard        plugin.json 声明的 agents/skills 条目在磁盘存在（C005）
  avatar       头像可达且 >= 10240 字节（防占位图顶替）
  deadlink     md 链接 + 包内路径引用无死链
  traversal    无本机绝对路径泄露（/Users/、C:\\Users\\、/home/）
  exec         scripts/*.py 可编译且 CLI --help 冒烟
  manifest     九项硬指标（displayDescription CJK 40-50、tags=3、quickPrompts=3、
               defaultInitPrompt==quickPrompts[0]、expertType=team、members 字段白名单、
               categoryId 枚举、plugin==name==顶层目录名、四向一致性）
  file-hygiene 包内不得有 __pycache__ / *.pyc / *.pyo / .DS_Store / *.tmp / *.bak /
               探针脚本（probe_*.py）/ 编辑器临时文件（*.swp、*~）。门禁自身与所有
               py_compile 调用一律用 cfile 指向临时目录，不往包内写字。
  four-way     plugin.json / README / CHANGELOG / 实际结构（版本·成员·技能·TM 总数）
  topic-cover  逐文件主题覆盖（防绕过加固，R1）：knowledge/ 与 skills/*/references/
               的每个内容文件须含其声明的领域关键词集合（文件→最小关键词集映射，各须
               命中）——「整份换成废话 + 合格结构 + 精确体量自述」的替换必缺领域词而判红。
               关键词为主题域词，不含规则数值（守零数值纪律）。

退出码：0 = 无 WARN 且无 FAIL；1 = 仅 WARN；2 = 有 FAIL
包根前置校验：必须是目录，且含 .codebuddy-plugin/plugin.json，否则干净退出（不抛异常栈，
              不扫父目录）。
--self-test   表驱动绿红双证：好包必 PASS；11 项平台门禁各至少 1 例注入，逐例在独立
              临时副本上跑，覆盖 composition / length / shard / avatar / deadlink /
              traversal / exec / manifest / file-hygiene / four-way / topic-coverage，
              逐例打印 PASS/FAIL。
--check-urls  可选：对 knowledge/*.md 中外源 URL 做存活探测（仅打印报告，不并入
              默认门禁、不影响退出码；403/412 等按"疑似反爬"判 WARN，浏览器通常可达）。

内容质量（知识文件结构 / 残留引用 / 锚点 / 出处索引 / 规则数值 / 案例条数等）由
`04-门禁/gates_dev.py --self-test` 在开发期校验，不属本脚本职责。
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

LENGTH_WARN_LIMIT = 18000
AVATAR_MIN_BYTES = 10240
MEMBERS_ALLOWED_FIELDS = ("id", "name", "profession", "avatar", "role")
CATEGORY_IDS = [
    "01-ProductDesign", "02-Engineering", "03-GameSpatial", "04-DataAI",
    "05-MarketingGrowth", "06-ContentCreative", "07-SalesCommerce",
    "08-FinanceInvestment", "09-OperationsHR", "10-ProjectQuality",
    "11-SecurityCompliance", "12-IndustryConsultant", "13-TencentZone",
    "14-WorldWise", "15-Education",
]
COMPOSITION_ELEMENTS = ["角色定义", "擅长领域", "分析框架", "数据获取", "结构化输出", "回传要求"]
TM_DECL_RE = re.compile(r"TM1\s*[–\-—]\s*TM(\d+)")
TM_HEAD_RE = re.compile(r"^##\s+(TM\d+)", re.M)
# file-hygiene：包内残留物（编译缓存 / 系统垃圾 / 临时 / 备份 / 编辑器交换文件）
HYGIENE_NAME_RES = re.compile(
    r"(?:^|\.)(?:pyc|pyo|pyd)$|^\.DS_Store$|\.tmp$|\.bak$|\.orig$|\.swp$|\.swo$|~$|\.rej$")
HYGIENE_PROBE_RE = re.compile(r"^probe_.*\.py$")
# G004：报文/变异串里的 emoji 一律用码点构造，本文件不得出现 emoji 字面量
_ROCKET = chr(0x1F680)
# R1 主题覆盖映射：文件 -> 最小领域关键词集（每词须命中；缺任一词即红）。
# 词为主题域词（赛事名/方法词/结构词），不含规则数值。覆盖 knowledge/ 内容文件与
# skills/*/references/ 分片，共 15 个。
TOPIC_KEYWORDS = {
    "knowledge/README.md": ("知识库", "导航", "标注"),
    "knowledge/cases.md": ("案例", "赛道", "匿名化"),
    "knowledge/ocr_corpus.md": ("OCR", "语料", "字符数"),
    "knowledge/reviews.md": ("评审", "出处索引", "现查"),
    "knowledge/templates.md": ("模板", "已验证", "TM"),
    "knowledge/tracks.md": ("赛道", "赛章", "现查"),
    "skills/ccc-competition-scoring/references/chuangxin-dasai-pingshen.md":
        ("中国国际大学生创新大赛", "赛道", "评审"),
    "skills/ccc-competition-scoring/references/tiaozhanbei-datiao-pingshen.md":
        ("挑战杯", "大挑", "评审"),
    "skills/ccc-competition-scoring/references/tiaozhanbei-xiaotiao-pingshen.md":
        ("挑战杯", "小挑", "评审"),
    "skills/ccc-journey/references/01-stage-router.md": ("S0", "诊断", "大创"),
    "skills/ccc-journey/references/02-rules.md": ("规则", "现查", "大创"),
    "skills/ccc-journey/references/03-topic.md": ("选题", "立项", "大创"),
    "skills/ccc-journey/references/04-proposal.md": ("申报书", "TM", "大创"),
    "skills/ccc-journey/references/05-defense.md": ("答辩", "结题", "大创"),
    "skills/ccc-journey/references/06-document-review.md": ("审阅", "评审表", "申报书"),
}


def _scan_md_files(pkg):
    """全包 md 文件相对路径清单（README/CHANGELOG + agents/skills/knowledge）。"""
    out = []
    for rel in ("README.md", "CHANGELOG.md"):
        fp = os.path.join(pkg, rel)
        if os.path.exists(fp):
            out.append(rel)
    for sub in ("agents", "skills", "knowledge"):
        d = os.path.join(pkg, sub)
        if not os.path.isdir(d):
            continue
        for root, _dirs, files in os.walk(d):
            for f in sorted(files):
                if f.endswith(".md"):
                    out.append(os.path.relpath(os.path.join(root, f), pkg).replace(os.sep, "/"))
    return sorted(set(out))


def _pkg_root_from_script():
    # scripts/ 的上一级即包根
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _plugin_path(pkg):
    return os.path.join(pkg, ".codebuddy-plugin", "plugin.json")


def _load_plugin(pkg):
    p = _plugin_path(pkg)
    if not os.path.exists(p):
        return None, "plugin.json 缺失"
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh), None
    except Exception as e:  # noqa: BLE001
        return None, "plugin.json 解析失败: %s" % e


def _heading_hit(txt, element):
    return any(re.match(r"^#{1,6}\s*" + re.escape(element), line) for line in txt.splitlines())


# --------------------------------------------------------------------------- composition
def check_composition(pkg):
    ok, warn, fail = [], [], []
    d, err = _load_plugin(pkg)
    if d is None:
        fail.append("composition: %s" % err)
        return ok, warn, fail
    lead = d.get("teamInfo", {}).get("leadAgent") or d.get("agentName")
    members = [m.get("id") for m in d.get("members", [])]
    adir = os.path.join(pkg, "agents")
    bad = 0
    for mid in members:
        if mid == lead:
            continue
        fp = os.path.join(adir, "%s.md" % mid)
        if not os.path.exists(fp):
            fail.append("composition: 成员文件缺失 %s.md" % mid)
            bad += 1
            continue
        with open(fp, encoding="utf-8", errors="ignore") as fh:
            txt = fh.read()
        miss = [e for e in COMPOSITION_ELEMENTS if e not in txt]
        if miss:
            fail.append("composition: %s.md 缺结构要素 %s" % (mid, miss))
            bad += 1
        else:
            ok.append("composition: %s.md 六要素齐全（lead 豁免）" % mid)
    if bad == 0:
        ok.append("composition: 全部成员 agent 结构六要素齐全")
    return ok, warn, fail


# --------------------------------------------------------------------------- length
def check_length(pkg):
    ok, warn, fail = [], [], []
    files = []
    adir = os.path.join(pkg, "agents")
    if os.path.isdir(adir):
        for f in sorted(os.listdir(adir)):
            if f.endswith(".md"):
                files.append(os.path.join(adir, f))
    sdir = os.path.join(pkg, "skills")
    if os.path.isdir(sdir):
        for sk in sorted(os.listdir(sdir)):
            sp = os.path.join(sdir, sk, "SKILL.md")
            if os.path.exists(sp):
                files.append(sp)
    over = 0
    for fp in files:
        with open(fp, "rb") as fh:
            data = fh.read()
        n = len(data.decode("utf-8", "replace"))
        rel = os.path.relpath(fp, pkg)
        if n > LENGTH_WARN_LIMIT:
            warn.append("length: %s 长度 %d > %d" % (rel, n, LENGTH_WARN_LIMIT))
            over += 1
        else:
            ok.append("length: %s 长度 %d" % (rel, n))
    if over:
        fail.append("length: %d 个文件超长" % over)
    else:
        ok.append("length: 全部文件 <= %d" % LENGTH_WARN_LIMIT)
    return ok, warn, fail


# --------------------------------------------------------------------------- shard
def check_shard(pkg):
    ok, warn, fail = [], [], []
    d, err = _load_plugin(pkg)
    if d is None:
        fail.append("shard: %s" % err)
        return ok, warn, fail
    missing = 0
    for a in d.get("agents", []):
        if os.path.exists(os.path.join(pkg, a)):
            ok.append("shard: agents 条目存在 %s" % a)
        else:
            fail.append("shard: agents 条目缺失 %s" % a)
            missing += 1
    for s in d.get("skills", []):
        if os.path.isdir(os.path.join(pkg, s)):
            ok.append("shard: skills 条目存在 %s" % s)
        else:
            fail.append("shard: skills 条目缺失 %s" % s)
            missing += 1
    if not missing:
        ok.append("shard: 清单条目全部存在")
    return ok, warn, fail


# --------------------------------------------------------------------------- avatar
def check_avatar(pkg):
    ok, warn, fail = [], [], []
    d, err = _load_plugin(pkg)
    if d is None:
        fail.append("avatar: %s" % err)
        return ok, warn, fail
    refs = []
    if d.get("avatar"):
        refs.append(("顶层 avatar", d["avatar"]))
    for m in d.get("members", []):
        if m.get("avatar"):
            refs.append((m.get("id"), m["avatar"]))
        else:
            fail.append("avatar: 成员 %s 未声明 avatar" % m.get("id"))
    n_ok = 0
    for who, rel in refs:
        fp = os.path.join(pkg, rel)
        if not os.path.exists(fp):
            fail.append("avatar: 断链/缺失 %s -> %s" % (who, rel))
            continue
        sz = os.path.getsize(fp)
        if sz < AVATAR_MIN_BYTES:
            fail.append("avatar: %s -> %s 体积 %dB < %dB（疑似占位图）" % (who, rel, sz, AVATAR_MIN_BYTES))
            continue
        n_ok += 1
    if n_ok == len(refs) and not fail:
        ok.append("avatar: %d 个头像全部可达且 >= %dB" % (n_ok, AVATAR_MIN_BYTES))
    return ok, warn, fail


# --------------------------------------------------------------------------- deadlink
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
CODE_RE = re.compile(r"`([^`\n]+?)`")
CODE_EXT = (".py", ".md", ".json", ".yaml", ".yml", ".html", ".htm", ".sh",
            ".csv", ".tsv", ".txt", ".png", ".jpg", ".js", ".svg")
PKG_PREFIXES = ("scripts/", "skills/", "knowledge/", "agents/", "avatars/",
                "assets/", ".codebuddy-plugin/")


def _resolve(pkg, md_path, ref):
    if ref.startswith(("http://", "https://", "#", "mailto:")):
        return "external"
    ref = ref.split("#")[0].split("?")[0]
    if not ref:
        return "external"
    for b in (pkg, os.path.dirname(md_path), os.path.dirname(os.path.dirname(md_path))):
        cand = os.path.normpath(os.path.join(b, ref))
        if os.path.exists(cand):
            return cand
    return None


def check_deadlink(pkg):
    ok, warn, fail = [], [], []
    n_link = n_code = 0
    broken = []
    for root, _dirs, files in os.walk(pkg):
        if ".git" in root or "__pycache__" in root:
            continue
        for f in files:
            if not f.endswith(".md"):
                continue
            fp = os.path.join(root, f)
            with open(fp, encoding="utf-8", errors="ignore") as fh:
                txt = fh.read()
            for m in LINK_RE.finditer(txt):
                n_link += 1
                if _resolve(pkg, fp, m.group(1)) is None:
                    broken.append("死链 %s: (%s)" % (os.path.relpath(fp, pkg), m.group(1)))
            for m in CODE_RE.finditer(txt):
                ref = m.group(1).strip()
                if (not ref or " " in ref or "/" not in ref or not ref.startswith(PKG_PREFIXES)
                        or not ref.endswith(CODE_EXT) or any(c in ref for c in "*?<>")):
                    continue
                n_code += 1
                if _resolve(pkg, fp, ref) is None:
                    broken.append("悬空路径 %s: `%s`" % (os.path.relpath(fp, pkg), ref))
    ok.append("deadlink: 检查 %d 个 md 链接 + %d 个路径引用, 死链 %d" % (n_link, n_code, len(broken)))
    for b in broken:
        fail.append("deadlink: %s" % b)
    if broken:
        fail.append("deadlink: %d 处死链" % len(broken))
    return ok, warn, fail


# --------------------------------------------------------------------------- traversal
ABS = re.compile(r"(/Users/[A-Za-z0-9][^ \"'\t\n\r]*"
                 r"|C:\\\\Users\\\\[A-Za-z0-9][^ \"'\t\n\r]*"
                 r"|/home/[A-Za-z0-9][^ \"'\t\n\r]*)")
TRAVERSAL_EXT = (".json", ".yaml", ".yml", ".py", ".js", ".sh", ".html", ".htm",
                 ".md", ".txt", ".csv", ".tsv", ".toml", ".cfg", ".ini", ".R")


def check_traversal(pkg):
    ok, warn, fail = [], [], []
    n, hits = 0, []
    for root, _dirs, files in os.walk(pkg):
        if ".git" in root or "__pycache__" in root:
            continue
        for f in files:
            if not f.endswith(TRAVERSAL_EXT):
                continue
            fp = os.path.join(root, f)
            n += 1
            with open(fp, encoding="utf-8", errors="ignore") as fh:
                txt = fh.read()
            for m in ABS.finditer(txt):
                hits.append("%s: %s" % (os.path.relpath(fp, pkg), m.group(1)))
    if hits:
        for h in hits:
            fail.append("traversal: 本机绝对路径 %s" % h)
        fail.append("traversal: %d 处绝对路径泄露" % len(hits))
    else:
        ok.append("traversal: 扫描 %d 个文本文件，无本机绝对路径泄露" % n)
    return ok, warn, fail


# --------------------------------------------------------------------------- exec
_CLI_HINT = re.compile(r"argparse|--help|--self-test|[\"']-h[\"']")


def check_exec(pkg):
    ok, warn, fail = [], [], []
    sd = os.path.join(pkg, "scripts")
    if not os.path.isdir(sd):
        ok.append("exec: 未发现脚本")
        return ok, warn, fail
    import py_compile
    tmpd = tempfile.mkdtemp(prefix="ccc_gates_")
    n_c = n_h = 0
    try:
        for f in sorted(os.listdir(sd)):
            if not f.endswith(".py"):
                continue
            fp = os.path.join(sd, f)
            rel = os.path.relpath(fp, pkg)
            try:
                py_compile.compile(fp, cfile=os.path.join(tmpd, f + ".pyc"), doraise=True)
                n_c += 1
            except py_compile.PyCompileError as e:
                fail.append("exec: %s 编译失败: %s" % (rel, getattr(e, "msg", e)))
                continue
            with open(fp, encoding="utf-8", errors="ignore") as fh:
                src = fh.read()
            if not _CLI_HINT.search(src):
                continue
            try:
                r = subprocess.run([sys.executable, fp, "--help"], capture_output=True,
                                   text=True, timeout=30)
            except subprocess.TimeoutExpired:
                fail.append("exec: %s --help 超时" % rel)
                continue
            if r.returncode != 0:
                tail = (r.stderr or r.stdout or "").strip().splitlines()
                fail.append("exec: %s --help 退出码 %d: %s" % (rel, r.returncode, tail[-1] if tail else ""))
                continue
            n_h += 1
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    if not fail:
        ok.append("exec: %d 个脚本可编译，%d 个 CLI --help 冒烟通过" % (n_c, n_h))
    return ok, warn, fail


# --------------------------------------------------------------------------- manifest (九项硬指标)
def _cjk_count(s):
    n = 0
    for ch in s:
        if ("\u4e00" <= ch <= "\u9fff") or ("\u3000" <= ch <= "\u303f") or ("\uff00" <= ch <= "\uffef"):
            n += 1
        else:
            nm = unicodedata.name(ch, "")
            if "CJK" in nm or "IDEOGRAPHIC" in nm:
                n += 1
    return n


def check_manifest(pkg):
    ok, warn, fail = [], [], []
    d, err = _load_plugin(pkg)
    if d is None:
        fail.append("manifest: %s" % err)
        return ok, warn, fail
    # plugin == name == 顶层目录名（用 abspath 归一，修 `.` 实参导致 basename=='.' 的假红）
    top = os.path.basename(os.path.abspath(pkg))
    if d.get("plugin") == d.get("name") == top:
        ok.append("manifest: plugin==name==目录名 (%s)" % top)
    else:
        fail.append("manifest: plugin/name/目录名 不一致: %s / %s / %s"
                    % (d.get("plugin"), d.get("name"), top))
    # expertType team
    if d.get("expertType") == "team":
        ok.append("manifest: expertType=team")
    else:
        fail.append("manifest: expertType 非 team")
    # displayDescription.zh CJK 40-50
    dd = (d.get("displayDescription") or {}).get("zh", "")
    c = _cjk_count(dd)
    if 40 <= c <= 50:
        ok.append("manifest: displayDescription.zh CJK=%d（40-50）" % c)
    else:
        fail.append("manifest: displayDescription.zh CJK=%d，须在 40-50" % c)
    # tags 3 / quickPrompts 3
    tags = d.get("tags", [])
    qp = d.get("quickPrompts", [])
    if len(tags) == 3:
        ok.append("manifest: tags 数量=3")
    else:
        fail.append("manifest: tags 数量=%d（须 3）" % len(tags))
    if len(qp) == 3:
        ok.append("manifest: quickPrompts 数量=3")
    else:
        fail.append("manifest: quickPrompts 数量=%d（须 3）" % len(qp))
    # defaultInitPrompt.zh == quickPrompts[0].zh
    dip = (d.get("defaultInitPrompt") or {}).get("zh", "")
    qp0 = qp[0].get("zh", "") if qp else ""
    if dip and dip == qp0:
        ok.append("manifest: defaultInitPrompt == quickPrompts[0]")
    else:
        fail.append("manifest: defaultInitPrompt 未等于 quickPrompts[0]")
    # categoryId 枚举
    if d.get("categoryId") in CATEGORY_IDS:
        ok.append("manifest: categoryId=%s（枚举内）" % d.get("categoryId"))
    else:
        fail.append("manifest: categoryId=%s 不在枚举" % d.get("categoryId"))
    # members 字段白名单
    bad_fields = []
    for m in d.get("members", []):
        extra = [k for k in m.keys() if k not in MEMBERS_ALLOWED_FIELDS]
        if extra:
            bad_fields.append("%s:%s" % (m.get("id"), extra))
    if bad_fields:
        fail.append("manifest: members 含非白名单字段 %s" % bad_fields)
    else:
        ok.append("manifest: members 字段均为白名单")
    # 四向一致性：members id <-> agents/{id}.md <-> frontmatter name
    adir = os.path.join(pkg, "agents")
    for m in d.get("members", []):
        mid = m.get("id")
        fp = os.path.join(adir, "%s.md" % mid)
        if not os.path.exists(fp):
            fail.append("manifest: 成员 %s 无 agents/%s.md" % (mid, mid))
            continue
        with open(fp, encoding="utf-8", errors="ignore") as fh:
            head = fh.read(600)
        fm = re.search(r"^name:\s*([A-Za-z0-9_\-]+)\s*$", head, re.MULTILINE)
        if fm and fm.group(1) == mid:
            ok.append("manifest: 成员 %s 四向一致" % mid)
        else:
            fail.append("manifest: 成员 %s frontmatter name 不一致" % mid)
    # teamInfo.leadAgent == members[0].id == agentName
    lead = d.get("teamInfo", {}).get("leadAgent")
    m0 = d.get("members", [{}])[0].get("id")
    an = d.get("agentName")
    if lead == m0 == an:
        ok.append("manifest: leadAgent==members[0]==agentName (%s)" % lead)
    else:
        fail.append("manifest: leadAgent/members[0]/agentName 不一致")
    return ok, warn, fail


# --------------------------------------------------------------------------- four-way
def check_four_way(pkg):
    """plugin.json / README.md / CHANGELOG.md / 实际结构 四方一致（版本/成员/技能/TM 总数）。"""
    ok, warn, fail = [], [], []
    d, err = _load_plugin(pkg)
    if d is None:
        fail.append("four-way: %s" % err)
        return ok, warn, fail
    ver = d.get("version", "")
    readme = ""
    fp = os.path.join(pkg, "README.md")
    if os.path.exists(fp):
        with open(fp, encoding="utf-8", errors="ignore") as fh:
            readme = fh.read()
    else:
        fail.append("four-way: README.md 缺失")
    clog = ""
    fp = os.path.join(pkg, "CHANGELOG.md")
    if os.path.exists(fp):
        with open(fp, encoding="utf-8", errors="ignore") as fh:
            clog = fh.read()
    else:
        fail.append("four-way: CHANGELOG.md 缺失")
    # 版本
    if ver and ver in readme:
        ok.append("four-way: 版本 %s 见 README" % ver)
    else:
        fail.append("four-way: 版本 %s 未见于 README.md" % ver)
    sec_re = re.compile(r"^##\s*" + re.escape(ver) + r"(?:\s+版本发布\s*\U0001F680\((\d{4}-\d{2}-\d{2})\))?\s*$",
                        re.MULTILINE)
    m = sec_re.search(clog) if ver else None
    if not m:
        fail.append("four-way: CHANGELOG.md 缺 '## %s' 版本节" % ver)
    elif m.group(1) is None:
        ok.append("four-way: 版本 %s 见 CHANGELOG（## %s 节）" % (ver, ver))
    else:
        date_s = m.group(1)
        try:
            datetime.date(int(date_s[:4]), int(date_s[5:7]), int(date_s[8:10]))
        except ValueError:
            fail.append("four-way: CHANGELOG.md '## %s' 版本节日期 %s 不合法（须为真实日历日期，"
                        "如 %s 版本发布(2026-12-05)）" % (ver, date_s, ver))
        else:
            ok.append("four-way: 版本 %s 见 CHANGELOG（## %s 版本发布(%s)）" % (ver, ver, date_s))
    # 成员数
    members = d.get("members", [])
    adir = os.path.join(pkg, "agents")
    n_agents = len([f for f in os.listdir(adir) if f.endswith(".md")]) if os.path.isdir(adir) else 0
    if len(members) == n_agents:
        ok.append("four-way: 成员数 %d == agents/*.md %d" % (len(members), n_agents))
    else:
        fail.append("four-way: 成员数 %d != agents/*.md %d" % (len(members), n_agents))
    # 技能数
    sdir = os.path.join(pkg, "skills")
    n_skills = len([x for x in os.listdir(sdir) if os.path.isdir(os.path.join(sdir, x))]) if os.path.isdir(sdir) else 0
    if len(d.get("skills", [])) == n_skills:
        ok.append("four-way: 技能数 %d == skills/ 目录 %d" % (len(d.get("skills", [])), n_skills))
    else:
        fail.append("four-way: 技能数 %d != skills/ 目录 %d" % (len(d.get("skills", [])), n_skills))
    # TM 总数 = templates.md 实存 = 各处声明
    tpl = os.path.join(pkg, "knowledge", "templates.md")
    actual = 0
    if os.path.exists(tpl):
        with open(tpl, encoding="utf-8", errors="ignore") as fh:
            actual = len(set(TM_HEAD_RE.findall(fh.read())))
    decls = {}
    for rel in _scan_md_files(pkg):
        with open(os.path.join(pkg, rel), encoding="utf-8", errors="ignore") as fh:
            for m in TM_DECL_RE.finditer(fh.read()):
                decls.setdefault(int(m.group(1)), []).append(rel)
    if actual and set(decls) == {actual}:
        ok.append("four-way: TM 总数实存 %d == 声明 %s（%d 处文件）"
                  % (actual, sorted(decls), len(set(sum(decls.values(), [])))))
    else:
        fail.append("four-way: TM 总数不一致——templates.md 实存 %d，各处声明 %s"
                    % (actual, sorted(decls)))
    return ok, warn, fail


# --------------------------------------------------------------------------- file-hygiene
def check_file_hygiene(pkg):
    """包内不得残留编译缓存 / 临时文件 / 探针脚本（实测盲区：误跑 py_compile 就造出 .pyc）。"""
    ok, warn, fail = [], [], []
    hits = []
    n_scan = 0
    for root, dirs, files in os.walk(pkg):
        dirs[:] = [d for d in dirs if d != ".git"]
        for d in list(dirs):
            if d == "__pycache__":
                hits.append(os.path.relpath(os.path.join(root, d), pkg))
                dirs.remove(d)
        for f in files:
            n_scan += 1
            rel = os.path.relpath(os.path.join(root, f), pkg)
            if HYGIENE_NAME_RES.search(f) or HYGIENE_PROBE_RE.match(f):
                hits.append(rel)
    if hits:
        for h in sorted(set(hits)):
            fail.append("file-hygiene: 包内残留物 %s（编译缓存/临时文件/探针不得随包发布）" % h)
        fail.append("file-hygiene: 共 %d 处残留" % len(set(hits)))
    else:
        ok.append("file-hygiene: 扫描 %d 个文件，无 __pycache__/*.pyc/临时文件/探针残留" % n_scan)
    return ok, warn, fail


# --------------------------------------------------------------------------- topic-coverage (R1)
def check_topic_coverage(pkg):
    """逐文件主题覆盖：每个登记的内容文件须含其声明关键词集中的每一个词。

    防绕过逻辑：把知识文件整份换成「合格结构 + 精确体量自述」的废话时，结构类检查
    （length/deadlink/four-way）与自述可伪造，但领域词无法凭空命中——缺词即判红。
    """
    ok, warn, fail = [], [], []
    n_bad = 0
    for rel, kws in sorted(TOPIC_KEYWORDS.items()):
        fp = os.path.join(pkg, rel)
        if not os.path.exists(fp):
            fail.append("topic-coverage: 文件缺失 %s（登记于主题映射表）" % rel)
            n_bad += 1
            continue
        with open(fp, encoding="utf-8", errors="ignore") as fh:
            txt = fh.read()
        missing = [k for k in kws if k not in txt]
        if missing:
            for w in missing:
                fail.append("topic-coverage: %s 主题覆盖缺失：%s" % (rel, w))
            fail.append("topic-coverage: %s 缺 %d/%d 个领域词" % (rel, len(missing), len(kws)))
            n_bad += 1
        else:
            ok.append("topic-coverage: %s 领域词全命中（%d/%d）" % (rel, len(kws), len(kws)))
    if n_bad == 0:
        ok.append("topic-coverage: %d 个内容文件主题覆盖全部通过" % len(TOPIC_KEYWORDS))
    return ok, warn, fail


# --------------------------------------------------------------------------- urls（可选报告）
URL_RE = re.compile(r"""https?://[^\s)\]>"'』」）】]+""")
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml,*/*;q=0.8"}
ANTI_CRAWL = {403, 406, 412, 429, 503, 999}


def _probe_url(url, timeout=8):
    import urllib.error
    import urllib.request
    try:
        req = urllib.request.Request(url, method="HEAD", headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        if e.code == 405:  # 不支持 HEAD → 改用 ranged GET
            try:
                req2 = urllib.request.Request(url, headers=dict(UA, Range="bytes=0-0"))
                with urllib.request.urlopen(req2, timeout=timeout) as r2:
                    return r2.status
            except urllib.error.HTTPError as e2:
                return e2.code
            except Exception:
                return None
        return e.code
    except Exception:
        return None


def report_urls(pkg):
    """可选报告：knowledge/*.md 中外源 URL 存活探测。只打印，不影响退出码。"""
    kdir = os.path.join(pkg, "knowledge")
    urls = []
    if os.path.isdir(kdir):
        for f in sorted(os.listdir(kdir)):
            if not f.endswith(".md"):
                continue
            with open(os.path.join(kdir, f), encoding="utf-8", errors="ignore") as fh:
                txt = fh.read()
            for m in URL_RE.finditer(txt):
                u = m.group(0).rstrip(".,;、")
                if u not in urls:
                    urls.append(u)
    print("=" * 60)
    print("gates.py --check-urls · 外源 URL 存活报告（仅报告，不影响退出码）")
    print("  注：脚本探测存在客户端指纹误差（部分站点对非浏览器返回 403/404）；")
    print("      DEAD/WARN 条目建议以浏览器复核为准后再处置。")
    if not urls:
        print("  [INFO] knowledge/ 未发现外源 URL")
        print("=" * 60)
        return
    n_ok = n_warn = n_dead = 0
    for u in urls:
        code = _probe_url(u)
        if code is not None and 200 <= code < 400:
            n_ok += 1
            print("  [OK]   %s -> %s" % (code, u))
        elif code in ANTI_CRAWL:
            n_warn += 1
            print("  [WARN] %s -> %s（疑似反爬/限流，浏览器通常可达）" % (code, u))
        elif code in (404, 410):
            n_dead += 1
            print("  [DEAD] %s -> %s（建议复核或移除）" % (code, u))
        else:
            n_warn += 1
            print("  [WARN] %s -> %s（网络不可达或超时）" % (code if code is not None else "ERR", u))
    print("-" * 60)
    print("  合计 %d：OK=%d WARN=%d DEAD=%d" % (len(urls), n_ok, n_warn, n_dead))
    print("=" * 60)


ALL_CHECKS = [
    ("manifest", check_manifest),
    ("composition", check_composition),
    ("length", check_length),
    ("shard", check_shard),
    ("avatar", check_avatar),
    ("deadlink", check_deadlink),
    ("traversal", check_traversal),
    ("exec", check_exec),
    ("four-way", check_four_way),
    ("file-hygiene", check_file_hygiene),
    ("topic-coverage", check_topic_coverage),
]


def run_all(pkg):
    ok, warn, fail = [], [], []
    for _name, fn in ALL_CHECKS:
        o, w, f = fn(pkg)
        ok.extend(o)
        warn.extend(w)
        fail.extend(f)
    return ok, warn, fail


def _print_report(ok, warn, fail):
    print("=" * 60)
    print("gates.py · OK=%d WARN=%d FAIL=%d" % (len(ok), len(warn), len(fail)))
    for m in ok:
        print("  [OK]   %s" % m)
    for m in warn:
        print("  [WARN] %s" % m)
    for m in fail:
        print("  [FAIL] %s" % m)
    print("=" * 60)


def _pkg_precheck(pkg):
    """包根合法性前置校验。返回错误串（None = 通过）。

    必须在任何 os.walk 之前跑：否则 `gates.py /etc` 会在无权限目录上抛 PermissionError
    异常栈（栈内暴露本机绝对路径），`gates.py ../` 会去扫父目录报出上千条噪声 FAIL。
    """
    if not os.path.isdir(pkg):
        return "包根不是目录：%s" % pkg
    if not os.access(pkg, os.R_OK | os.X_OK):
        return "包根不可读或不可进入：%s" % pkg
    if not os.path.exists(_plugin_path(pkg)):
        return ("包根缺 .codebuddy-plugin/plugin.json，看起来不是专家包目录：%s"
                "（请在包根或其父目录下执行，勿指向 /、/etc 或包的上级目录）" % pkg)
    return None


def _self_test(pkg):
    """表驱动绿红双证：每例在独立临时副本上注入，逐例判「期望门禁是否真的报红」。"""
    print("--- self-test（表驱动绿红双证，平台 11 项）---")
    o, w, f = run_all(pkg)
    green = (not f)
    print("  [绿证] 原包 FAIL=%d -> %s" % (len(f), "PASS" if green else "FAIL"))

    cases = _self_test_cases(pkg)
    n_pass = 0
    for cid, desc, mutate, expect in cases:
        tmp = tempfile.mkdtemp(prefix="ccc_selftest_")
        tp = os.path.join(tmp, os.path.basename(os.path.abspath(pkg)))
        try:
            shutil.copytree(pkg, tp)
            mutate(tp)
            _o, _w, rf = run_all(tp)
            hit = [m for m in rf if m.startswith(expect + ":")]
            okc = bool(hit)
            print("  [%s] %-14s %-22s 期望 %s -> FAIL=%d%s"
                  % ("PASS" if okc else "FAIL", cid, desc, expect, len(rf),
                     "" if okc else "（未命中期望门禁）"))
            if okc:
                n_pass += 1
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    total = len(cases)
    print("  self-test: %s（%d/%d 例判红命中，绿证 %s）"
          % ("PASS" if (green and n_pass == total) else "FAIL",
             n_pass, total, "PASS" if green else "FAIL"))
    return 0 if (green and n_pass == total) else 2


def _self_test_cases(pkg):
    """12 例注入表：(编号, 说明, 变异函数, 期望报红的门禁名)。覆盖平台 11 项门禁各 >=1 例。"""

    def m_member(tp):
        d, _ = _load_plugin(tp)
        lead = (d.get("teamInfo", {}) or {}).get("leadAgent") or d.get("agentName")
        for m in d.get("members", []):
            if m.get("id") != lead:
                os.remove(os.path.join(tp, "agents", "%s.md" % m["id"]))
                return

    def m_length(tp):
        _append(tp, "skills/competition-kb/SKILL.md", "\n" + ("超长注入" * 5000))

    def m_shard(tp):
        shutil.rmtree(os.path.join(tp, "skills", "ccc-review-board"))

    def m_avatar(tp):
        with open(os.path.join(tp, "avatars", "ccc-planner.png"), "wb") as fh:
            fh.write(b"\x00" * 16)

    def m_deadlink(tp):
        _append(tp, "README.md", "\n[死链示例](knowledge/does-not-exist.md)\n")

    def m_traversal(tp):
        # 注入串用拼接构造：避免本脚本源码里出现字面绝对路径而自触发 traversal 门禁
        _append(tp, "README.md", "\n调试路径 /" + "Users/nobody/secret.txt\n")

    def m_exec(tp):
        _append(tp, "scripts/gates.py", "\ndef broken(:\n")

    def m_manifest(tp):
        _sub(tp, ".codebuddy-plugin/plugin.json",
             '"categoryId": "15-Education"', '"categoryId": "99-Nope"')

    def m_fourway(tp):
        _sub(tp, ".codebuddy-plugin/plugin.json",
             '"version": "1.1.0"', '"version": "1.2.0"')

    def m_fourway_bad_date(tp):
        # 变异串里的 emoji 用码点构造（G004：本脚本自身不得含 emoji 字面量）
        head = "## 1.1.0 版本发布 %s(2026-12-05)" % _ROCKET
        _sub(tp, "CHANGELOG.md", head,
             head.replace("(2026-12-05)", "(2026-13-45)"))

    def m_hygiene(tp):
        d = os.path.join(tp, "scripts", "__pycache__")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "gates.cpython-311.pyc"), "wb") as fh:
            fh.write(b"\x00" * 8)

    def m_topic(tp):
        # R1 负向对照：整份换成「合格结构 + 无领域词」的废话，须被 topic-coverage 判红
        junk = ("# 占位文件\n\n本文件内容已在门禁自检中被替换为不含领域词的占位文本，"
                "用于验证主题覆盖门禁的判红能力。\n\n## 结构一\n\n"
                "占位段落文字若干，保留标题结构与体量自述，不含任何领域词。\n\n"
                "## 结构二\n\n占位段落文字若干。\n" * 20)
        with open(os.path.join(tp, "knowledge", "cases.md"), "w", encoding="utf-8") as fh:
            fh.write(junk)

    return [
        ("T00", "删一成员文件", m_member, "composition"),
        ("T01", "SKILL 注超长文本", m_length, "length"),
        ("T02", "删一技能目录", m_shard, "shard"),
        ("T03", "头像换占位小文件", m_avatar, "avatar"),
        ("T04", "README 注死链", m_deadlink, "deadlink"),
        ("T05", "README 注绝对路径", m_traversal, "traversal"),
        ("T06", "脚本注入语法错误", m_exec, "exec"),
        ("T07", "categoryId 出枚举", m_manifest, "manifest"),
        ("T08", "版本不一致", m_fourway, "four-way"),
        ("T09", "包内留 .pyc", m_hygiene, "file-hygiene"),
        ("T10", "版本节非法日历日期", m_fourway_bad_date, "four-way"),
        ("T11", "知识文件换无领域词废话", m_topic, "topic-coverage"),
    ]


def _append(tp, rel, text):
    with open(os.path.join(tp, rel), "a", encoding="utf-8") as fh:
        fh.write(text)


def _sub(tp, rel, old, new):
    fp = os.path.join(tp, rel)
    with open(fp, encoding="utf-8") as fh:
        t = fh.read()
    with open(fp, "w", encoding="utf-8") as fh:
        fh.write(t.replace(old, new, 1))


def build_parser():
    ap = argparse.ArgumentParser(
        prog="gates.py",
        description="college-competition-coaching-team 包级门禁（平台与工程 11 项）：manifest/构成/长度/清单/头像/死链/路径安全/脚本可执行性/四方一致/文件卫生/主题覆盖。内容类检查在 run 目录 04-门禁/gates_dev.py（开发期工具）。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="退出码：0=无WARN无FAIL；1=仅WARN；2=有FAIL")
    ap.add_argument("pkg", nargs="?", default=None, help="包根目录（默认脚本上级目录）")
    ap.add_argument("--self-test", action="store_true", help="绿红双证自检（平台 11 项）")
    ap.add_argument("--check-urls", action="store_true",
                    help="可选：对 knowledge/*.md 外源 URL 做存活检查（仅报告，不影响退出码）")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    pkg = args.pkg or _pkg_root_from_script()
    err = _pkg_precheck(pkg)
    if err:
        print("[FAIL] gates: %s" % err, file=sys.stderr)
        sys.exit(2)
    if args.self_test:
        rc = _self_test(pkg)
        sys.exit(rc)
    if args.check_urls:
        report_urls(pkg)
        sys.exit(0)
    ok, warn, fail = run_all(pkg)
    _print_report(ok, warn, fail)
    sys.exit(2 if fail else (1 if warn else 0))


if __name__ == "__main__":
    main()
