# 🏠 Budget Calculator — Pegasus Court

Monthly budget calculator with automatic PDF export.

## Quick Start

```bash
pip install -r requirements.txt
python generate_budget.py
```

Generates: `sumar_casa_<month_year>.pdf`

## Usage

Run the script manually or schedule it with Windows Task Scheduler:

```bash
python generate_budget.py                    # Generate PDF with today's date
python generate_budget.py --no-pdf           # Calculate only (no PDF)
python generate_budget.py --out-dir output/  # Save to specific directory
python generate_budget.py --dry-run          # Preview without writing
```

## Customize

Edit budget values in `generate_budget.py` → INPUTS section (first ~80 lines).

## Files

| File | Purpose |
|------|---------|
| `generate_budget.py` | Main script — run this |
| `requirements.txt` | Dependencies: pandas, reportlab |
| `outputs/` | Generated PDF files |

