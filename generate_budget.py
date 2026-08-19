#!/usr/bin/env python
"""
Generate monthly budget report and export to PDF/CSV.

Usage:
    python generate_budget.py

This script generates budget calculations, credit card repayments
and exports results to PDF and CSV files.

Options:
    --no-pdf       Do not generate PDF
    --no-csv       Do not generate CSVs
    --out-dir DIR  Output directory (default: current directory)
    --dry-run      Do not write files (prints actions)

Edit the INPUTS section below to customize values.
"""

import argparse
import calendar
import locale
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import pandas as pd
except ImportError:
    pd = None

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
except ImportError:
    # reportlab optional; PDF export will be skipped if missing
    A4 = None

# =============================================================
# INPUTS — edit only this section
# =============================================================
VENIT_NET_EU = 3709.48
VENIT_NET_MAMA = 1800.00

ECONOMII_LUNARE = 300.00
CONTRIBUTIE_FIXA_MAMA = 700.00

# Shared subscriptions (split in half)
ABONAMENTE_COMUNE = {
    "Netflix": 15.00,
    "Amazon Prime": 8.99,
    "YouTube Premium": 9.50,
    "Apple Cloud": 2.99,
    "H&B": 37.38,
}

ABONAMENTE_PERSONALE = {
    "Xbox": 16.99,
    "Uber One": 4.99,
    "Revolut Premium": 7.99,
    "Barclays Finance": 65.32,
    "Massage": 120.00,
    "Nails": 38.00,
}

ABONAMENTE_SALA = {"B gym": 23.99, "F gym": 23.99}

FACTURI_COMUNE = {"Internet": 25.00, "Telefoane": 36.00}

TOTAL_BUNICA = 100.00
BUNICA_PLATIT_DE_MAMA = 35.00
TRANSPORT_EU = 200.00
TRANSPORT_MAMA = 60.00
FITNESS_AL_MEU = 72.00

REPAYMENTS_PERSONALE = {
    "Capital": 0,
    "Vanquis": 10.00,
    "PayPal": 12.07,
    "Amazon": 50.53,
}

COSTURI_LOCUINTA = {
    "Chirie": 1820.00,
    "Council Tax": 212.00,
    "One Utility Bill": 242.37,
}

# =============================================================
# Credit cards tracking
# =============================================================
# Outstanding balances on credit cards and scheduled direct debits
# Balances are current outstanding amounts that need to be reimbursed to the cards.
CREDIT_CARDS = {
    "Capital": {
        "balance": 0,
        "direct_debit": 0,
        "due_day": 28,
    },
    "Vanquis": {
        "balance": 317.10,
        "direct_debit": 10.00,
        "due_day": 30,
    },
    "PayPal": {
        "balance": 241.83,
        "direct_debit": 9.98,
        "due_day": 28,
    },
}

# One-off items that will be cleared next month (do not count as recurring direct-debits)
ONE_OFF_REPAYMENTS_NEXT_MONTH = {
    "Klarna": 106.25,
}


