#!/usr/bin/env python3
"""Artex: pemeriksa bug automatik untuk SKILL.md team trading.

Guna:  python3 tools/lint_skill.py skills/*/SKILL.md
Keluar dengan kod 1 jika ada isu ERROR.
"""
import ast
import json
import re
import subprocess
import sys
import tempfile

import yaml

ERR, WARN = "ERROR", "WARN"


def check(path):
    issues = []
    add = lambda lvl, line, msg: issues.append((lvl, line, msg))
    text = open(path, encoding="utf-8").read()
    lines = text.split("\n")

    # 1. Frontmatter
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        add(ERR, 1, "frontmatter tiada / rosak")
    else:
        try:
            fm = yaml.safe_load(m.group(1))
            for k in ("name", "description"):
                if not fm.get(k):
                    add(ERR, 1, f"frontmatter tiada '{k}'")
            d = fm.get("description", "")
            if len(d) > 1024:
                add(ERR, 1, f"description {len(d)} aksara (>1024)")
            if "<" in d or ">" in d:
                add(ERR, 1, "description ada < atau >")
            folder = path.rstrip("/").split("/")[-2]
            if fm.get("name") and fm["name"] != folder:
                add(WARN, 1, f"name '{fm['name']}' != folder '{folder}'")
        except yaml.YAMLError as e:
            add(ERR, 1, f"YAML frontmatter rosak: {e}")

    # 2. Code fences
    blocks, open_at, lang = [], None, None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith("```"):
            if open_at is None:
                open_at, lang = i, s[3:].strip().lower()
            else:
                blocks.append((open_at, i, lang))
                open_at = None
    if open_at is not None:
        add(ERR, open_at, "code fence ``` tidak ditutup")

    # 3. Kod dalam blok: syntax + semakan statik
    for start, end, lang in blocks:
        code = "\n".join(lines[start:end - 1])
        if lang == "python":
            try:
                ast.parse(code)
            except SyntaxError as e:
                add(ERR, start + (e.lineno or 0), f"Python SyntaxError: {e.msg}")
                continue
            with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
                f.write(code)
            r = subprocess.run([sys.executable, "-m", "pyflakes", f.name],
                               capture_output=True, text=True)
            for out in r.stdout.splitlines():
                mm = re.match(r".*?:(\d+):(?:\d+:)?\s*(.*)", out)
                if mm:
                    msg = mm.group(2)
                    lvl = ERR if ("undefined name" in msg or "redefinition" in msg) else WARN
                    add(lvl, start + int(mm.group(1)), f"pyflakes: {msg}")
        elif lang == "json":
            if "<" in code or "|" in code:
                continue  # templat dengan placeholder <...> / pilihan a|b, bukan JSON sebenar
            try:
                json.loads(code)
            except json.JSONDecodeError as e:
                add(ERR, start + e.lineno, f"JSON rosak: {e.msg}")

    # 4. Rujukan seksyen & mod
    heads = {}
    for i, ln in enumerate(lines, 1):
        mm = re.match(r"^#{2,3} (\d+[A-Z]?)\.", ln)
        if mm:
            heads[mm.group(1)] = i
    for i, ln in enumerate(lines, 1):
        for ref in re.findall(r"(?:section|seksyen|§)\s*(\d+[A-Z]?)\b", ln, re.I):
            if ref not in heads:
                add(ERR, i, f"rujuk seksyen {ref} yang tiada")
    modes = set(re.findall(r"^\s*[-*|]?\s*\**(?:Mode|Mod)\s+([A-Z])\b", text, re.M))
    modes |= set(re.findall(r"^#{2,3} .*?Mode ([A-Z])\b", text, re.M))
    for i, ln in enumerate(lines, 1):
        for ref in re.findall(r"\b(?:mode|mod)\s+([A-Z])\b", ln, re.I):
            if modes and ref not in modes:
                add(WARN, i, f"rujuk mod {ref} yang tidak ditakrif")

    # 5. Versi tajuk mesti >= versi changelog tertinggi
    hv = re.search(r"^# .*\(v(\d+)\.(\d+)\)", text, re.M)
    if hv:
        head = (int(hv.group(1)), int(hv.group(2)))
        major = head[0]
        logged = [(int(a), int(b)) for a, b in re.findall(r"\*\*\(?v(\d+)\.(\d+)", text)]
        logged += [(int(a), int(b)) for a, b in re.findall(r"\(v(\d+)\.(\d+), \d", text)]
        newer = [v for v in logged if v[0] == major and v > head]
        if newer:
            add(WARN, hv.start(), f"tajuk v{head[0]}.{head[1]} tapi changelog sebut v{max(newer)[0]}.{max(newer)[1]}")

    # 6. Seksyen berulang
    seen = {}
    for i, ln in enumerate(lines, 1):
        if ln.startswith("#"):
            k = ln.strip().lower()
            if k in seen:
                add(WARN, i, f"tajuk berulang (juga baris {seen[k]})")
            seen[k] = i
    return issues


def main(paths):
    bad = 0
    for p in paths:
        iss = check(p)
        print(f"\n## {p}: {len(iss)} isu")
        for lvl, line, msg in sorted(iss, key=lambda x: x[1]):
            print(f"- [{lvl}] baris {line}: {msg}")
        bad += sum(1 for x in iss if x[0] == ERR)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
