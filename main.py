# -*- coding: utf-8 -*-
"""
BİZNES BOSHLASH MASLAHATChISI BOTI (Biznes Advisor Bot)
======================================================
Foydalanuvchilarga biznes g'oyalar beruvchi, biznes reja tuzishga
ko'maklashuvchi va moliyaviy hisob-kitoblarni amalga oshiruvchi Telegram bot.

Muallif: 10 yillik tajribaga ega Professional Dasturchi
Texnologiyalar: Python 3.10+, aiogram 3.x, SQLite3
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
DB_PATH = getenv("DB_PATH", "biznes_advisor.db")

# Log tizimi
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("biznes_advisor_bot")

if not BOT_TOKEN:
    logger.critical("❌ BOT_TOKEN muhit o'zgaruvchisi topilmadi! Iltimos, .env faylini tekshiring.")
    exit(1)

logger.info(f"✅ Bot sozlamalari muvaffaqiyatli yuklandi.")
logger.info(f"⚙️ Baza yo'li: {DB_PATH}")

router = Router()

# ============================================================
# BIZNES G'OYALAR BAZASI (Memory Database)
# ============================================================
CATEGORIES = {
    "crafts": "📿 Biser va Qo'l mehnati",
    "bakery": "🍰 Pishiriqlar va Shirinliklar",
    "sales": "🛍 Savdo va Onlayn do'kon",
    "services": "🧹 Xizmat ko'rsatish sohalari",
    "digital": "💻 IT, Freelance va Raqamli biznes"
}

BUSINESS_IDEAS = {
    "biser": {
        "category": "crafts",
        "title": "Biser (Munchoqli taqinchoqlar) tikish",
        "capital": "300,000 - 800,000 so'm",
        "tools": "Turli rangdagi biserlar (munchoqlar), maxsus igna, baliq ovi ipi (leska), furnituralar (qulflar, uzuk asoslari), to'qish stanogi (ixtiyoriy, qo'lda ham yasaladi).",
        "description": "Biser to'qish va zargarlik buyumlari (uzuk, marjon, braslet) tayyorlash hozirda yoshlar va ayollar orasida juda ommabop. Kam sarmoya bilan uyda o'tirib boshlash mumkin.",
        "steps": (
            "1. YouTube yoki Instagramdan tekin darslar yordamida asosiy to'qish usullarini o'rganing.\n"
            "2. Birlamchi materiallarni ulgurji bo'lgan Chorsu yoki mahalliy kantselyariya do'konlaridan arzon narxda sotib oling.\n"
            "3. Ilk namunalarni (kamida 10-15 xil dizayn) yasab, yaqinlaringizga sovg'a qiling va ulardan fikr oling.\n"
            "4. Estetik, chiroyli rasm va videolar olib, Instagram, Telegram va TikTok ijtimoiy tarmoqlarida sahifa oching va ularni joylashtiring."
        ),
        "marketing": "Pinterestdan chiroyli dizaynlarni oling, chiroyli qadoqlashga e'tibor bering, mijozlarga kichik sovg'alar yuboring va bloggerlarga reklama bering.",
        "profit": "Bitta chiroyli munchoqli uzukning tannarxi 5,000 so'm, sotilishi 35,000 so'mdan 60,000 so'mgacha. Sof foyda 80% dan oshadi."
    },
    "sham": {
        "category": "crafts",
        "title": "Tabiiy sham va sovun ishlab chiqarish",
        "capital": "500,000 - 1,500,000 so'm",
        "tools": "Soya yoki asalari mumi (vosk), xushbo'y moylar, sham iplari (fitil), silikon qoliplar, sham quyish uchun idish, bo'yoqlar.",
        "description": "Estetik, tabiiy va xushbo'y shamlar uylarga shinamlik berish va sovg'a sifatida juda ko'p sotib olinadi. Sovun tayyorlash ham xuddi shunday texnologiyaga asoslangan.",
        "steps": (
            "1. Soya mumi bilan ishlash va harorat rejimlarini o'rganing (vosk juda issiq bo'lsa xiralashadi).\n"
            "2. Chiroyli shaklli silikon qoliplar va xushbo'y hidlar sotib oling.\n"
            "3. O'zingizning logotipingiz bilan chiroyli qadoqlar buyurtma qiling (brending muhim!).\n"
            "4. Instagram sahifa ochib, shamlarning yonish jarayoni haqida estetik videolar (Reels) yuklang."
        ),
        "marketing": "Sovg'abop to'plamlar (Gift box) yarating, bayramlar oldidan (8-mart, Yangi yil, tug'ilgan kunlar) faol reklama bering.",
        "profit": "Bitta sham tannarxi 15,000-20,000 so'm, sotilishi 70,000-120,000 so'm. Oylik 50 ta sham sotib 3,000,000 so'm sof foyda topsa bo'ladi."
    },
    "tikuv": {
        "category": "crafts",
        "title": "Uy tikuvchiligi va dizayn",
        "capital": "2,000,000 - 5,000,000 so'm",
        "tools": "Tikuv mashinasi (masalan, Janome yoki Singer), qaychi, iplar, turli matolar, o'lchov tasmasi.",
        "description": "Ayollar ko'ylaklari, bolalar kiyimlari yoki yotoq choyshablarini tikish doimiy talabga ega biznesdir. Bini o'z uyingizda kichik burchakda boshlashingiz mumkin.",
        "steps": (
            "1. Tikuvchilik kursini tamomlang yoki mahoratli chevarlarga shogird tushing.\n"
            "2. Oddiy choyshab yoki bolalar kiyimlarini tikishdan boshlang (bularni tikish osonroq).\n"
            "3. Mahallangizdagi ayollarga o'z xizmatlaringizni taklif qiling.\n"
            "4. Tikkan kiyimlaringizni kiyib, chiroyli suratlar orqali onlayn buyurtmalar qabul qiling."
        ),
        "marketing": "Mijozlarga mato tanlashda yordam bering, buyurtmalarni o'z vaqtida va sifatli topshiring, 'og'izdan og'izga' reklama bu sohada eng yaxshisidir.",
        "profit": "Bitta choyshab tikish xizmati 50,000 so'm (mato mijozdan). Kuniga 2 ta choyshab tikib, oyiga 3,000,000 so'm sof foyda olish mumkin."
    },
    "tort": {
        "category": "bakery",
        "title": "Uy sharoitida tort va kapkeyklar pishirish",
        "capital": "1,500,000 - 3,500,000 so'm",
        "tools": "Pech (duxovka), kuchli mikser, aylanadigan stolcha, konditer qoplari va nasadkalari, elektron tarozu.",
        "description": "Tug'ilgan kunlar, to'ylar va bayramlar uchun buyurtma asosida eksklyuziv tortlar pishirish. Uy bekalari uchun eng daromadli ishlardan biri.",
        "steps": (
            "1. Shirinliklar pishirish bo'yicha mahorat darslarida qatnashing (retseptlar aniq bo'lishi shart).\n"
            "2. Birlamchi konditer uskunalarini va sifatli xomashyolarni (sariyog', qaymoq, shokolad) sotib oling.\n"
            "3. Yaqinlaringiz uchun tort pishirib, kesilgan holati va bezalishini professional tarzda rasmga oling.\n"
            "4. Telegram kanal va Instagram ochib, buyurtma olishni boshlang (kamida 3 kun oldin buyurtma oling)."
        ),
        "marketing": "Mijozlarga tort ichidagi kremlarni (nachinka) tanlash imkonini bering, toza va halol masalliqlardan foydalanishingizni ta'kidlang.",
        "profit": "Tannarxi 70,000 so'm bo'lgan 1.5 kg tortni 180,000-250,000 so'mga sotish mumkin. Oylik 20-30 ta buyurtma 3,000,000 - 5,000,000 so'm sof foyda keltiradi."
    },
    "yarim_tayyor": {
        "category": "bakery",
        "title": "Yarim tayyor xamir ovqatlar (Chuchvara, Mantilar)",
        "capital": "500,000 - 1,500,000 so'm",
        "tools": "Go'sht qiymalagich (myasorubka), xamir yoyish taxtasi, muzlatkich (morozilnik), elektron tarozu, maxsus qadoq paketlari.",
        "description": "Hozirgi vaqtda ishlaydigan ayollar ko'pligi sababli yarim tayyor muzlatilgan taomlarga (chuchvara, manti, somsa, do'lma) talab juda yuqori.",
        "steps": (
            "1. Sifatli go'sht va un mahsulotlarini yetkazib beruvchilarni toping.\n"
            "2. Uy sharoitida toza va gigiyena qoidalariga rioya qilgan holda mahsulotlarni tayyorlang va muzlating.\n"
            "3. O'z logotipingiz bo'lgan yorliq (stiker) yopishtirilgan paketlarga chiroyli qadoqlang.\n"
            "4. Mahalladagi do'konlar, qo'shnilar va telegram guruhlarga e'lon bering."
        ),
        "marketing": "Mahsulotning tarkibi 100% toza va halol go'shtdan ekanligiga kafolat bering, gigiyena jarayonini videoga olib sahifangizga qo'ying.",
        "profit": "1 kg chuchvara tannarxi (go'sht, un, piyoz) taxminan 45,000 so'm bo'lsa, sotilishi 75,000 - 90,000 so'm. Kuniga 5 kg sotib, oyiga 5,000,000 so'm topsa bo'ladi."
    },
    "lavash": {
        "category": "bakery",
        "title": "Mini Fast-food (Lavash va Burger) nuqtasi",
        "capital": "8,000,000 - 15,000,000 so'm",
        "tools": "Lavash apparati (press), mini pech, stol, muzlatkich, pichoqlar va idishlar, ingredientlar uchun maxsus qutilar.",
        "description": "Ko'chada, maktab yoki universitetlar yaqinida kichik fast-food shoxobchasi ochish. Tez tayyor bo'lishi va ommabopligi sababli tez aylanadigan biznes.",
        "steps": (
            "1. Odam gavjum bo'lgan joydan kichik ijara joy toping (2-5 kv.m yetarli).\n"
            "2. Kerakli sanitariya va yong'in xavfsizligi ruxsatnomalarini rasmiylashtiring.\n"
            "3. Sifatli go'sht, lavash xamiri va souslarni tayyorlash sirlarini o'rganing (sous ta'm belgilaydi).\n"
            "4. Ochilish kuni aksiya qiling (masalan, bitta lavash olganga ichimlik bepul)."
        ),
        "marketing": "Bannerlar, chiroyli chiroqlar va eng muhimi - tozalik. Yetkazib berish xizmatlari (Yandex, Express24) bilan hamkorlik qiling.",
        "profit": "Lavash sotuvidan o'tacha sof foyda marjasi 30-40%. Kuniga 50 ta lavash sotilsa, oylik sof foyda 7,000,000 so'mdan oshadi."
    },
    "clothes": {
        "category": "sales",
        "title": "Telegram/Instagram kiyim-kechak do'koni",
        "capital": "1,500,000 - 5,000,000 so'm",
        "tools": "Smartfon, internet, ulgurji bozorlar (Abu Saxiy, Chorsu, O'rikzor) yoki Turkiya/Xitoydan tovar olib keluvchi kanallar.",
        "description": "Do'kon ijarasiga pul sarflamasdan, ijtimoiy tarmoqlar orqali zamonaviy kiyimlarni sotish. Dropshipping usulida sarmoyasiz ham boshlasa bo'ladi.",
        "steps": (
            "1. Torroq yo'nalishni tanlang (masalan, faqat ayollar nimchalari, bolalar sport kiyimlari yoki erkaklar ko'ylaklari).\n"
            "2. Ulgurji narxda tovar yetkazib beruvchilarni toping (Kargo kanallari yoki Abu Saxiydan).\n"
            "3. Telegram kanal ochib, tovarlarni professional rasm va o'lchamlari bilan joylang.\n"
            "4. BTS yoki Fargo kabi kuryerlik xizmatlari orqali viloyatlarga yetkazib berishni yo'lga qo'ying."
        ),
        "marketing": "Instagramda Reels orqali kiyimlarni kiyib ko'rsatib video oling. Bu rasmlarga qaraganda 5 barobar ko'proq mijoz jalb qiladi.",
        "profit": "Har bir kiyimdan 50,000 - 150,000 so'mgacha foyda qoladi. Kuniga 3 ta buyurtma oyiga 6,000,000 so'mdan ko'p sof daromad beradi."
    },
    "cosmetics": {
        "category": "sales",
        "title": "Parfyumeriya va Koreya kosmetikasi savdosi",
        "capital": "2,000,000 - 6,000,000 so'm",
        "tools": "Original atir moylari, shisha flakonlar (shisha idishlar), kosmetika mahsulotlari ulgurji yetkazib beruvchisi.",
        "description": "Atirlarni millilitrlab sotish (tuyma atirlar) va mashhur Koreya kosmetika vositalarini onlayn yoki kichik peshtaxta orqali realizatsiya qilish.",
        "steps": (
            "1. Toshkentdagi ulgurji distribyutorlardan faqat original va sifatli kosmetikalarni saralab oling.\n"
            "2. Hozirda trendda bo'lgan terini parvarish qilish vositalarini (krem, tonik, serum) o'rganib chiqing.\n"
            "3. Mijozlarga qaysi mahsulot qanday teriga mos kelishi bo'yicha bepul maslahat bering (ekspert bo'ling).\n"
            "4. Chiroyli sovg'abop qutilar shakllantiring."
        ),
        "marketing": "Mijozlarga o'z teringizda sinab ko'rsatilgan videolar yuklang, har bir xarid uchun sovg'a sifatida tekin yuz maskalari qo'shib bering.",
        "profit": "Kosmetika savdosida marja 35-50% gacha. Oylik o'rtacha aylanma 10 mln so'm bo'lsa, sof foyda 3.5 - 5 mln so'm bo'ladi."
    },
    "dropship": {
        "category": "sales",
        "title": "Xitoydan (Taobao/1688) dropshipping qilish",
        "capital": "1,000,000 - 3,000,000 so'm",
        "tools": "Kompyuter yoki telefon, kargo (yuk tashuvchi) kompaniyada shaxsiy kabinet, to'lov uchun karta.",
        "description": "Xitoyning arzon ulgurji saytlaridan trenddagi mahsulotlarni tanlab, O'zbekiston bozorida oldindan to'lov (predoplata) asosida yoki kichik zaxira bilan sotish.",
        "steps": (
            "1. Xitoy saytlaridan tovar buyurtma qilishni o'rgatuvchi darslarni ko'ring va kargo tanlang.\n"
            "2. O'zbekistonda trend bo'lgan mahsulotlarni (masalan, mini proyektorlar, aqlli soatlar, oshxona jihozlari) aniqlang.\n"
            "3. Mahsulotlarni chiroyli reklama roliklari bilan kanalingizga yuklang.\n"
            "4. Buyurtmalarni kuryerlar orqali mijoz uylarigacha yetkazing."
        ),
        "marketing": "Telegram guruhlar va Instagram orqali maqsadli reklama (Target) sozlang, eng arzon narxlar sizda ekanligini ko'rsating.",
        "profit": "Tovarni Xitoydan 3$ ga olib, O'zbekistonda 120,000 so'mga (kuryer va kargo bilan 70,000 tannarx) sotish mumkin. Oylik o'rtacha sof foyda: 4,000,000 - 10,000,000 so'm."
    },
    "cleaning": {
        "category": "services",
        "title": "Professional tozalash (Cleaning) xizmati",
        "capital": "1,000,000 - 3,000,000 so'm",
        "tools": "Changyutgich, shisha tozalagich uskunalar, sifatli kimyoviy yuvish vositalari, tozalash lattalari, rezina qo'lqoplar.",
        "description": "Uylar, ofislar va yangi bitgan binolarni qurilishdan keyin professional darajada tozalab berish xizmati. Juda tez rivojlanayotgan soha.",
        "steps": (
            "1. Sifatli tozalash vositalari va kimyoviy moddalarni sotib oling (sirtlarni buzib qo'ymaslik uchun o'rganing).\n"
            "2. O'zingiz bilan ishlaydigan 1 yoki 2 nafar ishonchli yordamchi yollang.\n"
            "3. Narxlar paketini e'lon qiling (kvadrat metrga qarab yoki xonalar soniga qarab).\n"
            "4. Ish boshlanishidan oldingi va keyingi holatlarni rasmga olib, portfolioni boyitib boring."
        ),
        "marketing": "Instagramda 'Before/After' (Tozalashdan oldin va keyin) kontentini yarating. Bu mijozda katta ishonch uyg'otadi.",
        "profit": "1 xonali uyni oddiy tozalash 300,000 so'm, qurilishdan keyin esa 600,000 so'm. Oylik 15 ta buyurtmadan 5 mln dan 12 mln gacha sof foyda chiqadi (yordamchilar oyligi chegirilganda)."
    },
    "tutor": {
        "category": "services",
        "title": "Uyda repetitorlik yoki mini to'garaklar ochish",
        "capital": "300,000 - 1,000,000 so'm",
        "tools": "Yaxshi doska (markerli), parta va stullar, darsliklar va tarqatma materiallar.",
        "description": "Agar ma'lum bir fanni (Matematika, Ingliz tili, Rus tili, Kimyo) yaxshi bilsangiz, uyda yoki kichik ijaraga olingan xonada o'quvchilarga dars o'tish.",
        "steps": (
            "1. O'zingiz eng kuchli bo'lgan fanni va dars dasturini tanlang.\n"
            "2. Uyning bitta xonasini doska va stullar bilan jihozlang.\n"
            "3. Mahalladagi maktablar va ota-onalar guruhlarida e'lon bering.\n"
            "4. Birinchi darsni mutlaqo bepul (ochiq dars) qilib o'ting va ota-onalarni taklif qiling."
        ),
        "marketing": "O'quvchilarning natijalarini (imtihon baholari, yutuqlari) ota-onalarga muntazam ko'rsatib boring.",
        "profit": "Bitta o'quvchidan guruhda oyiga 200,000-300,000 so'm olinadi. 3 ta guruhda 6 tadan o'quvchi bo'lsa (jami 18 ta), oylik sof foyda 3.6 - 5.4 mln so'm bo'ladi."
    },
    "detailing": {
        "category": "services",
        "title": "Mobil avto-kimyoviy tozalash (Deteyling)",
        "capital": "3,000,000 - 7,000,000 so'm",
        "tools": "Bug' generatori yoki yuvish changyutgichi (ekstraktor - masalan, Karcher), maxsus avto-shampunlar va salondagi dog'larni ketkazuvchi vositalar.",
        "description": "Mijozning uyiga borib, avtomobil salonini professional kimyoviy tozalash (himchistka) xizmatini ko'rsatish.",
        "steps": (
            "1. Avtomobil salonidagi turli sirtlar (charm, alkantara, mato) bilan ishlash texnologiyasini o'rganing.\n"
            "2. Kerakli mobil yuvish apparatlarini sotib oling.\n"
            "3. Mashinangiz bo'lsa, uskunalarni yuklab mijoz manziligacha boring.\n"
            "4. Sifatli va tezkor xizmat ko'rsatib, mijozlar telefon raqamlarini bazaga yig'ing."
        ),
        "marketing": "Yutuqli o'yinlar o'tkazing, doimiy mijozlarga avtomobil kuzovini bepul mumlash (vosk) xizmatini qo'shib bering.",
        "profit": "Bitta yengil avtomobil salonini tozalash 500,000 - 800,000 so'm. Oylik 15 ta buyurtmadan 6,000,000 - 9,000,000 so'm sof foyda."
    },
    "smm": {
        "category": "digital",
        "title": "SMM (Ijtimoiy tarmoqlar marketingi) agentligi",
        "capital": "0 so'm (kompyuter va internet bo'lsa)",
        "tools": "Smartfon yoki noutbuk, Canva, CapCut, Photoshop va video olish uchun qo'shimcha chiroq (ring light).",
        "description": "Kafelar, do'konlar, xususiy klinikalarning Instagram/Telegram sahifalarini yuritish, rasmlar dizayni va video Reels'lar tayyorlash.",
        "steps": (
            "1. YouTubeda bepul SMM, target va mobilografiya kurslarini oxirigacha ko'rib o'rganing.\n"
            "2. O'zingiz uchun chiroyli portfolio tayyorlang (dizayn va video namunalari).\n"
            "3. Mahalliy kichik tadbirkorlarga borib, 1 hafta bepul xizmat ko'rsatishni taklif qiling.\n"
            "4. Natija ko'rsatgandan so'ng, ularni oylik shartnomaga o'tkazing."
        ),
        "marketing": "O'z sahifangizni juda sifatli yuriting, foydali ma'lumotlar ulashing. Mijozlar sizni ishingiz sifatidan topib kelishadi.",
        "profit": "Bitta mijoz sahifasini yuritish oyiga 1,500,000 - 3,500,000 so'm. Bir vaqtning o'zida 3-4 ta mijoz bilan ishlab, oyiga 6,000,000 - 12,000,000 so'm topsa bo'ladi."
    },
    "design": {
        "category": "digital",
        "title": "Grafik Dizayn va Brending",
        "capital": "0 - 4,000,000 so'm (kompyuter kerak)",
        "tools": "Photoshop, Illustrator, Figma dasturlari va o'rtacha kuchdagi kompyuter.",
        "description": "Kompaniyalar uchun logotiplar, tashrif qog'ozlari, bannerlar, ijtimoiy tarmoq postlari va brend-buklar yaratish xizmati.",
        "steps": (
            "1. Adobe Illustrator va Photoshop dasturlarini mukammal o'rganing.\n"
            "2. Behance yoki Dribbble saytlarida o'z portfoliongizni yarating.\n"
            "3. Freelance birjalarida (Fiverr, Upwork, Telegramdagi kanallar) buyurtmalar qidiring.\n"
            "4. Mahalliy yangi ochilayotgan brendlarga logotip taklif qiling."
        ),
        "marketing": "Mashhur brendlarning logotiplarini bepul qayta loyihalab (redesign), ijtimoiy tarmoqlarga joylang va ularni belgilang (tag). Bu katta e'tibor jalb qiladi.",
        "profit": "Bitta logotip narxi 300,000 so'mdan boshlanadi va 3,000,000 so'mgacha borishi mumkin. Oylik sof foyda: 4,000,000 - 15,000,000 so'm."
    },
    "bot_dev": {
        "category": "digital",
        "title": "Telegram botlar yaratish va dasturlash",
        "capital": "0 so'm (noutbuk va internet)",
        "tools": "Noutbuk (dasturlash muhiti o'rnatilgan), Python tili asoslari, aiogram yoki telebot kutubxonalari.",
        "description": "Kompaniyalar, do'konlar va o'quv markazlari uchun avtomatlashtirilgan Telegram botlar yaratib berish xizmati.",
        "steps": (
            "1. Python dasturlash tili asoslarini o'rganing.\n"
            "2. Telegram API va aiogram kutubxonasi bilan ishlashni o'rganing (aynan ushbu bot kabi!).\n"
            "3. Bir nechta namunaviy botlar (do'kon-bot, feedback-bot, admin-bot) yarating.\n"
            "4. Mahalliy tadbirkorlarga ularning ishini osonlashtiradigan botlarni taklif qiling."
        ),
        "marketing": "Botlar orqali korxonalar qancha vaqt va pul tejashi mumkinligini ko'rsatuvchi taqdimotlar tayyorlang.",
        "profit": "Oddiy bot yaratish 1,000,000 so'm, murakkab tizimlar esa 5,000,000 so'mdan boshlanadi. Oyiga 2-3 ta buyurtma olish mumkin."
    }
}

# ============================================================
# DATABASE QATLAMI (SQLite Context-Managed)
# ============================================================
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                full_name TEXT,
                phone TEXT,
                username TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS business_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER,
                idea_name TEXT,
                capital TEXT,
                target_audience TEXT,
                marketing_channel TEXT,
                created_at TEXT,
                FOREIGN KEY(telegram_id) REFERENCES users(telegram_id)
            );

            CREATE TABLE IF NOT EXISTS favorites (
                telegram_id INTEGER,
                idea_key TEXT,
                PRIMARY KEY (telegram_id, idea_key),
                FOREIGN KEY(telegram_id) REFERENCES users(telegram_id)
            );

            CREATE TABLE IF NOT EXISTS calc_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER,
                initial_cost REAL,
                monthly_expense REAL,
                price_per_unit REAL,
                volume REAL,
                net_profit REAL,
                payback_months REAL,
                created_at TEXT,
                FOREIGN KEY(telegram_id) REFERENCES users(telegram_id)
            );
            """
        )
        conn.commit()
    logger.info("💾 Ma'lumotlar bazasi muvaffaqiyatli initsializatsiya qilindi.")