def credit_card_tracking() -> dict[str, Any]:
    """
    Build a small report for credit-card repayments.

    For each card we report:
    - balance: outstanding balance
    - direct_debit: scheduled amount that will be taken
    - due_day: day of month when direct debit occurs
    - to_put_now: how much you need to top up now to cover the outstanding
      after accounting for the scheduled direct debit

    Returns a dict with per-card breakdown and totals.
    """
    per_card: dict[str, dict[str, float]] = {}
    total_balances = 0.0
    total_direct_debits = 0.0
    total_to_put_now_excl_oneoffs = 0.0
    now = datetime.now().astimezone()
    today = now.day

    for name, info in CREDIT_CARDS.items():
        bal = float(info.get("balance", 0.0))
        dd = float(info.get("direct_debit", 0.0))
        # The direct debit will be taken by the card provider (it reduces the outstanding balance).
        # The amount you need to "top up now" is the outstanding balance minus the scheduled direct debit.
        to_put = r2(max(0.0, bal - dd))
        # compute days until due (rough, accounts for month wrap)
        due_day = int(info.get("due_day", 0))
        days_in_month = calendar.monthrange(now.year, now.month)[1]
        if due_day >= today:
            days_until_due = due_day - today
        else:
            days_until_due = due_day + (days_in_month - today)
        # priority formula: larger to_put and due soon increases priority
        # allow manual override: if 'priority_override' present in CREDIT_CARDS entry, use it
        if "priority_override" in info:
            priority_score = float(info.get("priority_override", 0.0))
        else:
            # If there's no outstanding balance on the card, it should not be
            # considered a payment priority (previously the formula added a
            # time-based boost even for zero balances). Treat zero/negative
            # balances as no-priority.
            if bal <= 0.0:
                priority_score = 0.0
            else:
                priority_score = to_put + (500.0 / max(1, days_until_due))

        per_card[name] = {
            "balance": r2(bal),
            "direct_debit": r2(dd),
            "due_day": due_day,
            "days_until_due": int(days_until_due),
            "to_put_now": to_put,
            "priority_score": r2(priority_score),
        }
        total_balances += bal
        total_direct_debits += dd
        total_to_put_now_excl_oneoffs += to_put

    one_off_total = total(ONE_OFF_REPAYMENTS_NEXT_MONTH)

    # recommended payment order (highest priority_score first). Exclude
    # cards that have zero priority (e.g. zero balance) so they don't appear
    # as actionable items in the recommendation list.
    recommended = sorted(
        (
            (n, info["priority_score"])
            for n, info in per_card.items()
            if info.get("priority_score", 0.0) > 0.0
        ),
        key=lambda x: x[1],
        reverse=True,
    )

    return {
        "per_card": per_card,
        "total_balances": r2(total_balances),
        "total_direct_debits": r2(total_direct_debits),
        "total_to_put_now_excl_oneoffs": r2(total_to_put_now_excl_oneoffs),
        "one_offs_next_month": one_off_total,
        "total_to_put_now_including_oneoffs": r2(
            total_to_put_now_excl_oneoffs + one_off_total
        ),
        "grand_total_if_including_one_offs": r2(
            total_to_put_now_excl_oneoffs + one_off_total
        ),
        "recommended_order": recommended,
    }


def credit_cards_dataframe(cards: dict[str, Any]):
    """Return a pandas DataFrame for credit cards tracking (or None if pandas missing)."""
    if pd is None:
        return None
    per = cards.get("per_card", {})
    rows = []
    for name, info in per.items():
        rows.append(
            {
                "card": name,
                "balance": info.get("balance", 0.0),
                "direct_debit": info.get("direct_debit", 0.0),
                "due_day": info.get("due_day", None),
                "days_until_due": info.get("days_until_due", None),
                "to_put_now": info.get("to_put_now", 0.0),
                "priority_score": info.get("priority_score", 0.0),
            }
        )
    df = pd.DataFrame(rows)
    # sort by priority descending
    df = df.sort_values(by=["priority_score", "to_put_now"], ascending=[False, False])
    return df


# =============================================================
# Utilities and calculations
# =============================================================
def r2(x: float) -> float:
    return round(float(x), 2)


def total(d: dict[str, float]) -> float:
    return r2(sum(d.values()))


def jumatate(d: dict[str, float]) -> float:
    return r2(sum(d.values()) / 2)


def costuri_baza_eu() -> dict[str, float]:
    # Avoid double-counting repayments that are represented both in
    # `REPAYMENTS_PERSONALE` and in `CREDIT_CARDS`. Only include personal
    # repayment items that are NOT tracked as credit cards here.
    repayments_non_card = r2(
        sum(v for k, v in REPAYMENTS_PERSONALE.items() if k not in CREDIT_CARDS)
    )

    v = {
        "Abonamente comune (jum. mea)": jumatate(ABONAMENTE_COMUNE),
        "Facturi comune (jum. mea)": jumatate(FACTURI_COMUNE),
        "Abonamente personale": total(ABONAMENTE_PERSONALE),
        "Abonamente sala": total(ABONAMENTE_SALA),
        "Fitness personal": FITNESS_AL_MEU,
        "Repayments (card / pay-in-3)": repayments_non_card,
        "Contributie bunica": TOTAL_BUNICA - BUNICA_PLATIT_DE_MAMA,
        "Transport": TRANSPORT_EU,
        "Economii lunare": ECONOMII_LUNARE,
    }
    v["TOTAL"] = r2(sum(v.values()))
    return v


