# -*- coding: utf-8 -*-
"""
GULISTON ISH TOPISH BOTI (Optimallashtirilgan & Xavfsiz Versiya)
=============================================================
Guliston shahridagi ish o'rinlari haqida to'liq ma'lumot beruvchi Telegram bot.

Texnologiyalar: Python 3.10+, aiogram 3.x, SQLite3
Muallif: Professional Pair-Programmer (10 yillik tajriba bilan)
"""

import asyncio
import logging
import sqlite3
import datetime
import re
from os import getenv

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from aiogram.client.default import DefaultBotProperties
from dotenv import load_dotenv

# .env sozlamalarini yuklash
load_dotenv()

# ============================================================
# SOZLAMALAR (CONFIG)
# ============================================================
BOT_TOKEN = getenv("BOT_TOKEN")
ADMIN_IDS = [int(x.strip()) for x in getenv("ADMIN_IDS", "").split(",") if x.strip()]
DB_PATH = getenv("DB_PATH", "guliston_ish.db")
PAGE_SIZE_LIST = 15

# Log tizimi
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("guliston_ish_bot")

if not BOT_TOKEN:
    logger.critical("❌ BOT_TOKEN muhit o'zgaruvchisi topilmadi! Iltimos, .env faylini tekshiring.")
    exit(1)

logger.info(f"✅ Bot sozlamalari muvaffaqiyatli yuklandi.")
logger.info(f"⚙️ Baza yo'li: {DB_PATH}")
logger.info(f"🛠 Admin ID ro'yxati: {ADMIN_IDS}")

router = Router()

EMPLOYMENT_TYPES = ["To'liq stavka", "Yarim stavka", "Masofaviy", "Amaliyot/Stajirovka", "Kunlik ish"]

DEFAULT_CATEGORIES = [
    "Savdo va sotuv", "Qurilish", "Ta'lim", "Xizmat ko'rsatish",
    "IT va dasturlash", "Tibbiyot", "Transport / Haydovchi",
    "Ishlab chiqarish", "Ofis / Kotibiyat", "Boshqa",
]

# ============================================================
# DATABASE QATLAMI (Thread-Safe & Context-Managed)
# ============================================================
def get_conn():
    """SQLite ulanishini ochish va Row factory bilan sozlash"""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Ma'lumotlar bazasini va jadvallarni yaratish"""
    with get_conn() as conn:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                full_name TEXT,
                phone TEXT,
                username TEXT,
                is_blocked INTEGER DEFAULT 0,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER,
                title TEXT,
                description TEXT,
                employment_type TEXT,
                salary_min INTEGER,
                salary_max INTEGER,
                district TEXT,
                phone TEXT,
                contact_name TEXT,
                status TEXT DEFAULT 'approved',   -- approved / pending / rejected
                posted_by INTEGER,
                created_at TEXT,
                FOREIGN KEY(category_id) REFERENCES categories(id)
            );

            CREATE TABLE IF NOT EXISTS favorites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                job_id INTEGER,
                UNIQUE(user_id, job_id)
            );

            CREATE TABLE IF NOT EXISTS resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                full_name TEXT,
                phone TEXT,
                position TEXT,
                experience TEXT,
                description TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                category_id INTEGER,
                UNIQUE(user_id, category_id)
            );

            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER,
                user_id INTEGER,
                reason TEXT,
                created_at TEXT
            );
            """
        )
        conn.commit()

        # Birlamchi toifalarni kiritish
        cur.execute("SELECT COUNT(*) AS c FROM categories")
        if cur.fetchone()["c"] == 0:
            for name in DEFAULT_CATEGORIES:
                cur.execute("INSERT OR IGNORE INTO categories(name) VALUES (?)", (name,))
            conn.commit()
    logger.info("💾 Ma'lumotlar bazasi muvaffaqiyatli initsializatsiya qilindi.")


def now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------- users ----------
def get_user(telegram_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE telegram_id=?", (telegram_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def create_user(telegram_id: int, full_name: str, username: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT OR IGNORE INTO users(telegram_id, full_name, username, created_at) VALUES (?,?,?,?)",
            (telegram_id, full_name, username, now()),
        )
        conn.commit()


def set_user_phone(telegram_id: int, phone: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET phone=? WHERE telegram_id=?", (phone, telegram_id))
        conn.commit()


def get_all_users(only_with_phone=False):
    with get_conn() as conn:
        cur = conn.cursor()
        if only_with_phone:
            cur.execute("SELECT * FROM users WHERE phone IS NOT NULL")
        else:
            cur.execute("SELECT * FROM users")
        return [dict(row) for row in cur.fetchall()]


def is_admin(telegram_id: int) -> bool:
    return telegram_id in ADMIN_IDS


# ---------- categories ----------
def get_categories():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM categories ORDER BY name")
        return [dict(row) for row in cur.fetchall()]


def get_category(cat_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM categories WHERE id=?", (cat_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def add_category(name: str) -> bool:
    with get_conn() as conn:
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO categories(name) VALUES (?)", (name,))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False


def delete_category(cat_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM categories WHERE id=?", (cat_id,))
        cur.execute("DELETE FROM jobs WHERE category_id=?", (cat_id,))
        conn.commit()


# ---------- jobs ----------
def add_job(category_id, title, description, employment_type, salary_min, salary_max,
            district, phone, contact_name, status, posted_by):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO jobs(category_id, title, description, employment_type, salary_min,
               salary_max, district, phone, contact_name, status, posted_by, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (category_id, title, description, employment_type, salary_min, salary_max,
             district, phone, contact_name, status, posted_by, now()),
        )
        conn.commit()
        return cur.lastrowid


def get_job(job_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
        row = cur.fetchone()
        return dict(row) if row else None


def count_jobs(category_id=None, status="approved"):
    with get_conn() as conn:
        cur = conn.cursor()
        if category_id:
            cur.execute("SELECT COUNT(*) AS c FROM jobs WHERE status=? AND category_id=?", (status, category_id))
        else:
            cur.execute("SELECT COUNT(*) AS c FROM jobs WHERE status=?", (status,))
        row = cur.fetchone()
        return row["c"] if row else 0


def get_job_by_offset(category_id, offset, status="approved"):
    with get_conn() as conn:
        cur = conn.cursor()
        if category_id:
            cur.execute(
                "SELECT * FROM jobs WHERE status=? AND category_id=? ORDER BY created_at DESC LIMIT 1 OFFSET ?",
                (status, category_id, offset),
            )
        else:
            cur.execute(
                "SELECT * FROM jobs WHERE status=? ORDER BY created_at DESC LIMIT 1 OFFSET ?",
                (status, offset),
            )
        row = cur.fetchone()
        return dict(row) if row else None


def get_pending_jobs():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM jobs WHERE status='pending' ORDER BY created_at ASC")
        return [dict(row) for row in cur.fetchall()]


def update_job_status(job_id: int, status: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE jobs SET status=? WHERE id=?", (status, job_id))
        conn.commit()


def delete_job(job_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM jobs WHERE id=?", (job_id,))
        cur.execute("DELETE FROM favorites WHERE job_id=?", (job_id,))
        conn.commit()


def update_job_field(job_id: int, field: str, value):
    allowed = {"title", "description", "employment_type", "salary_min", "salary_max",
               "district", "phone", "contact_name"}
    if field not in allowed:
        return
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(f"UPDATE jobs SET {field}=? WHERE id=?", (value, job_id))
        conn.commit()


def search_jobs(keyword: str, limit=PAGE_SIZE_LIST):
    with get_conn() as conn:
        cur = conn.cursor()
        like = f"%{keyword}%"
        cur.execute(
            """SELECT * FROM jobs WHERE status='approved' AND
               (title LIKE ? OR description LIKE ? OR district LIKE ?)
               ORDER BY created_at DESC LIMIT ?""",
            (like, like, like, limit),
        )
        return [dict(row) for row in cur.fetchall()]


# ---------- favorites ----------
def add_favorite(user_id: int, job_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO favorites(user_id, job_id) VALUES (?,?)", (user_id, job_id))
            conn.commit()
        except sqlite3.IntegrityError:
            pass


def remove_favorite(user_id: int, job_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM favorites WHERE user_id=? AND job_id=?", (user_id, job_id))
        conn.commit()


def is_favorite(user_id: int, job_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM favorites WHERE user_id=? AND job_id=?", (user_id, job_id))
        return cur.fetchone() is not None


def get_favorites(user_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT jobs.* FROM jobs JOIN favorites ON jobs.id = favorites.job_id
               WHERE favorites.user_id=? ORDER BY favorites.id DESC""",
            (user_id,),
        )
        return [dict(row) for row in cur.fetchall()]


