# 🏠 Budget Calculator — Pegasus Court

Monthly budget calculator with automatic PDF export.

## Quick Start

```bash
pip install -r requirements.txt
python generate_budget.py
```

Generates: `sumar_casa_<month_year>.pdf`

## Customize

Edit budget values in `generate_budget.py` → INPUTS section (first ~30 lines).

## Files

| File | Purpose |
|------|---------|
| `generate_budget.py` | Main script — run this |
| `scripts/` | Helper scripts (scheduling and runners) |
| `requirements.txt` | Dependencies: pandas, reportlab |

