"""Ambil blok ```python dari SKILL.md dan muat sebagai modul (supaya ujian sentiasa guna versi terkini skill)."""
import importlib.util
import os
import re
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def python_blocks(skill):
    text = open(os.path.join(ROOT, "skills", skill, "SKILL.md"), encoding="utf-8").read()
    return re.findall(r"^```python\n(.*?)^```", text, re.S | re.M)


def load(skill, index=0):
    code = python_blocks(skill)[index]
    path = os.path.join(tempfile.gettempdir(), f"artex_{skill.replace('-', '_')}_{index}.py")
    open(path, "w", encoding="utf-8").write(code)
    spec = importlib.util.spec_from_file_location(f"artex_{skill.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