# ---------- resumes ----------
def add_resume(user_id, full_name, phone, position, experience, description):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO resumes(user_id, full_name, phone, position, experience, description, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (user_id, full_name, phone, position, experience, description, now()),
        )
        conn.commit()


def get_resumes():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM resumes ORDER BY created_at DESC")
        return [dict(row) for row in cur.fetchall()]


def get_user_resumes(user_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM resumes WHERE user_id=? ORDER BY created_at DESC", (user_id,))
        return [dict(row) for row in cur.fetchall()]


# ---------- subscriptions ----------
def add_subscription(user_id: int, category_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO subscriptions(user_id, category_id) VALUES (?,?)", (user_id, category_id))
            conn.commit()
        except sqlite3.IntegrityError:
            pass


def remove_subscription(user_id: int, category_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM subscriptions WHERE user_id=? AND category_id=?", (user_id, category_id))
        conn.commit()


def is_subscribed(user_id: int, category_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM subscriptions WHERE user_id=? AND category_id=?", (user_id, category_id))
        return cur.fetchone() is not None


def get_user_subscriptions(user_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT categories.* FROM categories JOIN subscriptions
               ON categories.id = subscriptions.category_id WHERE subscriptions.user_id=?""",
            (user_id,),
        )
        return [dict(row) for row in cur.fetchall()]


def get_subscribers_for_category(category_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT users.telegram_id FROM users JOIN subscriptions
               ON users.telegram_id = subscriptions.user_id WHERE subscriptions.category_id=?""",
            (category_id,),
        )
        return [row["telegram_id"] for row in cur.fetchall()]


# ---------- reports ----------
def add_report(job_id: int, user_id: int, reason: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO reports(job_id, user_id, reason, created_at) VALUES (?,?,?,?)",
            (job_id, user_id, reason, now()),
        )
        conn.commit()


def get_reports():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT reports.*, jobs.title AS job_title FROM reports
               LEFT JOIN jobs ON jobs.id = reports.job_id ORDER BY reports.created_at DESC"""
        )
        return [dict(row) for row in cur.fetchall()]


# ---------- statistika ----------
def get_stats():
    with get_conn() as conn:
        cur = conn.cursor()
        stats = {}
        cur.execute("SELECT COUNT(*) AS c FROM users")
        stats["users"] = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM jobs WHERE status='approved'")
        stats["jobs_approved"] = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM jobs WHERE status='pending'")
        stats["jobs_pending"] = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM resumes")
        stats["resumes"] = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM reports")
        stats["reports"] = cur.fetchone()["c"]
        cur.execute(
            """SELECT categories.name AS name, COUNT(jobs.id) AS c FROM categories
               LEFT JOIN jobs ON jobs.category_id = categories.id AND jobs.status='approved'
               GROUP BY categories.id ORDER BY c DESC LIMIT 5"""
        )
        stats["top_categories"] = [dict(row) for row in cur.fetchall()]
        return stats


# ============================================================
# FSM HOLATLARI
# ============================================================
class Reg(StatesGroup):
    phone = State()


class AddJob(StatesGroup):
    category = State()
    title = State()
    description = State()
    employment_type = State()
    salary_min = State()
    salary_max = State()
    district = State()
    phone = State()
    contact_name = State()


class SubmitJob(StatesGroup):
    category = State()
    title = State()
    description = State()
    employment_type = State()
    salary_min = State()
    salary_max = State()
    district = State()
    phone = State()
    contact_name = State()


class AddResume(StatesGroup):
    full_name = State()
    phone = State()
    position = State()
    experience = State()
    description = State()


class AddCategory(StatesGroup):
    name = State()


class Broadcast(StatesGroup):
    text = State()


class SearchKw(StatesGroup):
    keyword = State()


class EditJobFSM(StatesGroup):
    waiting_value = State()


class ReportFSM(StatesGroup):
    reason = State()


# ============================================================
# UTILS (Telefon raqami tozalash va tekshirish)
# ============================================================
def clean_and_validate_phone(phone_input: str) -> str | None:
    """O'zbekiston telefon raqamini tozalash va to'g'ri formatga keltirish"""
    cleaned = re.sub(r"[^\d+]", "", phone_input)
    if re.match(r"^\d{9}$", cleaned):
        return "+998" + cleaned
    if re.match(r"^998\d{9}$", cleaned):
        return "+" + cleaned
    if re.match(r"^\+998\d{9}$", cleaned):
        return cleaned
    return None


# ============================================================
# KLAVIATURALAR
# ============================================================
def phone_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)]],
        resize_keyboard=True,
    )


