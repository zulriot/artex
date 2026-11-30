# artex

Pemburu bug automatik untuk skill team analisis trading (`xauusd-trading-desk`, `btc-trading-desk`).

- `skills/` — salinan kerja SKILL.md
- `tools/lint_skill.py` — pemeriksa statik
- `tests/` — ujian kalkulator (diambil terus dari SKILL.md)
- `laporan/` — laporan setiap imbasan

Jalan manual:

```bash
pip install pyyaml pyflakes pytest
python3 tools/lint_skill.py skills/*/SKILL.md
python3 -m pytest -q tests
```

Imbasan berjadual mingguan oleh Claude ikut `CLAUDE.md`.