# DB CRUD FUNKSIYALARI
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
            (telegram_id, full_name, username, datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        conn.commit()

def set_user_phone(telegram_id: int, phone: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET phone=? WHERE telegram_id=?", (phone, telegram_id))
        conn.commit()

def save_business_plan(telegram_id: int, idea_name: str, capital: str, target_audience: str, marketing_channel: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO business_plans(telegram_id, idea_name, capital, target_audience, marketing_channel, created_at)
               VALUES (?,?,?,?,?,?)""",
            (telegram_id, idea_name, capital, target_audience, marketing_channel,
             datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        conn.commit()

def get_user_plans(telegram_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM business_plans WHERE telegram_id=? ORDER BY created_at DESC", (telegram_id,))
        return [dict(row) for row in cur.fetchall()]

def add_favorite(telegram_id: int, idea_key: str):
    with get_conn() as conn:
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO favorites(telegram_id, idea_key) VALUES (?,?)", (telegram_id, idea_key))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

def remove_favorite(telegram_id: int, idea_key: str):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM favorites WHERE telegram_id=? AND idea_key=?", (telegram_id, idea_key))
        conn.commit()

def is_favorite(telegram_id: int, idea_key: str) -> bool:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM favorites WHERE telegram_id=? AND idea_key=?", (telegram_id, idea_key))
        return cur.fetchone() is not None

def get_favorites(telegram_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT idea_key FROM favorites WHERE telegram_id=?", (telegram_id,))
        return [row["idea_key"] for row in cur.fetchall()]

def save_calc_result(telegram_id: int, initial: float, monthly: float, price: float, volume: float, profit: float, payback: float):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO calc_history(telegram_id, initial_cost, monthly_expense, price_per_unit, volume, net_profit, payback_months, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (telegram_id, initial, monthly, price, volume, profit, payback,
             datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        conn.commit()

def get_db_stats():
    with get_conn() as conn:
        cur = conn.cursor()
        stats = {}
        cur.execute("SELECT COUNT(*) AS c FROM users")
        stats["users"] = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM business_plans")
        stats["plans"] = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM calc_history")
        stats["calcs"] = cur.fetchone()["c"]
        return stats

# ============================================================
# FSM HOLATLARI
# ============================================================
class Reg(StatesGroup):
    name = State()
    phone = State()

class PlanFSM(StatesGroup):
    idea_name = State()
    capital = State()
    target_audience = State()
    marketing = State()

class CalcFSM(StatesGroup):
    initial = State()
    monthly = State()
    price = State()
    volume = State()

# ============================================================
# KLAVIATURALAR
# ============================================================
def get_phone_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Kontaktni ulashish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )

def get_main_menu(telegram_id: int):
    # E'tiborli dizayn - Emotsiyalar va aniq tartib bilan
    rows = [
        [KeyboardButton(text="💡 Biznes G'oyalar"), KeyboardButton(text="📝 Biznes-Reja Tuzuvchi")],
        [KeyboardButton(text="🧮 Moliyaviy Kalkulyator"), KeyboardButton(text="📚 Yo'riqnoma (Soliqlar)")],
        [KeyboardButton(text="📣 Marketing Sirlari"), KeyboardButton(text="⭐ Saqlangan G'oyalar")],
        [KeyboardButton(text="📊 Profil & Statistika"), KeyboardButton(text="ℹ️ Yordam")]
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)

def get_cancel_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True
    )

def get_categories_ikb():
    buttons = []
    # Kategoriyalarni ikkitadan qilib joylash
    row = []
    for key, name in CATEGORIES.items():
        row.append(InlineKeyboardButton(text=name, callback_data=f"cat:{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_ideas_list_ikb(cat_key: str):
    buttons = []
    for key, idea in BUSINESS_IDEAS.items():
        if idea["category"] == cat_key:
            buttons.append([InlineKeyboardButton(text=f"▪️ {idea['title']}", callback_data=f"idea:{key}")])
    buttons.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_to_cats")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_idea_detail_ikb(idea_key: str, user_id: int):
    fav_text = "💔 Saqlanganlardan o'chirish" if is_favorite(user_id, idea_key) else "⭐ Saqlab qo'yish"
    fav_data = f"unfav:{idea_key}" if is_favorite(user_id, idea_key) else f"fav:{idea_key}"
    
    buttons = [
        [InlineKeyboardButton(text=fav_text, callback_data=fav_data)],
        [InlineKeyboardButton(text="🧮 Kalkulyatorda hisoblash", callback_data=f"calc_idea:{idea_key}")],
        [InlineKeyboardButton(text="🔙 Ro'yxatga qaytish", callback_data=f"back_to_list:{BUSINESS_IDEAS[idea_key]['category']}")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# ============================================================
# START / REGISTRATION HANDLERS
# ============================================================
@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = get_user(message.from_user.id)
    if not user:
        create_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
        await message.answer(
            f"Assalomu alaykum, <b>{message.from_user.full_name}</b>! 👋\n\n"
            "Sizni shaxsiy biznesingizni boshlash va uni rivojlantirishga mo'ljallangan "
            "<b>Biznes Boshlash Maslahatchisi</b> aqlli botida ko'rib turganimdan juda xursandman! 🤝\n\n"
            "Ushbu bot sizga eng foydali biznes g'oyalarni topishda, mukammal moliyaviy hisob-kitoblar "
            "qilishda va shaxsiy biznes-rejangizni tuzishda ko'maklashadi. 🚀\n\n"
            "Iltimos, sizga moslashtirilgan maslahatlarni bera olishim uchun avval ismingizni yozib yuboring (Masalan: Jamshid):"
        )
        await state.set_state(Reg.name)
    elif not user["phone"]:
        await message.answer(
            f"Hurmatli <b>{user['full_name']}</b>, ro'yxatdan o'tishni yakunlash va botning barcha interaktiv "
            "funktsiyalaridan to'liq foydalanish uchun pastdagi tugma orqali telefon raqamingizni ulashing 👇",
            reply_markup=get_phone_kb()
        )
        await state.set_state(Reg.phone)
    else:
        await message.answer(
            f"Assalomu alaykum, muhtaram <b>{user['full_name']}</b>! O'z biznesingizni boshlashga tayyormisiz? 🚀\n\n"
            "Quyidagi menyulardan birini tanlang. Men har qanday maslahatga tayyorman! 👇",
            reply_markup=get_main_menu(message.from_user.id)
        )

@router.message(Reg.name)
async def reg_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Iltimos, haqiqiy ismingizni kiriting (kamida 2 ta harf):")
        return
    
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET full_name=? WHERE telegram_id=?", (name, message.from_user.id))
        conn.commit()
        
    await message.answer(
        f"Rahmat, {name}! Endi esa pastdagi tugma orqali telefon raqamingizni yuboring 📱\n"
        "Yoki xalqaro formatda yozib yuboring (Masalan: +998901234567):",
        reply_markup=get_phone_kb()
    )
    await state.set_state(Reg.phone)

@router.message(Reg.phone, F.contact)
async def reg_phone_contact(message: Message, state: FSMContext):
    phone = message.contact.phone_number
    if not phone.startswith("+"):
        phone = "+" + phone
    set_user_phone(message.from_user.id, phone)
    await state.clear()
    
    user = get_user(message.from_user.id)
    await message.answer(
        f"Tabriklayman, <b>{user['full_name']}</b>! 🎉\n"
        "Siz muvaffaqiyatli ro'yxatdan o'tdingiz. Keling, siz bilan ajoyib g'oyalarni muhokama qilamiz va "
        "kelajakdagi muvaffaqiyatingizga poydevor qo'yamiz. Qani, boshladik!",
        reply_markup=get_main_menu(message.from_user.id)
    )

@router.message(Reg.phone, F.text)
async def reg_phone_text(message: Message, state: FSMContext):
    text = message.text.strip()
    cleaned = re.sub(r"[^\d+]", "", text)
    
    # O'zbekiston raqami tekshiruvi
    if re.match(r"^\+?998\d{9}$", cleaned):
        if not cleaned.startswith("+"):
            cleaned = "+" + cleaned
    elif re.match(r"^90\d{7}$|^91\d{7}$|^93\d{7}$|^94\d{7}$|^95\d{7}$|^97\d{7}$|^98\d{7}$|^99\d{7}$|^88\d{7}$|^33\d{7}$|^77\d{7}$", cleaned):
        cleaned = "+998" + cleaned
    else:
        await message.answer(
            "⚠️ Telefon raqami noto'g'ri ko'rinishda kiritildi.\n\n"
            "Iltimos, pastdagi tugmani bosing yoki raqamingizni <code>+998901234567</code> ko'rinishida kiriting:"
        )
        return

    set_user_phone(message.from_user.id, cleaned)
    await state.clear()
    
    user = get_user(message.from_user.id)
    await message.answer(
        f"Tabriklayman, <b>{user['full_name']}</b>! 🎉\n"
        "Siz muvaffaqiyatli ro'yxatdan o'tdingiz. Asosiy menyudan o'zingizga qiziq bo'lgan bo'limni tanlang 👇",
        reply_markup=get_main_menu(message.from_user.id)
    )

# ============================================================
# CANCEL / BACK / HELP HANDLERS
# ============================================================
@router.message(F.text == "❌ Bekor qilish")
async def cancel_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Amal bekor qilindi. Bosh menyudasiz. 😊",
        reply_markup=get_main_menu(message.from_user.id)
    )

@router.message(F.text == "ℹ️ Yordam")
async def help_handler(message: Message):
    help_text = (
        "<b>Biznes Boshlash Maslahatchisi Boti yordami:</b>\n\n"
        "💡 <b>Biznes G'oyalar</b> — Qo'l mehnati, pishiriqlar, sotuv, xizmat ko'rsatish va IT yo'nalishlarida real biznes g'oyalari va ularning tahlillari.\n\n"
        "📝 <b>Biznes-Reja Tuzuvchi</b> — Bosqichma-bosqich o'z shaxsiy biznes-rejangizni shakllantirish va uni profilga saqlash.\n\n"
        "🧮 <b>Moliyaviy Kalkulyator</b> — Boshlang'ich kapital, kutilayotgan oylik sotuv va harajatlar kiritilib, sof foyda hamda biznesning o'zini oqlash muddatini (oyda) aniq hisoblab beruvchi modul.\n\n"
        "📚 <b>Yo'riqnoma (Soliqlar)</b> — O'zbekistonda biznesni qanday qolf qonuniy boshlash, 'O'zini o'zi band qilgan shaxs' maqomini olish haqida batafsil ma'lumot.\n\n"
        "📣 <b>Marketing Sirlari</b> — O'zbekiston bozorida mijozlarni mutlaqo bepul va minimal byudjet bilan jalb qilish strategiyalari.\n\n"
        "⭐ <b>Saqlangan G'oyalar</b> — O'zingiz yoqtirgan g'oyalar ro'yxati.\n\n"
        "<i>Agarda muammolar yuzaga kelsa, iltimos dasturchi yoki admin bilan bog'laning!</i>"
    )
    await message.answer(help_text)

# ============================================================
# BIZNES G'OYALAR MODULE (Categories and Detail Pages)
# ============================================================
@router.message(F.text == "💡 Biznes G'oyalar")
async def show_ideas_categories(message: Message):
    await message.answer(
        "Qaysi yo'nalishda shaxsiy biznesingizni boshlamoqchisiz? "
        "Quyidagi kategoriyalardan birini tanlang, men sizga eng sara g'oyalarni batafsil tushuntirib beraman: 👇",
        reply_markup=get_categories_ikb()
    )

@router.callback_query(F.data == "back_to_cats")
async def back_to_categories(call: CallbackQuery):
    await call.message.edit_text(
        "Qaysi yo'nalishda shaxsiy biznesingizni boshlamoqchisiz? "
        "Kategoriyalardan birini tanlang: 👇",
        reply_markup=get_categories_ikb()
    )
    await call.answer()

@router.callback_query(F.data.startswith("cat:"))
async def show_ideas_by_category(call: CallbackQuery):
    cat_key = call.data.split(":")[1]
    cat_name = CATEGORIES.get(cat_key, "Noma'lum")
    
    await call.message.edit_text(
        f"📂 <b>{cat_name}</b> yo'nalishidagi eng ommabop va daromadli biznes g'oyalari:\n\n"
        "Batafsil ma'lumot olish uchun quyidagi g'oyalardan birini bosing: 👇",
        reply_markup=get_ideas_list_ikb(cat_key)
    )
    await call.answer()

@router.callback_query(F.data.startswith("back_to_list:"))
async def back_to_list(call: CallbackQuery):
    cat_key = call.data.split(":")[1]
    cat_name = CATEGORIES.get(cat_key, "Noma'lum")
    await call.message.edit_text(
        f"📂 <b>{cat_name}</b> yo'nalishidagi biznes g'oyalari ro'yxati:\n\n"
        "G'oyalardan birini bosing: 👇",
        reply_markup=get_ideas_list_ikb(cat_key)
    )
    await call.answer()

@router.callback_query(F.data.startswith("idea:"))
async def show_idea_detail(call: CallbackQuery):
    idea_key = call.data.split(":")[1]
    idea = BUSINESS_IDEAS.get(idea_key)
    
    if not idea:
        await call.message.answer("Kechirasiz, ushbu g'oya topilmadi.")
        await call.answer()
        return
        
    detail_text = (
        f"💡 <b>{idea['title']}</b>\n\n"
        f"📝 <b>Tavsif:</b>\n<i>{idea['description']}</i>\n\n"
        f"💰 <b>Boshlang'ich sarmoya:</b> {idea['capital']}\n\n"
        f"🛠 <b>Kerakli uskunalar va xomashyo:</b>\n{idea['tools']}\n\n"
        f"🚀 <b>Qadamma-qadam reja:</b>\n{idea['steps']}\n\n"
        f"🎯 <b>Marketing va Mijoz topish:</b>\n{idea['marketing']}\n\n"
        f"💸 <b>Kutilayotgan daromad:</b> {idea['profit']}"
    )
    
    await call.message.edit_text(
        detail_text,
        reply_markup=get_idea_detail_ikb(idea_key, call.from_user.id)
    )
    await call.answer()

# SAVE / UNSAVE FAVORITE IDEAS
@router.callback_query(F.data.startswith("fav:"))
async def fav_idea(call: CallbackQuery):
    idea_key = call.data.split(":")[1]
    added = add_favorite(call.from_user.id, idea_key)
    
    if added:
        await call.answer("G'oya saqlanganlar ro'yxatiga qo'shildi! ⭐")
    else:
        await call.answer("Ushbu g'oya allaqachon saqlangan.")
        
    # Tugmani yangilash
    await call.message.edit_reply_markup(reply_markup=get_idea_detail_ikb(idea_key, call.from_user.id))

@router.callback_query(F.data.startswith("unfav:"))
async def unfav_idea(call: CallbackQuery):
    idea_key = call.data.split(":")[1]
    remove_favorite(call.from_user.id, idea_key)
    await call.answer("G'oya saqlanganlar ro'yxatidan o'chirildi! 💔")
    
    # Tugmani yangilash
    await call.message.edit_reply_markup(reply_markup=get_idea_detail_ikb(idea_key, call.from_user.id))

@router.message(F.text == "⭐ Saqlangan G'oyalar")
async def show_favorites(message: Message):
    favs = get_favorites(message.from_user.id)
    if not favs:
        await message.answer(
            "Sizda hozircha saqlangan biznes g'oyalar mavjud emas. 😔\n"
            "Biznes g'oyalar bo'limidan o'zingizga yoqqan g'oyalarni tagidagi '⭐ Saqlab qo'yish' tugmasi orqali saqlashingiz mumkin."
        )
        return
        
    text = "⭐️ <b>Siz saqlab qo'ygan biznes g'oyalaringiz:</b>\n\n"
    buttons = []
    for key in favs:
        idea = BUSINESS_IDEAS.get(key)
        if idea:
            text += f"▪️ <b>{idea['title']}</b> (sarmoya: {idea['capital']})\n"
            buttons.append([InlineKeyboardButton(text=idea['title'], callback_data=f"idea:{key}")])
            
    await message.answer(text + "\nBatafsil ma'lumot olish uchun quyidagilardan birini bosing:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

# ============================================================
# INTERACTIVE BUSINESS PLAN CREATOR MODULE (FSM)
# ============================================================
@router.message(F.text == "📝 Biznes-Reja Tuzuvchi")
async def start_business_plan(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "📝 <b>Biznes-Reja yaratish ustasiga xush kelibsiz!</b>\n\n"
        "Men sizga savollar berish orqali biznesingizning ilk rejasini shakllantirishga yordam beraman. "
        "Yaratilgan reja ma'lumotlar bazasida saqlanadi va uni istalgan vaqtda <b>Profil</b> bo'limidan yuklab olishingiz mumkin.\n\n"
        "Boshlash uchun biznesingizga nom bering yoki g'oyaning nomini yozing (Masalan: <i>Zarina Biser zargarlik buyumlari</i> yoki <i>Uy shirinliklari</i>):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(PlanFSM.idea_name)

@router.message(PlanFSM.idea_name)
async def plan_idea_name(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    await state.update_data(idea_name=message.text.strip())
    await message.answer(
        "💰 Juda yaxshi! Endi esa ushbu biznesni boshlash uchun qancha sarmoya (boshlang'ich kapital) "
        "kerak deb hisoblaysiz? (Masalan: <i>1,500,000 so'm</i> yoki <i>500 USD</i>):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(PlanFSM.capital)

@router.message(PlanFSM.capital)
async def plan_capital(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    await state.update_data(capital=message.text.strip())
    await message.answer(
        "🎯 Mahsulotingiz yoki xizmatlaringizni asosan kimlarga sotasiz (Maqsadli auditoriyangiz kim)?\n"
        "(Masalan: <i>Mahallamizdagi ayollar va qizlar</i> yoki <i>O'smirlar, yosh yigitlar</i> yoki <i>Kichik kafelar</i>):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(PlanFSM.target_audience)

@router.message(PlanFSM.target_audience)
async def plan_target(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    await state.update_data(target_audience=message.text.strip())
    await message.answer(
        "📣 Mijozlarni asosan qaysi kanallar orqali jalb qilishni rejalashtiryapsiz (Marketing)?\n"
        "(Masalan: <i>Instagram va Telegram kanallar</i>, <i>Tanish-bilishlar (og'izdan-og'izga)</i> yoki <i>Mahallada varaqalar tarqatish</i>):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(PlanFSM.marketing)

@router.message(PlanFSM.marketing)
async def plan_marketing(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    user_data = await state.get_data()
    marketing = message.text.strip()
    
    idea_name = user_data['idea_name']
    capital = user_data['capital']
    target_audience = user_data['target_audience']
    
    # Ma'lumotlarni bazaga saqlash
    save_business_plan(message.from_user.id, idea_name, capital, target_audience, marketing)
    await state.clear()
    
    plan_text = (
        "🎉 <b>Tabriklayman! Sizning ilk biznes-rejangiz muvaffaqiyatli tuzildi!</b>\n\n"
        f"📌 <b>Biznes nomi:</b> {idea_name}\n"
        f"💰 <b>Boshlang'ich sarmoya:</b> {capital}\n"
        f"🎯 <b>Maqsadli mijozlar:</b> {target_audience}\n"
        f"📣 <b>Marketing kanali:</b> {marketing}\n\n"
        "💡 <i>Ushbu reja kelajakda biznesingiz asosi bo'lib xizmat qiladi. Uni istalgan paytda '📊 Profil & Statistika' bo'limidan yuklab olishingiz mumkin.</i>"
    )
    await message.answer(plan_text, reply_markup=get_main_menu(message.from_user.id))

# ============================================================
# FINANCIAL CALCULATOR MODULE (FSM)
# ============================================================
@router.message(F.text == "🧮 Moliyaviy Kalkulyator")
async def start_calculator(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🧮 <b>Biznesingizning moliyaviy hisob-kitob kalkulyatoriga xush kelibsiz!</b>\n\n"
        "Ushbu kalkulyator yordamida siz biznesingizning oylik sof foydasi va sarmoyangizni "
        "qanchalik tez oqlashini hisoblashingiz mumkin. Barcha qiymatlarni faqat <b>raqamlarda (so'mda)</b> kiriting.\n\n"
        "1. <b>Boshlang'ich xarajatlar:</b> Biznesni yo'lga qo'yish uchun barcha bir martalik xarajatlar (uskunalar, dastgohlar, ta'mirlash, logotip va h.k.) miqdorini yozing:",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(CalcFSM.initial)

@router.callback_query(F.data.startswith("calc_idea:"))
async def start_calculator_for_idea(call: CallbackQuery, state: FSMContext):
    await state.clear()
    idea_key = call.data.split(":")[1]
    idea = BUSINESS_IDEAS.get(idea_key)
    
    await call.message.answer(
        f"🧮 <b>'{idea['title']}' bo'yicha moliyaviy hisob-kitob boshlandi.</b>\n\n"
        "1. <b>Boshlang'ich xarajatlar:</b> Ushbu biznesni boshlash uchun o'zingiz kiritmoqchi bo'lgan sarmoya miqdorini yozing (faqat raqamlar bilan, so'mda. Masalan: 1500000):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(CalcFSM.initial)
    await call.answer()

@router.message(CalcFSM.initial)
async def calc_initial(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    val = message.text.replace(" ", "").replace(",", "").replace("'", "")
    if not val.isdigit():
        await message.answer("Iltimos, faqat raqam ko'rinishida kiriting (Masalan: 2000000):")
        return
        
    await state.update_data(initial=float(val))
    await message.answer(
        "💸 Ajoyib. 2. <b>Oylik doimiy xarajatlar:</b> Biznes ishlashi davomida har oy chiqadigan xarajatlar jami (ijara to'lovi, kommunal xizmatlar, oylik xomashyo narxi, reklama va boshqa mayda xarajatlar) qancha bo'ladi? (Raqamda, so'mda):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(CalcFSM.monthly)

@router.message(CalcFSM.monthly)
async def calc_monthly(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    val = message.text.replace(" ", "").replace(",", "").replace("'", "")
    if not val.isdigit():
        await message.answer("Iltimos, faqat raqam ko'rinishida kiriting (Masalan: 800000):")
        return
        
    await state.update_data(monthly=float(val))
    await message.answer(
        "🏷 3. <b>Bitta mahsulot/xizmat sotish narxi:</b> Mijozga mahsulot yoki xizmatni o'rtacha necha puldan sotmoqchisiz? (Raqamda, so'mda):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(CalcFSM.price)

@router.message(CalcFSM.price)
async def calc_price(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    val = message.text.replace(" ", "").replace(",", "").replace("'", "")
    if not val.isdigit():
        await message.answer("Iltimos, faqat raqam ko'rinishida kiriting (Masalan: 120000):")
        return
        
    await state.update_data(price=float(val))
    await message.answer(
        "📦 4. <b>Oylik sotuv hajmi (taxminiy):</b> Bir oyda o'rtacha nechta mahsulot sota olasiz yoki nechta mijozga xizmat ko'rsata olasiz deb o'ylaysiz? (Raqamda):",
        reply_markup=get_cancel_kb()
    )
    await state.set_state(CalcFSM.volume)

@router.message(CalcFSM.volume)
async def calc_volume(message: Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await cancel_handler(message, state)
        return
        
    val = message.text.replace(" ", "").replace(",", "").replace("'", "")
    if not val.isdigit():
        await message.answer("Iltimos, faqat raqam ko'rinishida kiriting (Masalan: 30):")
        return
        
    volume = float(val)
    user_data = await state.get_data()
    
    initial = user_data['initial']
    monthly = user_data['monthly']
    price = user_data['price']
    
    # Moliyaviy formulalar
    monthly_revenue = price * volume # Jami oylik tushum
    net_profit = monthly_revenue - monthly # Sof oylik foyda
    
    if net_profit <= 0:
        payback_months = 999 # Oqlamaydi
    else:
        payback_months = initial / net_profit
        
    # Natijani bazaga saqlash
    save_calc_result(message.from_user.id, initial, monthly, price, volume, net_profit, payback_months)
    await state.clear()
    
    # Natijani chiroyli formatlash
    initial_f = f"{initial:,.0f}".replace(",", " ")
    monthly_f = f"{monthly:,.0f}".replace(",", " ")
    price_f = f"{price:,.0f}".replace(",", " ")
    revenue_f = f"{monthly_revenue:,.0f}".replace(",", " ")
    profit_f = f"{net_profit:,.0f}".replace(",", " ")
    
    calc_text = (
        "📊 <b>MOLIYAVIY HISOB-KITOB NATIJALARI:</b>\n\n"
        f"💰 <b>Boshlang'ich sarmoya:</b> {initial_f} so'm\n"
        f"💸 <b>Oylik doimiy xarajatlar:</b> {monthly_f} so'm\n"
        f"🏷 <b>Bitta mahsulot narxi:</b> {price_f} so'm\n"
        f"📦 <b>Oylik sotuv rejasi:</b> {int(volume)} dona\n"
        "-------------------------------------\n"
        f"📈 <b>Jami oylik tushum:</b> {revenue_f} so'm\n"
        f"💵 <b>Oylik sof foyda:</b> <b>{profit_f} so'm</b>\n"
    )
    
    if net_profit <= 0:
        calc_text += (
            "\n⚠️ <b>Diqqat!</b> Oylik xarajatlaringiz oylik tushumdan ko'p yoki teng. "
            "Ushbu hisobda biznes zarar ko'radi yoki sarmoyani oqlamaydi. "
            "Mahsulot narxini oshirishni yoki oylik xarajatlarni kamaytirishni tavsiya qilaman! 📉"
        )
    else:
        if payback_months < 1:
            payback_text = "1 oydan kamroq vaqt ichida!"
        else:
            payback_text = f"{payback_months:.1f} oyda"
            
        calc_text += (
            f"⏳ <b>Sarmoyaning o'zini oqlash muddati:</b> <b>{payback_text}</b>\n\n"
            "👏 <i>Ajoyib natija! Agar harakatlarni to'g'ri rejalashtirsangiz, biznesingiz tez fursatda foydaga kiradi.</i>"
        )
        
    await message.answer(calc_text, reply_markup=get_main_menu(message.from_user.id))

# ============================================================
# LEGAL GUIDE AND MARKETING SECTIONS
# ============================================================
@router.message(F.text == "📚 Yo'riqnoma (Soliqlar)")
async def show_legal_guide(message: Message):
    guide_text = (
        "📚 <b>O'zbekistonda biznesni qonuniy ro'yxatdan o'tkazish (Yo'riqnoma)</b>\n\n"
        "Agar siz kichik miqyosda biznes boshlayotgan bo'lsangiz (masalan: biser tikish, pishiriqlar, "
        "repetitorlik, tikuvchilik, dizayn va h.k.), davlat sizga va'da qilinganidek katta imtiyozlar bergan! 🇺🇿\n\n"
        "💡 <b>1. O'zini o'zi band qilgan shaxs (Self-employed) bo'ling:</b>\n"
        "Bu - uy sharoitida ishlaydiganlar uchun eng mukammal variantdir.\n"
        "• <b>Soliq miqdori:</b> 0% (Daromad solig'idan butunlay ozod qilinasiz).\n"
        "• <b>Pensiya staji uchun:</b> Yiliga BHMning 1 barobari (hozirda ~375,000 so'm) ixtiyoriy ravishda to'lanadi va sizga to'liq ish staji yoziladi.\n"
        "• <b>Ro'yxatdan o'tish:</b> Soliq ilovasi (Soliq.uz) orqali yoki Davlat xizmatlari markaziga bormasdan telefon orqali 5 daqiqada ro'yxatdan o'tasiz.\n\n"
        "🏢 <b>2. YTT (Yakka tartibdagi tadbirkor):</b>\n"
        "Agar siz do'kon ochmoqchi bo'lsangiz, xodimlarni rasmiy ishga olmoqchi bo'lsangiz:\n"
        "• YTT sifatida davlat xizmatlari markazi yoki my.gov.uz orqali ro'yxatdan o'tasiz.\n"
        "• Oylik qat'iy belgilangan soliq yoki aylanmadan 4% soliq to'laysiz.\n\n"
        "⚙️ <b>Tavsiya:</b> Ishni birinchi navbatda <b>'O'zini o'zi band qilgan shaxs'</b> sifatida boshlang. Biznesingiz kengayib, aylanmasi yiliga 100 mln so'mdan oshganda, uni YTT yoki MChJga o'tkazishingiz mumkin."
    )
    await message.answer(guide_text)

@router.message(F.text == "📣 Marketing Sirlari")
async def show_marketing_secrets(message: Message):
    marketing_text = (
        "📣 <b>O'zbekiston sharoitida mijoz topish sirlari (SMM va Offline)</b>\n\n"
        "Qanchalik yaxshi mahsulot ishlab chiqarmang, agar uni sota olmasangiz, biznes rivojlanmaydi. "
        "Mana sizga mijoz jalb qilishning 10 yillik tajribadan kelib chiqqan eng samarali usullari: 👇\n\n"
        "🎯 <b>1. Reels va TikTok - Mutlaqo bepul reklama:</b>\n"
        "Mahsulot tayyorlanishi, biser tikish jarayoni, tort bezalishi yoki dizayn sirlarini videoga oling va har kuni Reels / TikTok'ga yuklang. "
        "Algoritmlar videongizni minglab odamlarga bepul ko'rsatadi va buyurtmalar kela boshlaydi.\n\n"
        "🤝 <b>2. Mahalliy hamkorlik (Kollaboratsiya):</b>\n"
        "Agar shirinlik pishirsangiz, yaqin atrofdagi kichik kafelarga bepul namunalar olib boring. "
        "Agar biser yoki sham tayyorlasangiz, sovg'alar do'konlariga tovaringizni sotilganidan keyin pulini berish sharti bilan (realizatsiya) topshiring.\n\n"
        "📱 <b>3. Telegram guruhlar kuchi:</b>\n"
        "Mahallangiz, tumaningiz va shahringiz guruhlarida (masalan: 'Chilonzor e'lonlari') o'z xizmatlaringiz yoki mahsulotlaringizni reklama qiling. "
        "Bu ayniqsa mahsulot yetkazib berish (dostavka) va uy tozalash xizmatlari uchun va'da qilinganidek yaxshi ishlaydi.\n\n"
        "🎁 <b>4. 'Birinchi buyurtmaga chegirma' yoki Sovg'a:</b>\n"
        "Birinchi marta sotib olgan mijozga keyingi safar uchun 15% kupon bering. Yoki atir sotib olganga tekin flakon/sovg'a qo'shib bering. "
        "Bu ularni sodiq mijozga aylantiradi."
    )
    await message.answer(marketing_text)

# ============================================================
# USER PROFILE & STATISTICS MODULE
# ============================================================
@router.message(F.text == "📊 Profil & Statistika")
async def show_profile(message: Message):
    user = get_user(message.from_user.id)
    plans = get_user_plans(message.from_user.id)
    
    # Oxirgi moliyaviy hisob-kitobni olish
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM calc_history WHERE telegram_id=? ORDER BY created_at DESC LIMIT 1",
            (message.from_user.id,)
        )
        last_calc = cur.fetchone()
        
    profile_text = (
        "📊 <b>Sizning shaxsiy profilingiz:</b>\n\n"
        f"👤 <b>Ism:</b> {user['full_name']}\n"
        f"📱 <b>Telefon:</b> {user['phone'] or 'Kiritilmagan'}\n"
        f"📅 <b>Ro'yxatdan o'tgan sana:</b> {user['created_at']}\n"
        "-------------------------------------\n"
        f"📝 <b>Yaratilgan biznes-rejalar soni:</b> {len(plans)} ta\n"
    )
    
    if last_calc:
        profit_f = f"{last_calc['net_profit']:,.0f}".replace(",", " ")
        profile_text += (
            f"🧮 <b>Oxirgi moliyaviy hisobingiz:</b>\n"
            f"  • Sarmoya: {f'{last_calc[2]:,.0f}'.replace(',', ' ')} so'm\n"
            f"  • Kutilayotgan oylik sof foyda: {profit_f} so'm\n"
        )
        
    if plans:
        profile_text += "\n📝 <b>Sizning biznes-rejalaringiz:</b>\n"
        for i, plan in enumerate(plans[:5], 1):
            profile_text += f"{i}. <b>{plan['idea_name']}</b> ({plan['created_at']})\n"
            
        # Inline tugmalar yaratilgan biznes rejalarni batafsil ko'rish uchun
        buttons = []
        for plan in plans[:5]:
            buttons.append([InlineKeyboardButton(text=f"👁 {plan['idea_name']}", callback_data=f"view_plan:{plan['id']}")])
        await message.answer(profile_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    else:
        profile_text += "\n💡 <i>Sizda hali yaratilgan biznes-rejalar yo'q. '📝 Biznes-Reja Tuzuvchi' menyusi orqali ilk rejangizni tuzing!</i>"
        await message.answer(profile_text)

@router.callback_query(F.data.startswith("view_plan:"))
async def view_plan_detail(call: CallbackQuery):
    plan_id = int(call.data.split(":")[1])
    
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM business_plans WHERE id=?", (plan_id,))
        plan = cur.fetchone()
        
    if not plan:
        await call.answer("Kechirasiz, biznes-reja topilmadi.")
        return
        
    plan_text = (
        f"📝 <b>Biznes-Reja: {plan['idea_name']}</b>\n\n"
        f"📅 <b>Yaratilgan sana:</b> {plan['created_at']}\n"
        f"💰 <b>Boshlang'ich sarmoya:</b> {plan['capital']}\n"
        f"🎯 <b>Maqsadli auditoriya (Mijozlar):</b>\n{plan['target_audience']}\n\n"
        f"📣 <b>Marketing / Reklama kanallari:</b>\n{plan['marketing_channel']}\n"
    )
    
    # O'chirish tugmasini qo'shish
    buttons = [
        [InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"delete_plan:{plan_id}")],
        [InlineKeyboardButton(text="🔙 Yopish", callback_data="close_plan_view")]
    ]
    
    await call.message.answer(plan_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))
    await call.answer()

@router.callback_query(F.data.startswith("delete_plan:"))
async def delete_plan(call: CallbackQuery):
    plan_id = int(call.data.split(":")[1])
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM business_plans WHERE id=?", (plan_id,))
        conn.commit()
    await call.message.delete()
    await call.answer("Biznes-reja muvaffaqiyatli o'chirildi! 🗑")

@router.callback_query(F.data == "close_plan_view")
async def close_plan_view(call: CallbackQuery):
    await call.message.delete()
    await call.answer()

# ============================================================
# BOT MAIN INITS & ADMIN PANEL
# ============================================================
@router.message(F.text == "🛠 Admin panel")
async def admin_panel(message: Message):
    # Faqat .env da yozilgan adminlar kira oladi
    if message.from_user.id not in ADMIN_IDS:
        return
        
    stats = get_db_stats()
    admin_text = (
        "🛠 <b>Biznes Boshlash Maslahatchisi Boti - Admin Panel</b>\n\n"
        f"👥 <b>Foydalanuvchilar soni:</b> {stats['users']} ta\n"
        f"📝 <b>Yozilgan jami biznes rejalar:</b> {stats['plans']} ta\n"
        f"🧮 <b>Moliyaviy hisob-kitoblar soni:</b> {stats['calcs']} ta\n"
    )
    await message.answer(admin_text)

# Har qanday boshqa yozilgan xabarga javob qaytarish
@router.message()
async def generic_reply(message: Message):
    user = get_user(message.from_user.id)
    name = user['full_name'] if user else message.from_user.full_name
    await message.answer(
        f"Muhtaram <b>{name}</b>, xabaringizni oldim. 😊\n\n"
        "Biznesni rejalashtirish yoki hisob-kitob qilish uchun menyudagi tugmalardan foydalanishingizni iltimos qilaman. "
        "Bu sizga kerakli ma'lumotlarni tezroq va aniqroq olishga yordam beradi! 👇",
        reply_markup=get_main_menu(message.from_user.id)
    )

async def main():
    # DB initsializatsiya
    init_db()
    
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    
    logger.info("🤖 Bot ishga tushmoqda...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("🤖 Bot to'xtatildi.")
