"""FSM (suhbat bosqichlari) holatlari."""
from aiogram.fsm.state import State, StatesGroup


# ---------- Mijoz tomonidagi holatlar ----------

class OrderFSM(StatesGroup):
    """Buyurtma rasmiylashtirish bosqichlari."""
    phone = State()
    address = State()
    note = State()
    confirm = State()


class SearchFSM(StatesGroup):
    query = State()


class QuestionFSM(StatesGroup):
    text = State()


class FeedbackFSM(StatesGroup):
    text = State()


# ---------- Admin tomonidagi holatlar ----------

class AdminReplyFSM(StatesGroup):
    """Mijoz savoliga javob yozish."""
    text = State()


class CategoryFSM(StatesGroup):
    name = State()


class NewProductFSM(StatesGroup):
    """Yangi mahsulot qo'shish bosqichlari."""
    name = State()
    category = State()
    price = State()
    cost = State()
    quantity = State()
    min_quantity = State()
    description = State()
    photo = State()
    confirm = State()


class EditProductFSM(StatesGroup):
    """Mavjud mahsulot maydonini tahrirlash (maydon nomi state data da)."""
    value = State()


class StockInFSM(StatesGroup):
    """Kirim (yangi tovar kelishi) qayd qilish."""
    search = State()
    quantity = State()
    cost = State()


class QuickSaleFSM(StatesGroup):
    """Do'kondagi tezkor sotuvni qayd qilish."""
    search = State()
    quantity = State()
    confirm = State()


class BroadcastFSM(StatesGroup):
    content = State()
    confirm = State()


class SettingFSM(StatesGroup):
    value = State()