def main_menu_kb(telegram_id: int):
    rows = [
        [KeyboardButton(text="🔍 Ish qidirish"), KeyboardButton(text="📂 Kategoriyalar")],
        [KeyboardButton(text="⭐ Saqlangan e'lonlar"), KeyboardButton(text="🔔 Obunalarim")],
        [KeyboardButton(text="📝 Rezyume joylash"), KeyboardButton(text="📤 E'lon joylashtirish")],
        [KeyboardButton(text="ℹ️ Yordam")],
    ]
    if is_admin(telegram_id):
        rows.append([KeyboardButton(text="🛠 Admin panel")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def cancel_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Bekor qilish")]], resize_keyboard=True)


def categories_ikb(prefix="cat"):
    cats = get_categories()
    buttons = []
    row = []
    for i, c in enumerate(cats, 1):
        row.append(InlineKeyboardButton(text=c["name"], callback_data=f"{prefix}:{c['id']}"))
        if i % 2 == 0:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="🗂 Barcha ishlar", callback_data=f"{prefix}:0")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def employment_type_ikb(target: str):
    buttons = [[InlineKeyboardButton(text=t, callback_data=f"et:{target}:{t}")] for t in EMPLOYMENT_TYPES]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def job_nav_kb(job_id, category_id, offset, total, user_id):
    nav_row = []
    if offset > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data=f"nav:{category_id}:{offset-1}"))
    if offset < total - 1:
        nav_row.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data=f"nav:{category_id}:{offset+1}"))

    fav_text = "💔 Saqlanganlardan olib tashlash" if is_favorite(user_id, job_id) else "⭐ Saqlash"
    fav_cb = f"unfav:{job_id}:{category_id}:{offset}" if is_favorite(user_id, job_id) else f"fav:{job_id}:{category_id}:{offset}"

    rows = []
    if nav_row:
        rows.append(nav_row)
    rows.append([InlineKeyboardButton(text=fav_text, callback_data=fav_cb)])
    rows.append([InlineKeyboardButton(text="📞 Bog'lanish", callback_data=f"contact:{job_id}")])
    rows.append([InlineKeyboardButton(text="⚠️ Shikoyat qilish", callback_data=f"report:{job_id}")])
    rows.append([InlineKeyboardButton(text="🗂 Kategoriyalarga qaytish", callback_data="back_cats")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_menu_kb():
    rows = [
        [InlineKeyboardButton(text="➕ Ish qo'shish", callback_data="a_addjob")],
        [InlineKeyboardButton(text="📋 Ishlarni boshqarish", callback_data="a_managejobs:0")],
        [InlineKeyboardButton(text="✅ Tasdiqlash kutayotganlar", callback_data="a_pending")],
        [InlineKeyboardButton(text="🗂 Kategoriyalar", callback_data="a_categories")],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="a_stats")],
        [InlineKeyboardButton(text="📢 Xabar yuborish", callback_data="a_broadcast")],
        [InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="a_users")],
        [InlineKeyboardButton(text="📄 Rezyumelar", callback_data="a_resumes:0")],
        [InlineKeyboardButton(text="⚠️ Shikoyatlar", callback_data="a_reports")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ============================================================
# YORDAMCHI FUNKSIYALAR
# ============================================================
def format_job(job, category_name="—") -> str:
    salary = "Kelishilgan holda"
    if job["salary_min"] and job["salary_max"]:
        salary = f"{job['salary_min']:,} — {job['salary_max']:,} so'm".replace(",", " ")
    elif job["salary_min"]:
        salary = f"{job['salary_min']:,} so'mdan".replace(",", " ")

    text = (
        f"💼 <b>{job['title']}</b>\n"
        f"🗂 Kategoriya: {category_name}\n"
        f"📝 Tavsif: {job['description']}\n"
        f"⏰ Ish turi: {job['employment_type']}\n"
        f"💰 Maosh: {salary}\n"
        f"📍 Tuman/Manzil: {job['district']}\n"
        f"👤 Aloqa: {job['contact_name']}\n"
        f"📅 Joylashtirilgan: {job['created_at']}\n"
    )
    return text


async def notify_subscribers(bot: Bot, category_id: int, job_id: int):
    job = get_job(job_id)
    if not job:
        return
    cat = get_category(category_id)
    cat_name = cat["name"] if cat else "—"
    subscribers = get_subscribers_for_category(category_id)
    text = "🔔 Obuna bo'lgan kategoriyangizda yangi ish o'rni!\n\n" + format_job(job, cat_name)
    for tg_id in subscribers:
        try:
            await bot.send_message(tg_id, text)
        except Exception as e:
            logger.warning(f"Foydalanuvchiga xabar yuborib bo'lmadi {tg_id}: {e}")


# ============================================================
# START / RO'YXATDAN O'TISH
# ============================================================
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = get_user(message.from_user.id)
    if not user:
        create_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
        user = get_user(message.from_user.id)

    if not user["phone"]:
        await message.answer(
            "🏙 <b>Guliston ISH TOPISH botiga xush kelibsiz!</b>\n\n"
            "Ushbu bot orqali Guliston shahridagi bo'sh ish o'rinlari haqida to'liq "
            "ma'lumot olishingiz, o'z rezyumeni joylashingiz va hatto ish e'loni "
            "joylashtirishingiz mumkin.\n\n"
            "Davom etish uchun telefon raqamingizni yuboring 👇",
            reply_markup=phone_kb(),
        )
        await state.set_state(Reg.phone)
    else:
        await message.answer(
            f"Assalomu alaykum, {message.from_user.full_name}! 👋\nBosh menyu:",
            reply_markup=main_menu_kb(message.from_user.id),
        )


@router.message(Reg.phone, F.contact)
async def reg_phone_contact(message: Message, state: FSMContext):
    set_user_phone(message.from_user.id, message.contact.phone_number)
    await state.clear()
    await message.answer(
        "✅ Ro'yxatdan muvaffaqiyatli o'tdingiz!\n\nBosh menyu:",
        reply_markup=main_menu_kb(message.from_user.id),
    )


@router.message(Reg.phone, F.text)
async def reg_phone_text(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_any(message, state)
        return

    cleaned_phone = clean_and_validate_phone(message.text)
    if cleaned_phone:
        set_user_phone(message.from_user.id, cleaned_phone)
        await state.clear()
        await message.answer(
            "✅ Ro'yxatdan muvaffaqiyatli o'tdingiz!\n\nBosh menyu:",
            reply_markup=main_menu_kb(message.from_user.id),
        )
    else:
        await message.answer(
            "⚠️ Telefon raqami formati noto'g'ri.\n"
            "Iltimos, telefon raqamingizni +998901234567 ko'rinishida kiriting yoki pastdagi tugma orqali yuboring 📱",
            reply_markup=phone_kb()
        )


@router.message(Reg.phone)
async def reg_phone_invalid(message: Message):
    await message.answer("Iltimos, pastdagi tugma orqali telefon raqamingizni yuboring 📱", reply_markup=phone_kb())


# ============================================================
# BEKOR QILISH (universal)
# ============================================================
@router.message(F.text == "❌ Bekor qilish")
async def cancel_any(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Bekor qilindi. Bosh menyu:", reply_markup=main_menu_kb(message.from_user.id))


# ============================================================
# YORDAM
# ============================================================
@router.message(F.text == "ℹ️ Yordam")
async def help_handler(message: Message):
    await message.answer(
        "ℹ️ <b>Bot haqida qisqacha</b>\n\n"
        "🔍 <i>Ish qidirish</i> — kategoriya bo'yicha e'lonlarni birma-bir ko'ring\n"
        "📂 <i>Kategoriyalar</i> — barcha yo'nalishlar ro'yxati\n"
        "⭐ <i>Saqlangan</i> — yoqtirgan e'lonlaringiz\n"
        "🔔 <i>Obunalarim</i> — kategoriya bo'yicha yangi ish chiqsa xabar oling\n"
        "📝 <i>Rezyume joylash</i> — ish beruvchilar sizni topishi uchun\n"
        "📤 <i>E'lon joylashtirish</i> — o'zingiz ish e'loni joylang (admin tasdig'idan so'ng chiqadi)\n\n"
        "Savol va takliflar uchun admin bilan bog'laning."
    )


# ============================================================
# KATEGORIYALAR / ISH QIDIRISH (foydalanuvchi)
# ============================================================
@router.message(F.text.in_({"📂 Kategoriyalar", "🔍 Ish qidirish"}))
async def show_categories(message: Message):
    await message.answer(
        "🗂 Quyidagi kategoriyalardan birini tanlang yoki barcha ishlarni ko'ring:",
        reply_markup=categories_ikb("cat"),
    )
    await message.answer(
        "Yoki kalit so'z bo'yicha qidirish uchun quyidagi tugmani bosing.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔎 Kalit so'z bo'yicha qidirish", callback_data="kw_search")]]
        ),
    )