def costuri_baza_mama() -> dict[str, float]:
    v = {
        "Contributie bunica": BUNICA_PLATIT_DE_MAMA,
        "Transport": TRANSPORT_MAMA,
    }
    v["TOTAL"] = r2(sum(v.values()))
    return v


def costuri_locuinta() -> dict[str, float]:
    v = dict(COSTURI_LOCUINTA)
    v["TOTAL"] = r2(sum(v.values()))
    return v


def sumar_lunar(luna_raport: str | None) -> dict[str, Any]:
    if luna_raport is None:
        try:
            locale.setlocale(locale.LC_TIME, "ro_RO.UTF-8")
        except locale.Error:
            pass
        luna_raport = datetime.now().astimezone().strftime("%B %Y")

    loc = costuri_locuinta()
    beu = costuri_baza_eu()
    bmama = costuri_baza_mama()

    total_loc = loc["TOTAL"]
    partea_mea_loc = r2(total_loc - CONTRIBUTIE_FIXA_MAMA)
    total_eu = r2(partea_mea_loc + beu["TOTAL"])
    ramas_eu = r2(VENIT_NET_EU - total_eu)
    total_mama = r2(CONTRIBUTIE_FIXA_MAMA + bmama["TOTAL"])
    ramas_mama = r2(VENIT_NET_MAMA - total_mama)
    total_casa = r2(total_eu + total_mama)
    venit_total = r2(VENIT_NET_EU + VENIT_NET_MAMA)
    ramas_total = r2(venit_total - total_casa)

    return {
        "Luna": luna_raport,
        "Venit net (eu)": VENIT_NET_EU,
        "Venit net (mama)": VENIT_NET_MAMA,
        "Venit total casa": venit_total,
        "Total locuinta": total_loc,
        "Contributie fixa mama": CONTRIBUTIE_FIXA_MAMA,
        "Partea mea din locuinta": partea_mea_loc,
        "Costuri baza eu": beu["TOTAL"],
        "Costuri baza mama": bmama["TOTAL"],
        "TOTAL cheltuieli EU": total_eu,
        "TOTAL cheltuieli MAMA": total_mama,
        "TOTAL cheltuieli CASA": total_casa,
        "RAMAS eu": ramas_eu,
        "RAMAS mama": ramas_mama,
        "RAMAS total casa": ramas_total,
    }


# =============================================================
# Simple helpers for presentation and PDF export
# =============================================================
def money(x: float) -> str:
    return f"£{x:,.2f}"


def export_pdf(
    path: Path,
    rez: dict[str, Any],
    loc: dict[str, float],
    beu: dict[str, float],
    bmama: dict[str, float],
    cards: dict[str, Any] | None = None,
) -> Path:
    if A4 is None:
        raise RuntimeError("reportlab is not installed; cannot export PDF")

    # Minimal, clean PDF similar to notebook
    W = A4[0] - 2.4 * cm
    S = _make_styles()

    story = []
    header = Table(
        [
            [Paragraph("Sumar Buget Lunar", S["title"])],
            [Paragraph(rez["Luna"], S["subtitle"])],
        ],
        colWidths=[W],
    )
    header.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1a1a2e")),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(header)
    story.append(Spacer(1, 0.4 * cm))

    # Rezumat table
    rez_rows = [["Indicator", "Valoare"]] + [
        [k, money(v) if isinstance(v, (int, float)) else str(v)] for k, v in rez.items()
    ]
    tbl = Table(rez_rows, colWidths=[W * 0.68, W * 0.32])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16213e")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#dee2e6")),
            ]
        )
    )
    story.append(tbl)

    # Credit cards table (if provided)
    if cards is not None:
        story.append(Spacer(1, 0.4 * cm))
        story.append(Paragraph("Credit cards (repayments)", S["subtitle"]))
        per = cards.get("per_card", {})
        card_rows = [
            [
                "Card",
                "Balance",
                "Direct Debit",
                "Due day",
                "Days until due",
                "To put now",
                "Priority",
            ]
        ]
        for name, info in per.items():
            card_rows.append(
                [
                    name,
                    money(info.get("balance", 0.0)),
                    money(info.get("direct_debit", 0.0)),
                    str(info.get("due_day", "")),
                    str(info.get("days_until_due", "")),
                    money(info.get("to_put_now", 0.0)),
                    str(info.get("priority_score", "")),
                ]
            )
        ctbl = Table(
            card_rows,
            colWidths=[
                W * 0.22,
                W * 0.12,
                W * 0.12,
                W * 0.12,
                W * 0.12,
                W * 0.14,
                W * 0.06,
            ],
        )
        ctbl.setStyle(
            TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#dee2e6"))])
        )
        story.append(ctbl)

        # Recommended payment order (if present)
        rec = cards.get("recommended_order", [])
        if rec:
            story.append(Spacer(1, 0.2 * cm))
            story.append(Paragraph("Recommended payment order:", S["subtitle"]))
            for i, (name, score) in enumerate(rec, start=1):
                story.append(
                    Paragraph(f"{i}. {name} — priority {score}", S["subtitle"])
                )

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )
    doc.build(story)
    return path


