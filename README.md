# 🏪 Do'kon Telegram Boti

Do'kon uchun **to'liq avtomatik savdo va hisob-kitob boti**. Mijozlarga onlayn katalog va buyurtma, adminga ombor hisobi, statistika va avtomatik hisobotlar.

## ✨ Imkoniyatlar

### 🛍 Mijozlar uchun
| Bo'lim | Tavsif |
|---|---|
| 🛍 Katalog | Kategoriyalar bo'yicha mahsulotlar, rasm va narxlar bilan |
| 🔍 Qidirish | Mahsulotni nomi bo'yicha topish |
| 🛒 Savat | Mahsulot qo'shish, soni o'zgartirish, buyurtma berish |
| 📦 Buyurtmalarim | Buyurtmalar holatini kuzatish |
| 🔥 Tavsiyalar | Eng ko'p sotilayotgan va yangi kelgan mahsulotlar |
| 💬 Savol berish | Do'kon bilan bevosita suhbat — operator botning o'zida javob yozadi |
| ⚡ Avto-javob | Ish vaqti, manzil, yetkazib berish, to'lov haqidagi savollarga bot o'zi darhol javob beradi |
| ✍️ Fikr bildirish | 1–5 yulduzli baho va izoh |

### 🛠 Admin uchun
| Bo'lim | Tavsif |
|---|---|
| 📦 Mahsulotlar | Qo'shish, tahrirlash (narx, rasm, tavsif...), faol/nofaol qilish |
| 🗂 Kategoriyalar | Yaratish va o'chirish |
| 📥 Kirim qilish | Yangi kelgan tovarni omborga kiritish (kelish narxi bilan) |
| 💵 Tezkor sotuv | Do'kondagi naqd savdoni 3 bosishda qayd qilish |
| 🧾 Buyurtmalar | Tasdiqlash → Yetkazish → (yoki Bekor qilish) — bir tugmada |
| 📊 Statistika | Kunlik/haftalik/oylik tushum, **sof foyda**, top mahsulotlar |
| 📤 Eksport | Ombor, savdolar, kirim-chiqim — CSV (Excel) fayl ko'rinishida |
| 📣 Xabar yuborish | Barcha mijozlarga e'lon/aksiya tarqatish |
| ⚙️ Sozlamalar | Do'kon nomi, manzil, ish vaqti va h.k. botning o'zidan o'zgartiriladi |

### 🤖 Avtomatik ishlaydi
- 🔔 Yangi buyurtma kelganda adminlarga **darhol xabar** boradi
- 📉 Buyurtma yaratilganda ombordan **avtomatik ayiriladi**, bekor qilinganda **avtomatik qaytariladi**
- ⚠️ Tovar minimal chegaradan kamayganda **ogohlantirish** keladi
- 📊 Har kuni kechqurun (standart 21:00) **kunlik hisobot** avtomatik yuboriladi
- 📈 Har dushanba 09:00 da **haftalik hisobot** yuboriladi
- 💬 Mijoz buyurtmasi tasdiqlanganda/yetkazilganda unga avtomatik xabar boradi
- 🧾 Har bir kirim-chiqim **harakatlar jurnaliga** yozib boriladi (audit)

## 🚀 O'rnatish

### 1. Bot yaratish
1. Telegram'da [@BotFather](https://t.me/BotFather) ga kiring
2. `/newbot` buyrug'ini yuboring, nom va username bering
3. Berilgan **tokenni** saqlab qo'ying