@router.callback_query(F.data == "kw_search")
async def kw_search_start(call: CallbackQuery, state: FSMContext):
    await call.message.answer("Qidiruv so'zini yuboring (masalan: sotuvchi, haydovchi, IT...):", reply_markup=cancel_kb())
    await state.set_state(SearchKw.keyword)
    await call.answer()


@router.message(SearchKw.keyword)
async def kw_search_result(message: Message, state: FSMContext):
    await state.clear()
    results = search_jobs(message.text.strip())
    if not results:
        await message.answer("😕 Hech narsa topilmadi. Boshqa so'z bilan urinib ko'ring.", reply_markup=main_menu_kb(message.from_user.id))
        return
    buttons = []
    for job in results:
        salary = f"{job['salary_min']:,} so'm".replace(",", " ") if job["salary_min"] else ""
        buttons.append([InlineKeyboardButton(text=f"{job['title']} — {salary}", callback_data=f"srjob:{job['id']}")])
    await message.answer(
        f"🔎 Natijalar ({len(results)} ta topildi):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await message.answer("Bosh menyu:", reply_markup=main_menu_kb(message.from_user.id))


@router.callback_query(F.data.startswith("srjob:"))
async def show_search_job(call: CallbackQuery):
    job_id = int(call.data.split(":")[1])
    job = get_job(job_id)
    if not job:
        await call.answer("E'lon topilmadi.", show_alert=True)
        return
    cat = get_category(job["category_id"])
    cat_name = cat["name"] if cat else "—"
    fav_text = "💔 Saqlanganlardan olib tashlash" if is_favorite(call.from_user.id, job_id) else "⭐ Saqlash"
    fav_cb = f"unfav:{job_id}:0:0" if is_favorite(call.from_user.id, job_id) else f"fav:{job_id}:0:0"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=fav_text, callback_data=fav_cb)],
            [InlineKeyboardButton(text="📞 Bog'lanish", callback_data=f"contact:{job_id}")],
            [InlineKeyboardButton(text="⚠️ Shikoyat qilish", callback_data=f"report:{job_id}")],
        ]
    )
    await call.message.answer(format_job(job, cat_name), reply_markup=kb)
    await call.answer()


@router.callback_query(F.data.startswith("cat:"))
async def browse_category(call: CallbackQuery):
    category_id = int(call.data.split(":")[1]) or None
    total = count_jobs(category_id)
    if total == 0:
        await call.answer("Bu bo'limda hozircha e'lon yo'q.", show_alert=True)
        return
    job = get_job_by_offset(category_id, 0)
    cat = get_category(category_id) if category_id else None
    cat_name = cat["name"] if cat else "Barcha ishlar"
    text = f"📂 {cat_name} ({total} ta e'lon)\n\n" + format_job(job, cat_name)
    kb = job_nav_kb(job["id"], category_id or 0, 0, total, call.from_user.id)
    try:
        await call.message.edit_text(text, reply_markup=kb)
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("nav:"))
async def navigate_job(call: CallbackQuery):
    _, category_id, offset = call.data.split(":")
    category_id = int(category_id) or None
    offset = int(offset)
    total = count_jobs(category_id)
    job = get_job_by_offset(category_id, offset)
    if not job:
        await call.answer("E'lon topilmadi.", show_alert=True)
        return
    cat = get_category(category_id) if category_id else None
    cat_name = cat["name"] if cat else "Barcha ishlar"
    text = f"📂 {cat_name} ({total} ta e'lon)\n\n" + format_job(job, cat_name)
    kb = job_nav_kb(job["id"], category_id or 0, offset, total, call.from_user.id)
    try:
        await call.message.edit_text(text, reply_markup=kb)
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data == "back_cats")
async def back_to_categories(call: CallbackQuery):
    try:
        await call.message.edit_text("🗂 Kategoriyalardan birini tanlang:", reply_markup=categories_ikb("cat"))
    except Exception:
        pass
    await call.answer()