def _make_styles():
    _ = getSampleStyleSheet()
    styles = {}
    styles["title"] = ParagraphStyle(
        "title",
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.white,
        alignment=TA_CENTER,
    )
    styles["subtitle"] = ParagraphStyle(
        "subtitle",
        fontName="Helvetica",
        fontSize=10,
        textColor=colors.HexColor("#aac4e0"),
        alignment=TA_CENTER,
    )
    return styles


def main(args):
    """Run calculations and generate outputs based on CLI arguments."""
    try:
        locale.setlocale(locale.LC_TIME, "ro_RO.UTF-8")
    except locale.Error:
        pass

    luna = datetime.now().astimezone().strftime("%B %Y")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Run calculations
    loc = costuri_locuinta()
    beu = costuri_baza_eu()
    bmama = costuri_baza_mama()
    rez = sumar_lunar(luna)
    cards = credit_card_tracking()

    print(f"[OK] Calcule complete pentru {luna}")
    print(f"     Total cheltuieli: £{rez['TOTAL cheltuieli CASA']:,.2f}")
    print(f"     Ramas total: £{rez['RAMAS total casa']:,.2f}")

    # Export CSVs if pandas available
    if not args.no_csv and not args.dry_run:
        try:
            if pd is not None:
                # Credit cards CSV
                df = credit_cards_dataframe(cards)
                if df is not None:
                    csv_cards = out_dir / Path(
                        f"credit_cards_{luna.replace(' ', '_')}.csv"
                    )
                    df.to_csv(csv_cards, index=False)
                    print(f"[OK] CSV carduri generat: {csv_cards.name}")
        except Exception as e:  # noqa: BLE001 - report and continue
            print(f"Eroare la generarea CSV: {e}")
    elif args.no_csv:
        print("CSV generation skipped (--no-csv)")
    elif args.dry_run:
        print("Dry-run: CSVs not written")

    # Export PDF
    pdf_path = out_dir / Path(f"sumar_casa_{luna.replace(' ', '_')}.pdf")
    if not args.no_pdf and not args.dry_run:
        try:
            if A4 is not None:
                p = export_pdf(pdf_path, rez, loc, beu, bmama, cards=cards)
                print(f"[OK] PDF generat: {p.name}")
            else:
                print("reportlab nu este instalat; PDF-ul nu a fost generat.")
        except Exception as e:  # noqa: BLE001 - report and continue
            print(f"Eroare la generarea PDF: {e}")
    elif args.no_pdf:
        print("PDF generation skipped (--no-pdf)")
    elif args.dry_run:
        print("Dry-run: PDF not written")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate monthly budget report (PDF/CSV).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Edit the INPUTS section in the script to customize values.",
    )
    parser.add_argument("--no-pdf", action="store_true", help="Do not generate PDF")
    parser.add_argument("--no-csv", action="store_true", help="Do not generate CSVs")
    parser.add_argument(
        "--out-dir",
        type=str,
        default=".",
        help="Output directory (default: current directory)",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Do not write files (prints actions)"
    )

    args = parser.parse_args()
    main(args)
