"""CSV eksport fayllarini tayyorlash (Excel bilan ochiladi)."""
import csv
import io

from aiogram.types import BufferedInputFile

from database import db
from utils.helpers import days_ago_str, now


def _make_csv(headers: list[str], rows) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, quoting=csv.QUOTE_MINIMAL)
    writer.writerow(headers)
    for r in rows:
        writer.writerow(list(r))
    # utf-8-sig — Excel kirill/lotin harflarini to'g'ri ko'rsatishi uchun
    return buf.getvalue().encode("utf-8-sig")


def _stamp() -> str:
    return now().strftime("%Y-%m-%d")


async def products_csv() -> BufferedInputFile:
    rows = await db.products_export_rows()
    data = _make_csv(
        ["ID", "Kategoriya", "Nomi", "Sotish narxi", "Kelish narxi",
         "Qoldiq", "Min qoldiq", "Holati", "Qo'shilgan sana"],
        rows,
    )
    return BufferedInputFile(data, filename=f"mahsulotlar_{_stamp()}.csv")


async def sales_csv(days: int = 30) -> BufferedInputFile:
    rows = await db.sales_export_rows(days_ago_str(days))
    data = _make_csv(
        ["Sana", "Buyurtma ID", "Manba", "Mahsulot", "Soni",
         "Narx", "Summa", "Foyda"],
        rows,
    )
    return BufferedInputFile(data, filename=f"savdolar_{days}kun_{_stamp()}.csv")


async def movements_csv(days: int = 30) -> BufferedInputFile:
    rows = await db.movements_export_rows(days_ago_str(days))
    data = _make_csv(["Sana", "Mahsulot", "Turi", "Soni", "Izoh"], rows)
    return BufferedInputFile(data, filename=f"kirim_chiqim_{days}kun_{_stamp()}.csv")