# ============================================================
# UX REFRESH TIZIMI (Qidiruv & Saqlanganlar uchun to'g'ri yangilash)
# ============================================================
async def search_job_refresh(call: CallbackQuery, job_id: int):
    job = get_job(job_id)
    if not job:
        return
    cat = get_category(job["category_id"])
    cat_name = cat["name"] if cat else "—"
    fav_text = "💔 Saqlanganlardan olib tashlash" if is_favorite(call.from_user.id, job_id) else "⭐ Saqlash"
    fav_cb = f"unfav:{job_id}:0:0" if is_favorite(call.from_user.id, job_id) else f"fav:{job_id}:0:0"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=fav_text, callback_data=fav_cb)],
            [InlineKeyboardButton(text="📞 Bog'lanish", callback_data=f"contact:{job_id}")],
            [InlineKeyboardButton(text="⚠️ Shikoyat qilish", callback_data=f"report:{job_id}")],
        ]
    )
    try:
        await call.message.edit_reply_markup(reply_markup=kb)
    except Exception:
        pass


async def navigate_job_refresh(call: CallbackQuery, category_id, offset):
    total = count_jobs(category_id)
    job = get_job_by_offset(category_id, offset) if total else None
    if not job:
        return
    cat = get_category(category_id) if category_id else None
    cat_name = cat["name"] if cat else "Barcha ishlar"
    text = f"📂 {cat_name} ({total} ta e'lon)\n\n" + format_job(job, cat_name)
    kb = job_nav_kb(job["id"], category_id or 0, offset, total, call.from_user.id)
    try:
        await call.message.edit_text(text, reply_markup=kb)
    except Exception:
        pass


@router.callback_query(F.data.startswith("fav:"))
async def fav_add(call: CallbackQuery):
    _, job_id, category_id, offset = call.data.split(":")
    job_id = int(job_id)
    category_id = int(category_id)
    offset = int(offset)
    add_favorite(call.from_user.id, job_id)
    await call.answer("⭐ Saqlandi!")
    if category_id == 0:
        await search_job_refresh(call, job_id)
    else:
        await navigate_job_refresh(call, category_id or None, offset)


@router.callback_query(F.data.startswith("unfav:"))
async def fav_remove(call: CallbackQuery):
    _, job_id, category_id, offset = call.data.split(":")
    job_id = int(job_id)
    category_id = int(category_id)
    offset = int(offset)
    remove_favorite(call.from_user.id, job_id)
    await call.answer("Saqlanganlardan olib tashlandi.")
    if category_id == 0:
        await search_job_refresh(call, job_id)
    elif category_id == -1:
        try:
            await call.message.delete()
        except Exception:
            await call.message.edit_text("❌ Ushbu e'lon saqlanganlardan olib tashlandi.")
    else:
        await navigate_job_refresh(call, category_id or None, offset)


@router.callback_query(F.data.startswith("contact:"))
async def contact_job(call: CallbackQuery):
    job_id = int(call.data.split(":")[1])
    job = get_job(job_id)
    if not job:
        await call.answer("Topilmadi", show_alert=True)
        return
    await call.answer()
    await call.message.answer(
        f"📞 Bog'lanish uchun:\n👤 {job['contact_name']}\n☎️ {job['phone']}"
    )


@router.callback_query(F.data.startswith("report:"))
async def report_start(call: CallbackQuery, state: FSMContext):
    job_id = int(call.data.split(":")[1])
    await state.update_data(report_job_id=job_id)
    await state.set_state(ReportFSM.reason)
    await call.message.answer(
        "⚠️ Shikoyat sababini qisqacha yozing (masalan: firibgarlik, noto'g'ri ma'lumon, spam):",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(ReportFSM.reason)
async def report_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    add_report(data["report_job_id"], message.from_user.id, message.text.strip())
    await state.clear()
    await message.answer("✅ Shikoyatingiz qabul qilindi. Admin ko'rib chiqadi.", reply_markup=main_menu_kb(message.from_user.id))


# ============================================================
# SAQLANGANLAR / OBUNALAR
# ============================================================
@router.message(F.text == "⭐ Saqlangan e'lonlar")
async def show_favorites_handler(message: Message):
    favs = get_favorites(message.from_user.id)
    if not favs:
        await message.answer("Sizda saqlangan e'lonlar yo'q.")
        return
    for job in favs:
        cat = get_category(job["category_id"])
        cat_name = cat["name"] if cat else "—"
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💔 Olib tashlash", callback_data=f"unfav:{job['id']}:-1:0")],
                [InlineKeyboardButton(text="📞 Bog'lanish", callback_data=f"contact:{job['id']}")],
            ]
        )
        await message.answer(format_job(job, cat_name), reply_markup=kb)


@router.message(F.text == "🔔 Obunalarim")
async def show_subscriptions(message: Message):
    subs = get_user_subscriptions(message.from_user.id)
    text = "🔔 Sizning obunalaringiz:\n\n"
    if subs:
        text += "\n".join(f"• {s['name']}" for s in subs)
    else:
        text += "Hozircha obunangiz yo'q."
    await message.answer(text, reply_markup=subscribe_ikb(message.from_user.id))


def subscribe_ikb(user_id):
    cats = get_categories()
    rows = []
    for c in cats:
        subscribed = is_subscribed(user_id, c["id"])
        label = f"✅ {c['name']}" if subscribed else f"➕ {c['name']}"
        cb = f"unsub:{c['id']}" if subscribed else f"sub:{c['id']}"
        rows.append([InlineKeyboardButton(text=label, callback_data=cb)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data.startswith("sub:"))
async def sub_add(call: CallbackQuery):
    cat_id = int(call.data.split(":")[1])
    add_subscription(call.from_user.id, cat_id)
    await call.answer("Obuna bo'ldingiz ✅")
    try:
        await call.message.edit_reply_markup(reply_markup=subscribe_ikb(call.from_user.id))
    except Exception:
        pass


@router.callback_query(F.data.startswith("unsub:"))
async def sub_remove(call: CallbackQuery):
    cat_id = int(call.data.split(":")[1])
    remove_subscription(call.from_user.id, cat_id)
    await call.answer("Obunadan chiqdingiz")
    try:
        await call.message.edit_reply_markup(reply_markup=subscribe_ikb(call.from_user.id))
    except Exception:
        pass


# ============================================================
# REZYUME JOYLASH
# ============================================================
@router.message(F.text == "📝 Rezyume joylash")
async def resume_start(message: Message, state: FSMContext):
    await state.set_state(AddResume.full_name)
    await message.answer("👤 To'liq ismingizni kiriting:", reply_markup=cancel_kb())


@router.message(AddResume.full_name)
async def resume_full_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text.strip())
    await state.set_state(AddResume.phone)
    await message.answer("☎️ Telefon raqamingizni kiriting (masalan: +998901234567):")


