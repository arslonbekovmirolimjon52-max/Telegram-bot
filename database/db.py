"""SQLite ma'lumotlar bazasi qatlami.

Barcha jadval va so'rovlar shu yerda. Har bir operatsiya alohida ulanish
ichida bajariladi va avtomatik commit qilinadi — bot bitta jarayonda
ishlagani uchun bu xavfsiz va sodda yechim.
"""
from contextlib import asynccontextmanager

import aiosqlite

import config
from utils.helpers import now_str, today_start_str

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    user_id     INTEGER PRIMARY KEY,
    full_name   TEXT,
    username    TEXT,
    phone       TEXT,
    is_blocked  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings(
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS categories(
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS products(
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id  INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    name         TEXT NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    price        REAL NOT NULL DEFAULT 0,
    cost_price   REAL NOT NULL DEFAULT 0,
    quantity     INTEGER NOT NULL DEFAULT 0,
    min_quantity INTEGER NOT NULL DEFAULT 5,
    photo_id     TEXT,
    is_active    INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stock_movements(
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    type       TEXT NOT NULL CHECK(type IN ('in','out','adjust')),
    quantity   INTEGER NOT NULL,
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders(
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(user_id),
    status     TEXT NOT NULL DEFAULT 'new'
               CHECK(status IN ('new','confirmed','delivered','cancelled')),
    source     TEXT NOT NULL DEFAULT 'bot' CHECK(source IN ('bot','shop')),
    total      REAL NOT NULL DEFAULT 0,
    phone      TEXT,
    address    TEXT,
    note       TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items(
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id   INTEGER,
    product_name TEXT NOT NULL,
    price        REAL NOT NULL,
    cost_price   REAL NOT NULL DEFAULT 0,
    quantity     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS cart(
    user_id    INTEGER NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity   INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY(user_id, product_id)
);

CREATE TABLE IF NOT EXISTS feedback(
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER,
    kind       TEXT NOT NULL DEFAULT 'feedback',
    rating     INTEGER,
    text       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_cat  ON products(category_id, is_active);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status, created_at);
CREATE INDEX IF NOT EXISTS idx_items_order   ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_moves_prod    ON stock_movements(product_id, created_at);
"""

DEFAULT_SETTINGS = {
    "shop_name": "Mening do'konim",
    "phone": "+998 90 000 00 00",
    "address": "Toshkent shahri",
    "work_hours": "Har kuni 09:00 – 21:00",
    "delivery_info": "Shahar ichida yetkazib berish mavjud. Yirik xaridlarda yetkazib berish bepul.",
    "payment_info": "Naqd, Payme, Click, Uzcard/Humo kartalari qabul qilinadi.",
    "about": "Sifatli mahsulotlar, hamyonbop narxlar va tezkor xizmat!",
}

SETTING_LABELS = {
    "shop_name": "🏪 Do'kon nomi",
    "phone": "☎️ Telefon raqami",
    "address": "📍 Manzil",
    "work_hours": "🕒 Ish vaqti",
    "delivery_info": "🚚 Yetkazib berish",
    "payment_info": "💳 To'lov turlari",
    "about": "ℹ️ Do'kon haqida",
}

# Buyurtma holatlari qaysi holatga o'tishi mumkinligi
_STATUS_FLOW = {
    "new": {"confirmed", "cancelled"},
    "confirmed": {"delivered", "cancelled"},
}


@asynccontextmanager
async def connect():
    db = await aiosqlite.connect(config.DB_PATH)
    try:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        yield db
        await db.commit()
    finally:
        await db.close()


async def init_db() -> None:
    async with connect() as db:
        await db.executescript(SCHEMA)
        for key, value in DEFAULT_SETTINGS.items():
            await db.execute(
                "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", (key, value)
            )


# ======================= Foydalanuvchilar =======================

async def upsert_user(user_id: int, full_name: str, username: str | None) -> None:
    async with connect() as db:
        await db.execute(
            """INSERT INTO users(user_id, full_name, username, created_at)
               VALUES(?,?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET
                   full_name = excluded.full_name,
                   username  = excluded.username,
                   is_blocked = 0""",
            (user_id, full_name or "", username or "", now_str()),
        )


async def get_user(user_id: int):
    async with connect() as db:
        cur = await db.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        return await cur.fetchone()


async def set_user_phone(user_id: int, phone: str) -> None:
    async with connect() as db:
        await db.execute("UPDATE users SET phone=? WHERE user_id=?", (phone, user_id))


async def set_user_blocked(user_id: int, blocked: bool) -> None:
    async with connect() as db:
        await db.execute(
            "UPDATE users SET is_blocked=? WHERE user_id=?", (int(blocked), user_id)
        )


async def get_all_user_ids() -> list[int]:
    async with connect() as db:
        cur = await db.execute("SELECT user_id FROM users WHERE is_blocked=0")
        return [r["user_id"] for r in await cur.fetchall()]


async def users_stats() -> dict:
    async with connect() as db:
        cur = await db.execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS today,
                      SUM(is_blocked) AS blocked
               FROM users""",
            (today_start_str(),),
        )
        r = await cur.fetchone()
        return {"total": r["total"] or 0, "today": r["today"] or 0, "blocked": r["blocked"] or 0}


async def count_users_since(since: str) -> int:
    async with connect() as db:
        cur = await db.execute(
            "SELECT COUNT(*) AS c FROM users WHERE created_at >= ?", (since,)
        )
        return (await cur.fetchone())["c"]


# ======================= Sozlamalar =======================

async def get_setting(key: str) -> str:
    async with connect() as db:
        cur = await db.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = await cur.fetchone()
        return row["value"] if row else ""


async def get_all_settings() -> dict:
    async with connect() as db:
        cur = await db.execute("SELECT key, value FROM settings")
        return {r["key"]: r["value"] for r in await cur.fetchall()}


async def set_setting(key: str, value: str) -> None:
    async with connect() as db:
        await db.execute(
            "INSERT INTO settings(key, value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


# ======================= Kategoriyalar =======================

async def add_category(name: str) -> int | None:
    """Yangi kategoriya qo'shadi; nom band bo'lsa None qaytaradi."""
    async with connect() as db:
        try:
            cur = await db.execute("INSERT INTO categories(name) VALUES(?)", (name,))
            return cur.lastrowid
        except aiosqlite.IntegrityError:
            return None


async def get_categories(only_with_active: bool = False):
    """Kategoriyalar + ulardagi faol mahsulotlar soni."""
    having = "HAVING cnt > 0" if only_with_active else ""
    async with connect() as db:
        cur = await db.execute(
            f"""SELECT c.id, c.name, COUNT(p.id) AS cnt
                FROM categories c
                LEFT JOIN products p ON p.category_id = c.id AND p.is_active = 1
                GROUP BY c.id {having}
                ORDER BY c.name"""
        )
        return await cur.fetchall()


async def get_category(category_id: int):
    async with connect() as db:
        cur = await db.execute("SELECT * FROM categories WHERE id=?", (category_id,))
        return await cur.fetchone()


async def delete_category(category_id: int) -> tuple[bool, str | None]:
    async with connect() as db:
        cur = await db.execute(
            "SELECT COUNT(*) AS c FROM products WHERE category_id=?", (category_id,)
        )
        cnt = (await cur.fetchone())["c"]
        if cnt:
            return False, f"Bu kategoriyada {cnt} ta mahsulot bor. Avval ularni boshqa kategoriyaga o'tkazing."
        await db.execute("DELETE FROM categories WHERE id=?", (category_id,))
        return True, None


# ======================= Mahsulotlar =======================

async def add_product(
    name: str,
    category_id: int | None,
    price: float,
    cost_price: float = 0,
    quantity: int = 0,
    min_quantity: int | None = None,
    description: str = "",
    photo_id: str | None = None,
) -> int:
    if min_quantity is None:
        min_quantity = config.LOW_STOCK_DEFAULT
    ts = now_str()
    async with connect() as db:
        cur = await db.execute(
            """INSERT INTO products
               (category_id, name, description, price, cost_price, quantity,
                min_quantity, photo_id, created_at)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (category_id, name, description, price, cost_price, quantity,
             min_quantity, photo_id, ts),
        )
        pid = cur.lastrowid
        if quantity > 0:
            await db.execute(
                "INSERT INTO stock_movements(product_id, type, quantity, note, created_at) "
                "VALUES(?, 'in', ?, 'Boshlang''ich kirim', ?)",
                (pid, quantity, ts),
            )
        return pid


async def get_product(product_id: int):
    async with connect() as db:
        cur = await db.execute("SELECT * FROM products WHERE id=?", (product_id,))
        return await cur.fetchone()


async def get_products_page(
    category_id: int | None = None,
    page: int = 0,
    per_page: int = 8,
    active_only: bool = True,
):
    where, params = [], []
    if category_id is not None:
        where.append("category_id = ?")
        params.append(category_id)
    if active_only:
        where.append("is_active = 1")
    w = ("WHERE " + " AND ".join(where)) if where else ""
    async with connect() as db:
        cur = await db.execute(f"SELECT COUNT(*) AS c FROM products {w}", params)
        total = (await cur.fetchone())["c"]
        cur = await db.execute(
            f"SELECT * FROM products {w} ORDER BY name LIMIT ? OFFSET ?",
            params + [per_page, page * per_page],
        )
        return await cur.fetchall(), total


async def search_products(query: str, limit: int = 10, active_only: bool = True):
    """Nomi bo'yicha (yoki aniq ID bo'yicha) qidiradi."""
    active = "AND is_active=1" if active_only else ""
    pid = int(query) if query.strip().isdigit() else -1
    async with connect() as db:
        cur = await db.execute(
            f"""SELECT * FROM products
                WHERE (name LIKE ? OR id = ?) {active}
                ORDER BY name LIMIT ?""",
            (f"%{query.strip()}%", pid, limit),
        )
        return await cur.fetchall()


async def update_product(product_id: int, field: str, value) -> None:
    allowed = {"name", "description", "price", "cost_price", "min_quantity",
               "photo_id", "category_id"}
    if field not in allowed:
        raise ValueError(f"Taqiqlangan maydon: {field}")
    async with connect() as db:
        await db.execute(
            f"UPDATE products SET {field}=? WHERE id=?", (value, product_id)
        )


async def set_product_active(product_id: int, active: bool) -> None:
    async with connect() as db:
        await db.execute(
            "UPDATE products SET is_active=? WHERE id=?", (int(active), product_id)
        )


async def delete_product(product_id: int) -> tuple[bool, str | None]:
    async with connect() as db:
        cur = await db.execute(
            "SELECT COUNT(*) AS c FROM order_items WHERE product_id=?", (product_id,)
        )
        if (await cur.fetchone())["c"]:
            return False, ("Bu mahsulot buyurtmalar tarixida bor — o'chirib bo'lmaydi. "
                           "Buning o'rniga «Nofaol» qiling.")
        await db.execute("DELETE FROM products WHERE id=?", (product_id,))
        return True, None


async def get_low_stock():
    async with connect() as db:
        cur = await db.execute(
            "SELECT * FROM products WHERE is_active=1 AND quantity <= min_quantity "
            "ORDER BY quantity"
        )
        return await cur.fetchall()


async def get_newest_products(limit: int = 5):
    async with connect() as db:
        cur = await db.execute(
            "SELECT * FROM products WHERE is_active=1 ORDER BY id DESC LIMIT ?", (limit,)
        )
        return await cur.fetchall()


async def get_top_sold(since: str | None = None, limit: int = 5):
    cond, params = "", []
    if since:
        cond = "AND o.created_at >= ?"
        params.append(since)
    async with connect() as db:
        cur = await db.execute(
            f"""SELECT oi.product_id, oi.product_name AS name,
                       SUM(oi.quantity) AS units,
                       SUM(oi.price * oi.quantity) AS revenue
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                WHERE o.status = 'delivered' {cond}
                GROUP BY oi.product_id, oi.product_name
                ORDER BY units DESC LIMIT ?""",
            params + [limit],
        )
        return await cur.fetchall()


async def inventory_summary() -> dict:
    async with connect() as db:
        cur = await db.execute(
            """SELECT COUNT(*) AS kinds,
                      COALESCE(SUM(quantity), 0) AS units,
                      COALESCE(SUM(quantity * cost_price), 0) AS cost_value,
                      COALESCE(SUM(quantity * price), 0) AS sale_value
               FROM products WHERE is_active = 1"""
        )
        r = await cur.fetchone()
        return dict(r)


async def products_export_rows():
    async with connect() as db:
        cur = await db.execute(
            """SELECT p.id, COALESCE(c.name, '-') AS category, p.name, p.price,
                      p.cost_price, p.quantity, p.min_quantity,
                      CASE p.is_active WHEN 1 THEN 'faol' ELSE 'nofaol' END AS status,
                      p.created_at
               FROM products p LEFT JOIN categories c ON c.id = p.category_id
               ORDER BY p.id"""
        )
        return await cur.fetchall()


# ======================= Ombor harakatlari =======================

async def change_stock(
    product_id: int, delta: int, mtype: str, note: str = ""
) -> tuple[aiosqlite.Row | None, str | None, bool]:
    """Qoldiqni o'zgartiradi va harakat yozuvini qoldiradi.

    Qaytaradi: (yangilangan mahsulot, xato matni, min chegaradan o'tdimi).
    """
    async with connect() as db:
        cur = await db.execute("SELECT * FROM products WHERE id=?", (product_id,))
        p = await cur.fetchone()
        if not p:
            return None, "Mahsulot topilmadi", False
        new_q = p["quantity"] + delta
        if new_q < 0:
            return None, f"Omborda yetarli emas (qoldiq: {p['quantity']} ta)", False
        await db.execute(
            "UPDATE products SET quantity=? WHERE id=?", (new_q, product_id)
        )
        await db.execute(
            "INSERT INTO stock_movements(product_id, type, quantity, note, created_at) "
            "VALUES(?,?,?,?,?)",
            (product_id, mtype, delta if mtype == "adjust" else abs(delta), note, now_str()),
        )
        crossed = delta < 0 and p["quantity"] > p["min_quantity"] >= new_q
        cur = await db.execute("SELECT * FROM products WHERE id=?", (product_id,))
        return await cur.fetchone(), None, crossed


async def set_stock_absolute(product_id: int, new_quantity: int, note: str = "Inventarizatsiya"):
    p = await get_product(product_id)
    if not p:
        return None, "Mahsulot topilmadi", False
    return await change_stock(product_id, new_quantity - p["quantity"], "adjust", note)


async def movements_export_rows(since: str):
    async with connect() as db:
        cur = await db.execute(
            """SELECT m.created_at, p.name AS product, m.type, m.quantity, m.note
               FROM stock_movements m JOIN products p ON p.id = m.product_id
               WHERE m.created_at >= ?
               ORDER BY m.id DESC""",
            (since,),
        )
        return await cur.fetchall()


# ======================= Savat =======================

async def cart_change(user_id: int, product_id: int, delta: int) -> tuple[int | None, str | None]:
    """Savatdagi miqdorni o'zgartiradi. (yangi miqdor, xato) qaytaradi."""
    async with connect() as db:
        cur = await db.execute(
            "SELECT quantity FROM cart WHERE user_id=? AND product_id=?",
            (user_id, product_id),
        )
        row = await cur.fetchone()
        current = row["quantity"] if row else 0
        new_q = current + delta
        if new_q <= 0:
            await db.execute(
                "DELETE FROM cart WHERE user_id=? AND product_id=?",
                (user_id, product_id),
            )
            return 0, None
        cur = await db.execute(
            "SELECT quantity, is_active FROM products WHERE id=?", (product_id,)
        )
        p = await cur.fetchone()
        if not p or not p["is_active"]:
            return None, "Mahsulot sotuvda yo'q"
        if new_q > p["quantity"]:
            return None, f"Omborda faqat {p['quantity']} ta bor"
        await db.execute(
            "INSERT OR REPLACE INTO cart(user_id, product_id, quantity) VALUES(?,?,?)",
            (user_id, product_id, new_q),
        )
        return new_q, None


async def cart_remove(user_id: int, product_id: int) -> None:
    async with connect() as db:
        await db.execute(
            "DELETE FROM cart WHERE user_id=? AND product_id=?", (user_id, product_id)
        )


async def cart_clear(user_id: int) -> None:
    async with connect() as db:
        await db.execute("DELETE FROM cart WHERE user_id=?", (user_id,))


async def cart_items(user_id: int):
    async with connect() as db:
        cur = await db.execute(
            """SELECT c.product_id, c.quantity AS qty, p.name, p.price,
                      p.quantity AS stock
               FROM cart c JOIN products p ON p.id = c.product_id
               WHERE c.user_id = ? AND p.is_active = 1
               ORDER BY p.name""",
            (user_id,),
        )
        return await cur.fetchall()


# ======================= Buyurtmalar =======================

async def create_order(
    user_id: int | None,
    phone: str | None,
    address: str | None,
    note: str | None,
    items: list[tuple[int, int]],
    source: str = "bot",
    status: str = "new",
) -> tuple[int | None, list[str], list]:
    """Buyurtma yaratadi va ombordan avtomatik ayiradi.

    Qaytaradi: (buyurtma ID, muammolar ro'yxati, min chegarani kesib o'tgan mahsulotlar).
    """
    async with connect() as db:
        problems, rows = [], []
        for pid, qty in items:
            if qty <= 0:
                continue
            cur = await db.execute(
                "SELECT * FROM products WHERE id=? AND is_active=1", (pid,)
            )
            p = await cur.fetchone()
            if not p:
                problems.append("Mahsulotlardan biri sotuvdan olib tashlangan")
                continue
            if p["quantity"] < qty:
                problems.append(f"{p['name']} — omborda atigi {p['quantity']} ta qoldi")
                continue
            rows.append((p, qty))
        if problems or not rows:
            return None, problems or ["Savat bo'sh"], []

        total = sum(p["price"] * q for p, q in rows)
        ts = now_str()
        cur = await db.execute(
            """INSERT INTO orders(user_id, status, source, total, phone, address,
                                  note, created_at, updated_at)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (user_id, status, source, total, phone, address, note, ts, ts),
        )
        order_id = cur.lastrowid

        low_crossed = []
        for p, qty in rows:
            await db.execute(
                """INSERT INTO order_items(order_id, product_id, product_name,
                                           price, cost_price, quantity)
                   VALUES(?,?,?,?,?,?)""",
                (order_id, p["id"], p["name"], p["price"], p["cost_price"], qty),
            )
            new_q = p["quantity"] - qty
            await db.execute(
                "UPDATE products SET quantity=? WHERE id=?", (new_q, p["id"])
            )
            await db.execute(
                "INSERT INTO stock_movements(product_id, type, quantity, note, created_at) "
                "VALUES(?, 'out', ?, ?, ?)",
                (p["id"], qty, f"Buyurtma #{order_id}", ts),
            )
            if p["quantity"] > p["min_quantity"] >= new_q:
                cur = await db.execute("SELECT * FROM products WHERE id=?", (p["id"],))
                low_crossed.append(await cur.fetchone())
        return order_id, [], low_crossed


async def get_order(order_id: int):
    async with connect() as db:
        cur = await db.execute("SELECT * FROM orders WHERE id=?", (order_id,))
        return await cur.fetchone()


async def get_order_items(order_id: int):
    async with connect() as db:
        cur = await db.execute(
            "SELECT * FROM order_items WHERE order_id=?", (order_id,)
        )
        return await cur.fetchall()


async def get_user_orders(user_id: int, limit: int = 10):
    async with connect() as db:
        cur = await db.execute(
            """SELECT o.*,
                      (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.id) AS item_cnt
               FROM orders o WHERE o.user_id = ?
               ORDER BY o.id DESC LIMIT ?""",
            (user_id, limit),
        )
        return await cur.fetchall()


async def get_orders_by_status(status: str, limit: int = 10):
    async with connect() as db:
        cur = await db.execute(
            "SELECT * FROM orders WHERE status=? ORDER BY id DESC LIMIT ?",
            (status, limit),
        )
        return await cur.fetchall()


async def get_recent_orders(limit: int = 10):
    async with connect() as db:
        cur = await db.execute(
            "SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,)
        )
        return await cur.fetchall()


async def set_order_status(order_id: int, new_status: str):
    """Holatni o'zgartiradi; bekor qilinsa tovarlar omborga qaytariladi.

    Qaytaradi: (yangilangan buyurtma, xato matni).
    """
    async with connect() as db:
        cur = await db.execute("SELECT * FROM orders WHERE id=?", (order_id,))
        o = await cur.fetchone()
        if not o:
            return None, "Buyurtma topilmadi"
        if new_status not in _STATUS_FLOW.get(o["status"], set()):
            from utils.helpers import status_label
            return None, (f"Holatni o'zgartirib bo'lmaydi: "
                          f"{status_label(o['status'])} → {status_label(new_status)}")
        ts = now_str()
        await db.execute(
            "UPDATE orders SET status=?, updated_at=? WHERE id=?",
            (new_status, ts, order_id),
        )
        if new_status == "cancelled":
            cur = await db.execute(
                "SELECT * FROM order_items WHERE order_id=?", (order_id,)
            )
            for it in await cur.fetchall():
                if it["product_id"]:
                    await db.execute(
                        "UPDATE products SET quantity = quantity + ? WHERE id=?",
                        (it["quantity"], it["product_id"]),
                    )
                    await db.execute(
                        "INSERT INTO stock_movements(product_id, type, quantity, note, created_at) "
                        "VALUES(?, 'in', ?, ?, ?)",
                        (it["product_id"], it["quantity"],
                         f"Buyurtma #{order_id} bekor qilindi — qaytarildi", ts),
                    )
        cur = await db.execute("SELECT * FROM orders WHERE id=?", (order_id,))
        return await cur.fetchone(), None


async def orders_status_counts(since: str | None = None) -> dict:
    cond, params = "", []
    if since:
        cond = "WHERE created_at >= ?"
        params.append(since)
    async with connect() as db:
        cur = await db.execute(
            f"SELECT status, COUNT(*) AS c FROM orders {cond} GROUP BY status", params
        )
        counts = {r["status"]: r["c"] for r in await cur.fetchall()}
    return {s: counts[s] for s in ("new", "confirmed", "delivered", "cancelled") if s in counts}


# ======================= Statistika =======================

async def sales_stats(since: str | None = None) -> dict:
    """Yetkazilgan (yakunlangan) savdolar bo'yicha ko'rsatkichlar."""
    cond, params = "", []
    if since:
        cond = "AND o.created_at >= ?"
        params.append(since)
    async with connect() as db:
        cur = await db.execute(
            f"""SELECT COUNT(DISTINCT o.id) AS cnt,
                       COALESCE(SUM(oi.quantity), 0) AS units,
                       COALESCE(SUM(oi.price * oi.quantity), 0) AS revenue,
                       COALESCE(SUM((oi.price - oi.cost_price) * oi.quantity), 0) AS profit
                FROM orders o JOIN order_items oi ON oi.order_id = o.id
                WHERE o.status = 'delivered' {cond}""",
            params,
        )
        r = await cur.fetchone()
        return {"count": r["cnt"], "units": r["units"],
                "revenue": r["revenue"], "profit": r["profit"]}


async def sales_export_rows(since: str):
    async with connect() as db:
        cur = await db.execute(
            """SELECT o.created_at, o.id AS order_id, o.source, oi.product_name,
                      oi.quantity, oi.price,
                      oi.price * oi.quantity AS total,
                      (oi.price - oi.cost_price) * oi.quantity AS profit
               FROM orders o JOIN order_items oi ON oi.order_id = o.id
               WHERE o.status = 'delivered' AND o.created_at >= ?
               ORDER BY o.id DESC""",
            (since,),
        )
        return await cur.fetchall()


# ======================= Fikr-mulohaza =======================

async def add_feedback(user_id: int, kind: str, text: str, rating: int | None = None) -> int:
    async with connect() as db:
        cur = await db.execute(
            "INSERT INTO feedback(user_id, kind, rating, text, created_at) VALUES(?,?,?,?,?)",
            (user_id, kind, rating, text, now_str()),
        )
        return cur.lastrowid