### 2. O'z ID raqamingizni bilish
[@userinfobot](https://t.me/userinfobot) ga kirib `/start` bosing — `Id` raqamini saqlang.

### 3. Sozlash va ishga tushirish
```bash
# Loyihani yuklab oling
git clone https://github.com/arslonbekovmirolimjon52-max/Telegram-bot.git
cd Telegram-bot

# Kutubxonalarni o'rnating (Python 3.10+ kerak)
pip install -r requirements.txt

# Sozlamalar faylini yarating
cp .env.example .env
# .env ni oching va BOT_TOKEN hamda ADMIN_IDS ni yozing

# Ishga tushiring
python bot.py
```

### 4. Birinchi qadamlar (admin sifatida)
1. Botga `/start`, keyin `/admin` yozing
2. **🗂 Kategoriyalar** → kategoriya yarating (masalan, «Ichimliklar»)
3. **📦 Mahsulotlar** → «➕ Yangi mahsulot» → 8 qadamli ustadan o'ting
4. **⚙️ Sozlamalar** → do'kon nomi, manzil, ish vaqtini kiriting
5. Tayyor! Mijozlar katalogni ko'rib buyurtma bera oladi 🎉

## ⚙️ .env sozlamalari

| O'zgaruvchi | Tavsif | Standart |
|---|---|---|
| `BOT_TOKEN` | @BotFather bergan token | — (majburiy) |
| `ADMIN_IDS` | Admin ID lari (vergul bilan: `123,456`) | — (majburiy) |
| `TIMEZONE` | Vaqt mintaqasi | `Asia/Tashkent` |
| `DB_PATH` | Baza fayli joyi | `data/shop.db` |
| `DAILY_REPORT_HOUR` | Kunlik hisobot soati (0–23) | `21` |
| `LOW_STOCK_DEFAULT` | Standart minimal qoldiq chegarasi | `5` |
| `CURRENCY` | Pul birligi | `so'm` |

## 📁 Loyiha tuzilishi

```
Telegram-bot/
├── bot.py                  # Ishga tushirish nuqtasi
├── config.py               # .env sozlamalari
├── states.py               # FSM (suhbat bosqichlari)
├── filters.py              # IsAdmin filtri
├── database/db.py          # SQLite: jadvallar va barcha so'rovlar
├── handlers/
│   ├── common.py           # /start, /help, bekor qilish
│   ├── catalog.py          # Katalog va qidiruv
│   ├── cart.py             # Savat va buyurtma rasmiylashtirish
│   ├── questions.py        # Savol-javob va fikrlar
│   ├── user_menu.py        # Buyurtmalarim, tavsiyalar, ma'lumot
│   ├── admin_panel.py      # Admin panel, e'lon, sozlamalar
│   ├── admin_products.py   # Mahsulotlar, kirim, tezkor sotuv
│   ├── admin_orders.py     # Buyurtmalarni boshqarish
│   └── admin_stats.py      # Statistika va eksport
├── keyboards/              # Tugmalar
├── utils/
│   ├── helpers.py          # Formatlash (pul, sana...)
│   ├── notify.py           # Xabarnomalar
│   ├── reports.py          # Hisobot matnlari
│   ├── exports.py          # CSV eksport
│   └── scheduler.py        # Avtomatik hisobotlar
└── tests/smoke_test.py     # Biznes-mantiq testi
```

## 🧪 Tekshirish

Telegram'siz, biznes-mantiqni sinash:
```bash
python tests/smoke_test.py
```

## 🖥 Serverda doimiy ishlatish (systemd)

`/etc/systemd/system/shopbot.service` fayli:
```ini
[Unit]
Description=Do'kon Telegram boti
After=network.target

[Service]
WorkingDirectory=/opt/Telegram-bot
ExecStart=/usr/bin/python3 /opt/Telegram-bot/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now shopbot
sudo systemctl status shopbot
```

## 💡 Tez-tez so'raladigan savollar

**Statistikada savdo qachon hisoblanadi?**
Buyurtma «📦 Yetkazildi» deb belgilanganda (tezkor sotuv esa darhol). Tushum va sof foyda shu savdolardan hisoblanadi.

**Sof foyda qanday hisoblanadi?**
(Sotish narxi − kelish narxi) × soni. Shuning uchun mahsulot qo'shganda kelish narxini kiritish tavsiya etiladi.

**Bazani qanday zaxiralayman?**
`data/shop.db` faylidan nusxa oling — barcha ma'lumot shu bitta faylda.

**Bir nechta admin bo'lishi mumkinmi?**
Ha: `ADMIN_IDS=111111,222222` — hammasiga buyurtma va hisobotlar boradi.
