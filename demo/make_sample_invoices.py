"""Make two fictional supplier invoices to test the extractor: one correct, one with a wrong total."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent / "sample-invoices"
OUT.mkdir(exist_ok=True)


def invoice(name, vendor, number, date, due, lines, tax_rate, total_override=None):
    c = canvas.Canvas(str(OUT / name), pagesize=A4)
    w, h = A4
    c.setFont("Helvetica-Bold", 20); c.drawString(50, h - 70, vendor)
    c.setFont("Helvetica", 10); c.drawString(50, h - 88, "Fictional supplier for demo purposes only")
    c.setFont("Helvetica-Bold", 14); c.drawRightString(w - 50, h - 70, "TAX INVOICE")
    c.setFont("Helvetica", 10)
    for i, (k, v) in enumerate([("Invoice No", number), ("Invoice Date", date), ("Due Date", due), ("Currency", "PKR")]):
        c.drawRightString(w - 50, h - 92 - 14 * i, f"{k}: {v}")
    c.drawString(50, h - 140, "Bill To: Greenleaf Cafe & Catering, Lahore")
    y = h - 190
    c.setFont("Helvetica-Bold", 10)
    for x, t in ((50, "Description"), (320, "Qty"), (380, "Unit Price"), (480, "Amount")):
        c.drawString(x, y, t)
    c.setFont("Helvetica", 10)
    sub = 0
    for desc, qty, price in lines:
        y -= 18
        amt = qty * price; sub += amt
        c.drawString(50, y, desc); c.drawString(320, y, str(qty))
        c.drawString(380, y, f"{price:,}"); c.drawString(480, y, f"{amt:,}")
    tax = round(sub * tax_rate)
    total = total_override if total_override is not None else sub + tax
    for label, val in (("Subtotal", sub), (f"Sales Tax {int(tax_rate * 100)}%", tax), ("TOTAL", total)):
        y -= 22
        c.setFont("Helvetica-Bold" if label == "TOTAL" else "Helvetica", 10)
        c.drawString(380, y, label); c.drawString(480, y, f"{val:,}")
    c.save()


invoice("NT-1042_correct.pdf", "Northgate Traders", "NT-1042", "2026-12-01", "2026-12-31",
        [("A4 paper (ream)", 20, 600)], 0.18)
invoice("BB-0381_wrong_total.pdf", "Bluebell Stationers", "BB-0381", "2026-11-20", "2026-11-30",
        [("Printer toner 85A", 3, 4500), ("Box files", 12, 250)], 0.18, total_override=19900)
print("wrote", sorted(p.name for p in OUT.iterdir()))
