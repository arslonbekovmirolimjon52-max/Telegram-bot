"""Statistika hisobotlarini tayyorlash (qo'lda so'ralganda ham, avtomatik ham)."""
from database import db
from utils.helpers import esc, fmt_money, status_label


async def build_period_report(title: str, since: str | None = None) -> str:
    """Davr bo'yicha to'liq hisobot matni."""
    s = await db.sales_stats(since)
    status_counts = await db.orders_status_counts(since)
    top = await db.get_top_sold(since, 5)
    low = await db.get_low_stock()
    new_users = await db.count_users_since(since) if since else (await db.users_stats())["total"]

    lines = [
        f"📊 <b>{title}</b>",
        "",
        f"🛒 Savdolar: <b>{s['count']} ta</b> ({s['units']} dona mahsulot)",
        f"💵 Tushum: <b>{fmt_money(s['revenue'])}</b>",
        f"📈 Sof foyda: <b>{fmt_money(s['profit'])}</b>",
    ]
    if status_counts:
        lines.append("")
        lines.append("🧾 Buyurtmalar: " + " | ".join(
            f"{status_label(k)} — {v}" for k, v in status_counts.items()
        ))
    lines.append(f"👥 Yangi mijozlar: {new_users} ta")

    if top:
        lines += ["", "🏆 <b>Eng ko'p sotilganlar:</b>"]
        for i, t in enumerate(top, 1):
            lines.append(f"{i}) {esc(t['name'])} — {t['units']} dona "
                         f"({fmt_money(t['revenue'])})")
    if low:
        lines += ["", f"⚠️ Kam qolgan mahsulotlar: <b>{len(low)} ta</b>"]
        for p in low[:5]:
            lines.append(f" • {esc(p['name'])} — {p['quantity']}/{p['min_quantity']}")
        if len(low) > 5:
            lines.append(f" … va yana {len(low) - 5} ta")
    return "\n".join(lines)


async def build_overall_report() -> str:
    """Umumiy (boshidan beri) ko'rsatkichlar + ombor holati."""
    s = await db.sales_stats(None)
    inv = await db.inventory_summary()
    users = await db.users_stats()

    lines = [
        "📈 <b>Umumiy ko'rsatkichlar</b>",
        "",
        f"🛒 Jami savdolar: <b>{s['count']} ta</b> ({s['units']} dona)",
        f"💵 Jami tushum: <b>{fmt_money(s['revenue'])}</b>",
        f"📈 Jami sof foyda: <b>{fmt_money(s['profit'])}</b>",
        "",
        f"👥 Mijozlar: {users['total']} ta (bugun yangi: {users['today']})",
        "",
        "📦 <b>Ombor holati:</b>",
        f" • Turlar: {inv['kinds']} xil, jami {inv['units']} dona",
        f" • Tannarxdagi qiymati: {fmt_money(inv['cost_value'])}",
        f" • Sotuv narxidagi qiymati: {fmt_money(inv['sale_value'])}",
        f" • Kutilayotgan foyda: {fmt_money(inv['sale_value'] - inv['cost_value'])}",
    ]
    return "\n".join(lines)