@router.message(AddResume.phone)
async def resume_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(AddResume.position)
    await message.answer("💼 Qaysi lavozim/soha bo'yicha ish qidiryapsiz?")


@router.message(AddResume.position)
async def resume_position(message: Message, state: FSMContext):
    await state.update_data(position=message.text.strip())
    await state.set_state(AddResume.experience)
    await message.answer("📆 Ish tajribangiz haqida qisqacha yozing (yo'q bo'lsa \"yo'q\" deb yozing):")


@router.message(AddResume.experience)
async def resume_experience(message: Message, state: FSMContext):
    await state.update_data(experience=message.text.strip())
    await state.set_state(AddResume.description)
    await message.answer("📝 O'zingiz haqingizda qo'shimcha ma'lumot yozing (ko'nikmalar va h.k.):")


@router.message(AddResume.description)
async def resume_description(message: Message, state: FSMContext):
    data = await state.get_data()
    add_resume(
        message.from_user.id, data["full_name"], data["phone"],
        data["position"], data["experience"], message.text.strip(),
    )
    await state.clear()
    await message.answer(
        "✅ Rezyumeningiz muvaffaqiyatli saqlandi! Ish beruvchilar siz bilan bog'lanishlari mumkin.",
        reply_markup=main_menu_kb(message.from_user.id),
    )


# ============================================================
# FOYDALANUVCHI TOMONIDAN E'LON JOYLASHTIRISH (moderatsiya bilan)
# ============================================================
@router.message(F.text == "📤 E'lon joylashtirish")
async def submit_job_start(message: Message, state: FSMContext):
    await state.set_state(SubmitJob.category)
    await message.answer(
        "📤 Ish e'loni joylashtirish.\nAvval kategoriyani tanlang:",
        reply_markup=categories_ikb("subcat"),
    )


@router.callback_query(SubmitJob.category, F.data.startswith("subcat:"))
async def submit_job_category(call: CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split(":")[1])
    if cat_id == 0:
        await call.answer("Iltimos, aniq kategoriya tanlang.", show_alert=True)
        return
    await state.update_data(category_id=cat_id)
    await state.set_state(SubmitJob.title)
    await call.message.answer("📌 Ish nomini kiriting (masalan: Sotuvchi kerak):", reply_markup=cancel_kb())
    await call.answer()


@router.message(SubmitJob.title)
async def submit_job_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(SubmitJob.description)
    await message.answer("📝 Ish tavsifini kiriting (talablar, vazifalar va h.k.):")


@router.message(SubmitJob.description)
async def submit_job_description(message: Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(SubmitJob.employment_type)
    await message.answer("⏰ Ish turini tanlang:", reply_markup=employment_type_ikb("submit"))


@router.callback_query(SubmitJob.employment_type, F.data.startswith("et:submit:"))
async def submit_job_type(call: CallbackQuery, state: FSMContext):
    etype = call.data.split(":", 2)[2]
    await state.update_data(employment_type=etype)
    await state.set_state(SubmitJob.salary_min)
    await call.message.answer("💰 Minimal maoshni kiriting (so'mda, raqam bilan, masalan: 3000000):", reply_markup=cancel_kb())
    await call.answer()


@router.message(SubmitJob.salary_min)
async def submit_job_salary_min(message: Message, state: FSMContext):
    val = "".join(ch for ch in message.text if ch.isdigit())
    await state.update_data(salary_min=int(val) if val else 0)
    await state.set_state(SubmitJob.salary_max)
    await message.answer("💰 Maksimal maoshni kiriting (bilmasangiz, xuddi shu raqamni yozing):")


@router.message(SubmitJob.salary_max)
async def submit_job_salary_max(message: Message, state: FSMContext):
    val = "".join(ch for ch in message.text if ch.isdigit())
    await state.update_data(salary_max=int(val) if val else 0)
    await state.set_state(SubmitJob.district)
    await message.answer("📍 Tuman/manzilni kiriting (masalan: Guliston, Mustaqillik ko'chasi):")


@router.message(SubmitJob.district)
async def submit_job_district(message: Message, state: FSMContext):
    await state.update_data(district=message.text.strip())
    await state.set_state(SubmitJob.phone)
    await message.answer("☎️ Bog'lanish uchun telefon raqamini kiriting:")


@router.message(SubmitJob.phone)
async def submit_job_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(SubmitJob.contact_name)
    await message.answer("👤 Bog'lanish uchun mas'ul shaxs ismini kiriting:")


@router.message(SubmitJob.contact_name)
async def submit_job_contact_name(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    job_id = add_job(
        data["category_id"], data["title"], data["description"], data["employment_type"],
        data["salary_min"], data["salary_max"], data["district"], data["phone"],
        message.text.strip(), status="pending", posted_by=message.from_user.id,
    )
    await state.clear()
    await message.answer(
        "✅ E'loningiz qabul qilindi! Admin tomonidan tekshirilgach, e'lonlar ro'yxatida chiqadi.",
        reply_markup=main_menu_kb(message.from_user.id),
    )
    for admin_id in ADMIN_IDS:
        try:
            job = get_job(job_id)
            cat = get_category(data["category_id"])
            await bot.send_message(
                admin_id,
                "🆕 Yangi e'lon tasdiqlash uchun yuborildi!\n\n" + format_job(job, cat["name"] if cat else "—"),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"ap:{job_id}"),
                            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"rj:{job_id}"),
                        ]
                    ]
                ),
            )
        except Exception as e:
            logger.warning(f"Adminga xabar yuborilmadi: {e}")


# ============================================================
# ADMIN PANEL
# ============================================================
@router.message(Command("admin"))
@router.message(F.text == "🛠 Admin panel")
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔️ Sizda admin huquqi yo'q.")
        return
    await message.answer("🛠 <b>Admin panel</b>", reply_markup=admin_menu_kb())


