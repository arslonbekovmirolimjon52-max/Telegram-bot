"""Ma'lumotlar bazasi qatlamini tezkor tekshirish.

Ishlatish: python tests/smoke_test.py
Telegram'ga ulanmasdan, asosiy biznes-mantiqni (ombor, savat, buyurtma,
statistika) sinab chiqadi.
"""
import asyncio
import os
import sys
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test_shop.db")
os.environ.setdefault("BOT_TOKEN", "123456:TEST")
os.environ.setdefault("ADMIN_IDS", "1")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import db  # noqa: E402


def check(condition, label):
    if condition:
        print(f"  ✅ {label}")
    else:
        print(f"  ❌ {label}")
        raise AssertionError(label)


async def main():
    print("1. Baza yaratish...")
    await db.init_db()
    check(await db.get_setting("shop_name") != "", "standart sozlamalar yozildi")

    print("2. Kategoriya va mahsulot...")
    cat_id = await db.add_category("Ichimliklar")
    check(cat_id is not None, "kategoriya qo'shildi")
    check(await db.add_category("Ichimliklar") is None, "takror nom rad etildi")

    pid = await db.add_product(
        name="Olma sharbati 1L", category_id=cat_id,
        price=15000, cost_price=10000, quantity=20, min_quantity=5,
        description="Tabiiy sharbat",
    )
    p = await db.get_product(pid)
    check(p["quantity"] == 20, "boshlang'ich qoldiq 20 ta")

    found = await db.search_products("olma")
    check(len(found) == 1, "qidiruv ishlaydi")

    print("3. Kirim (yangi tovar kelishi)...")
    p2, err, crossed = await db.change_stock(pid, +30, "in", "Kirim")
    check(err is None and p2["quantity"] == 50, "kirim: 20+30=50")

    print("4. Savat...")
    uid = 777
    await db.upsert_user(uid, "Test Mijoz", "testuser")
    qty, err = await db.cart_change(uid, pid, +3)
    check(qty == 3 and err is None, "savatga 3 ta qo'shildi")
    _, err = await db.cart_change(uid, pid, +100)
    check(err is not None, "ombordan ko'p qo'shib bo'lmaydi")

    print("5. Buyurtma yaratish (ombordan avtomatik ayirish)...")
    items = [(it["product_id"], it["qty"]) for it in await db.cart_items(uid)]
    order_id, problems, low = await db.create_order(
        uid, "+998901234567", "Toshkent", None, items
    )
    check(order_id is not None and not problems, "buyurtma yaratildi")
    p = await db.get_product(pid)
    check(p["quantity"] == 47, "qoldiq 50-3=47")

    print("6. Buyurtma holatlari...")
    o, err = await db.set_order_status(order_id, "delivered")
    check(err is not None, "new -> delivered taqiqlangan")
    o, err = await db.set_order_status(order_id, "confirmed")
    check(o["status"] == "confirmed", "tasdiqlash ishladi")
    o, err = await db.set_order_status(order_id, "delivered")
    check(o["status"] == "delivered", "yetkazildi")

    print("7. Statistika (yetkazilgan savdo bo'yicha)...")
    s = await db.sales_stats()
    check(s["count"] == 1 and s["units"] == 3, "1 ta savdo, 3 dona")
    check(s["revenue"] == 45000, "tushum 45 000")
    check(s["profit"] == 15000, "foyda 15 000")

    print("8. Bekor qilishda omborga qaytarish...")
    items2 = [(pid, 2)]
    oid2, _, _ = await db.create_order(uid, "+998901234567", "Toshkent", None, items2)
    p = await db.get_product(pid)
    check(p["quantity"] == 45, "yangi buyurtma: 47-2=45")
    await db.set_order_status(oid2, "cancelled")
    p = await db.get_product(pid)
    check(p["quantity"] == 47, "bekor qilindi: 45+2=47")

    print("9. Tezkor (do'kondagi) sotuv...")
    oid3, problems, low = await db.create_order(
        None, None, None, "Do'kondagi sotuv", [(pid, 44)],
        source="shop", status="delivered",
    )
    check(oid3 is not None, "do'kon sotuvi qayd etildi")
    p = await db.get_product(pid)
    check(p["quantity"] == 3, "qoldiq 47-44=3")
    check(len(low) == 1, "min chegara kesib o'tilganda ogohlantirish")
    low_list = await db.get_low_stock()
    check(len(low_list) == 1, "kam qolganlar ro'yxatida bor")

    s = await db.sales_stats()
    check(s["count"] == 2 and s["units"] == 47, "statistika yangilandi (2 savdo, 47 dona)")

    print("10. Top mahsulotlar va eksport...")
    top = await db.get_top_sold()
    check(top and top[0]["units"] == 47, "top mahsulot to'g'ri")
    check(len(await db.products_export_rows()) == 1, "mahsulot eksporti")
    check(len(await db.sales_export_rows("2000-01-01")) == 2, "savdo eksporti")
    check(len(await db.movements_export_rows("2000-01-01")) >= 4, "harakatlar eksporti")

    print("11. Inventarizatsiya (qoldiqni tuzatish)...")
    p2, err, _ = await db.set_stock_absolute(pid, 10)
    check(p2["quantity"] == 10, "qoldiq 10 ga tuzatildi")

    inv = await db.inventory_summary()
    check(inv["kinds"] == 1 and inv["units"] == 10, "ombor xulosasi to'g'ri")

    print("\n🎉 Barcha tekshiruvlar muvaffaqiyatli o'tdi!")


if __name__ == "__main__":
    asyncio.run(main())