@router.callback_query(F.data == "a_stats")
async def admin_stats(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    s = get_stats()
    top_cats = "\n".join(f"  • {c['name']}: {c['c']} ta" for c in s["top_categories"]) or "  —"
    text = (
        "📊 <b>Statistika</b>\n\n"
        f"👥 Foydalanuvchilar: {s['users']}\n"
        f"✅ Faol e'lonlar: {s['jobs_approved']}\n"
        f"⏳ Tasdiq kutayotgan: {s['jobs_pending']}\n"
        f"📄 Rezyumelar: {s['resumes']}\n"
        f"⚠️ Shikoyatlar: {s['reports']}\n\n"
        f"🏆 Top kategoriyalar:\n{top_cats}"
    )
    await call.message.answer(text)
    await call.answer()


@router.callback_query(F.data == "a_pending")
async def admin_pending(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    jobs = get_pending_jobs()
    if not jobs:
        await call.message.answer("✅ Tasdiqlanishi kerak bo'lgan e'lonlar yo'q.")
        await call.answer()
        return
    for job in jobs:
        cat = get_category(job["category_id"])
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"ap:{job['id']}"),
                InlineKeyboardButton(text="❌ Rad etish", callback_data=f"rj:{job['id']}"),
            ]]
        )
        await call.message.answer(format_job(job, cat["name"] if cat else "—"), reply_markup=kb)
    await call.answer()


@router.callback_query(F.data.startswith("ap:"))
async def admin_approve(call: CallbackQuery, bot: Bot):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    job_id = int(call.data.split(":")[1])
    update_job_status(job_id, "approved")
    job = get_job(job_id)
    await call.answer("✅ Tasdiqlandi")
    await call.message.answer(f"✅ E'lon tasdiqlandi: {job['title']}")
    await notify_subscribers(bot, job["category_id"], job_id)
    if job["posted_by"]:
        try:
            await bot.send_message(job["posted_by"], f"✅ Sizning e'loningiz tasdiqlandi va chop etildi:\n\n{job['title']}")
        except Exception:
            pass


@router.callback_query(F.data.startswith("rj:"))
async def admin_reject(call: CallbackQuery, bot: Bot):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    job_id = int(call.data.split(":")[1])
    job = get_job(job_id)
    update_job_status(job_id, "rejected")
    await call.answer("❌ Rad etildi")
    await call.message.answer(f"❌ E'lon rad etildi: {job['title']}")
    if job["posted_by"]:
        try:
            await bot.send_message(job["posted_by"], f"❌ Sizning \"{job['title']}\" e'loningiz rad etildi.")
        except Exception:
            pass


@router.callback_query(F.data == "a_addjob")
async def admin_add_job_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    await state.set_state(AddJob.category)
    await call.message.answer("Kategoriyani tanlang:", reply_markup=categories_ikb("acat"))
    await call.answer()


@router.callback_query(AddJob.category, F.data.startswith("acat:"))
async def admin_add_job_cat(call: CallbackQuery, state: FSMContext):
    cat_id = int(call.data.split(":")[1])
    if cat_id == 0:
        await call.answer("Aniq kategoriya tanlang.", show_alert=True)
        return
    await state.update_data(category_id=cat_id)
    await state.set_state(AddJob.title)
    await call.message.answer("📌 Ish nomini kiriting:", reply_markup=cancel_kb())
    await call.answer()


@router.message(AddJob.title)
async def admin_add_job_title(message: Message, state: FSMContext):
    await state.update_data(title=message.text.strip())
    await state.set_state(AddJob.description)
    await message.answer("📝 Tavsifni kiriting:")


@router.message(AddJob.description)
async def admin_add_job_desc(message: Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(AddJob.employment_type)
    await message.answer("⏰ Ish turini tanlang:", reply_markup=employment_type_ikb("admin"))


@router.callback_query(AddJob.employment_type, F.data.startswith("et:admin:"))
async def admin_add_job_type(call: CallbackQuery, state: FSMContext):
    etype = call.data.split(":", 2)[2]
    await state.update_data(employment_type=etype)
    await state.set_state(AddJob.salary_min)
    await call.message.answer("💰 Minimal maosh (so'm):", reply_markup=cancel_kb())
    await call.answer()


@router.message(AddJob.salary_min)
async def admin_add_job_smin(message: Message, state: FSMContext):
    val = "".join(ch for ch in message.text if ch.isdigit())
    await state.update_data(salary_min=int(val) if val else 0)
    await state.set_state(AddJob.salary_max)
    await message.answer("💰 Maksimal maosh (so'm):")


@router.message(AddJob.salary_max)
async def admin_add_job_smax(message: Message, state: FSMContext):
    val = "".join(ch for ch in message.text if ch.isdigit())
    await state.update_data(salary_max=int(val) if val else 0)
    await state.set_state(AddJob.district)
    await message.answer("📍 Tuman/manzil:")


@router.message(AddJob.district)
async def admin_add_job_district(message: Message, state: FSMContext):
    await state.update_data(district=message.text.strip())
    await state.set_state(AddJob.phone)
    await message.answer("☎️ Aloqa telefon raqami:")


@router.message(AddJob.phone)
async def admin_add_job_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text.strip())
    await state.set_state(AddJob.contact_name)
    await message.answer("👤 Mas'ul shaxs ismi:")


@router.message(AddJob.contact_name)
async def admin_add_job_contact(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    job_id = add_job(
        data["category_id"], data["title"], data["description"], data["employment_type"],
        data["salary_min"], data["salary_max"], data["district"], data["phone"],
        message.text.strip(), status="approved", posted_by=message.from_user.id,
    )
    await state.clear()
    await message.answer("✅ Ish e'loni muvaffaqiyatli qo'shildi!", reply_markup=main_menu_kb(message.from_user.id))
    await notify_subscribers(bot, data["category_id"], job_id)


@router.callback_query(F.data == "a_categories")
async def admin_categories(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    cats = get_categories()
    rows = [[InlineKeyboardButton(text=f"🗑 {c['name']}", callback_data=f"delcat:{c['id']}")] for c in cats]
    rows.append([InlineKeyboardButton(text="➕ Yangi kategoriya qo'shish", callback_data="addcat")])
    await call.message.answer("🗂 Kategoriyalar (o'chirish uchun bosing):", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await call.answer()


@router.callback_query(F.data == "addcat")
async def admin_addcat_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(AddCategory.name)
    await call.message.answer("Yangi kategoriya nomini kiriting:", reply_markup=cancel_kb())
    await call.answer()


@router.message(AddCategory.name)
async def admin_addcat_finish(message: Message, state: FSMContext):
    ok = add_category(message.text.strip())
    await state.clear()
    if ok:
        await message.answer("✅ Kategoriya qo'shildi.", reply_markup=main_menu_kb(message.from_user.id))
    else:
        await message.answer("⚠️ Bu kategoriya allaqachon mavjud.", reply_markup=main_menu_kb(message.from_user.id))


@router.callback_query(F.data.startswith("delcat:"))
async def admin_delcat(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    cat_id = int(call.data.split(":")[1])
    delete_category(cat_id)
    await call.answer("🗑 O'chirildi (unga tegishli barcha e'lonlar bilan birga).")
    try:
        await call.message.delete()
    except Exception:
        pass


@router.callback_query(F.data.startswith("a_managejobs:"))
async def admin_manage_jobs(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    offset = int(call.data.split(":")[1])
    total = count_jobs(None, "approved")
    if total == 0:
        await call.message.answer("Faol e'lonlar yo'q.")
        await call.answer()
        return
    job = get_job_by_offset(None, offset, "approved")
    cat = get_category(job["category_id"])
    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"a_managejobs:{offset-1}"))
    if offset < total - 1:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"a_managejobs:{offset+1}"))
    kb_rows = []
    if nav:
        kb_rows.append(nav)
    kb_rows.append([InlineKeyboardButton(text="✏️ Tahrirlash", callback_data=f"a_edit:{job['id']}")])
    kb_rows.append([InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"a_del:{job['id']}")])
    text = f"📋 Ish boshqaruvi ({offset+1}/{total})\n\n" + format_job(job, cat["name"] if cat else "—")
    try:
        await call.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))
    except Exception:
        pass
    await call.answer()


@router.callback_query(F.data.startswith("a_del:"))
async def admin_delete_job(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    job_id = int(call.data.split(":")[1])
    delete_job(job_id)
    await call.answer("🗑 O'chirildi")
    await call.message.answer("✅ E'lon o'chirildi.")


EDIT_FIELDS = {
    "title": "Ish nomi", "description": "Tavsif", "employment_type": "Ish turi",
    "salary_min": "Minimal maosh", "salary_max": "Maksimal maosh",
    "district": "Tuman/manzil", "phone": "Telefon", "contact_name": "Mas'ul shaxs",
}


@router.callback_query(F.data.startswith("a_edit:"))
async def admin_edit_job_menu(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    job_id = int(call.data.split(":")[1])
    rows = [[InlineKeyboardButton(text=label, callback_data=f"a_ef:{job_id}:{field}")] for field, label in EDIT_FIELDS.items()]
    await call.message.answer("Qaysi maydonni tahrirlaysiz?", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await call.answer()


@router.callback_query(F.data.startswith("a_ef:"))
async def admin_edit_field_start(call: CallbackQuery, state: FSMContext):
    _, job_id, field = call.data.split(":")
    await state.update_data(edit_job_id=int(job_id), edit_field=field)
    await state.set_state(EditJobFSM.waiting_value)
    await call.message.answer(f"Yangi qiymatni kiriting ({EDIT_FIELDS[field]}):", reply_markup=cancel_kb())
    await call.answer()


@router.message(EditJobFSM.waiting_value)
async def admin_edit_field_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    field = data["edit_field"]
    value = message.text.strip()
    if field in ("salary_min", "salary_max"):
        digits = "".join(ch for ch in value if ch.isdigit())
        value = int(digits) if digits else 0
    update_job_field(data["edit_job_id"], field, value)
    await state.clear()
    await message.answer("✅ Yangilandi!", reply_markup=main_menu_kb(message.from_user.id))


@router.callback_query(F.data == "a_broadcast")
async def admin_broadcast_start(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    await state.set_state(Broadcast.text)
    await call.message.answer("📢 Barcha foydalanuvchilarga yuboriladigan xabar matnini kiriting:", reply_markup=cancel_kb())
    await call.answer()


@router.message(Broadcast.text)
async def admin_broadcast_send(message: Message, state: FSMContext, bot: Bot):
    await state.clear()
    users = get_all_users()
    sent, failed = 0, 0
    await message.answer(f"⏳ {len(users)} ta foydalanuvchiga yuborilmoqda...")
    for u in users:
        try:
            await bot.send_message(u["telegram_id"], message.text)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await message.answer(f"✅ Yuborildi: {sent} ta\n❌ Yuborilmadi: {failed} ta", reply_markup=main_menu_kb(message.from_user.id))


@router.callback_query(F.data == "a_users")
async def admin_users(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    users = get_all_users()
    text = f"👥 Jami foydalanuvchilar: {len(users)}\n\n"
    lines = []
    for u in users[:50]:
        lines.append(f"• {u['full_name']} — {u['phone'] or 'raqam yo\u2019q'}")
    text += "\n".join(lines)
    if len(users) > 50:
        text += f"\n\n...va yana {len(users)-50} ta foydalanuvchi."
    await call.message.answer(text)
    await call.answer()


@router.callback_query(F.data.startswith("a_resumes:"))
async def admin_resumes(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    resumes = get_resumes()
    if not resumes:
        await call.message.answer("Hozircha rezyumelar yo'q.")
        await call.answer()
        return
    for r in resumes[:20]:
        text = (
            f"📄 <b>{r['full_name']}</b>\n"
            f"💼 Lavozim: {r['position']}\n"
            f"☎️ Telefon: {r['phone']}\n"
            f"📆 Tajriba: {r['experience']}\n"
            f"📝 Qo'shimcha: {r['description']}\n"
            f"📅 Sana: {r['created_at']}"
        )
        await call.message.answer(text)
    await call.answer()


@router.callback_query(F.data == "a_reports")
async def admin_reports(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        return await call.answer("⛔️", show_alert=True)
    reports = get_reports()
    if not reports:
        await call.message.answer("Shikoyatlar yo'q.")
        await call.answer()
        return
    for r in reports[:20]:
        text = (
            f"⚠️ E'lon: {r['job_title'] or '(o\u2018chirilgan)'}\n"
            f"📝 Sabab: {r['reason']}\n"
            f"📅 Sana: {r['created_at']}"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🗑 E'lonni o'chirish", callback_data=f"a_del:{r['job_id']}")]]
        ) if r["job_id"] else None
        await call.message.answer(text, reply_markup=kb)
    await call.answer()


# ============================================================
# NOMA'LUM XABARLAR
# ============================================================
@router.message()
async def fallback(message: Message):
    await message.answer(
        "Kechirasiz, tushunmadim 🤔\nBosh menyudan foydalaning:",
        reply_markup=main_menu_kb(message.from_user.id),
    )


# ============================================================
# ISHGA TUSHIRISH
# ============================================================
async def main():
    init_db()
    # default parse mode ni HTML qilib sozlaymiz
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    logger.info("🤖 Bot ishga tushishga tayyor...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot to'xtatildi.")
