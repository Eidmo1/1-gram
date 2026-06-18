import asyncio
import logging
import sqlite3
import hashlib
import random
import math
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.enums import ParseMode
import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=config.BOT_TOKEN, parse_mode=ParseMode.HTML)
dp = Dispatcher(storage=MemoryStorage())

# ===================== DATABASE =====================
def init_db():
    conn = sqlite3.connect('gold_bot.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        full_name TEXT,
        gold_balance REAL DEFAULT 0,
        ton_balance REAL DEFAULT 0,
        referral_code TEXT UNIQUE,
        referred_by INTEGER,
        referral_count INTEGER DEFAULT 0,
        referral_earnings REAL DEFAULT 0,
        last_mine TIMESTAMP,
        mining_speed REAL DEFAULT 1.0,
        nft_boost REAL DEFAULT 1.0,
        teacher_bonus REAL DEFAULT 0,
        daily_streak INTEGER DEFAULT 0,
        last_daily TIMESTAMP,
        total_mined REAL DEFAULT 0,
        join_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        ton_wallet TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS daily_claims (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        day_number INTEGER,
        month INTEGER,
        year INTEGER,
        gold_earned REAL,
        claim_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS withdrawals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount_gold REAL,
        amount_ton REAL,
        status TEXT DEFAULT 'pending',
        request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        process_date TIMESTAMP,
        tx_hash TEXT
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS nfts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        nft_type TEXT,
        boost_percent REAL,
        acquired_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        type TEXT,
        amount REAL,
        currency TEXT,
        description TEXT,
        date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    conn.commit()
    conn.close()

def get_db():
    return sqlite3.connect('gold_bot.db')

def get_user(user_id):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = c.fetchone()
    conn.close()
    return user

def create_user(user_id, username, full_name, referred_by=None):
    ref_code = hashlib.md5(f"{user_id}{random.randint(1000,9999)}".encode()).hexdigest()[:8].upper()
    conn = get_db()
    c = conn.cursor()
    c.execute('''INSERT OR IGNORE INTO users 
        (user_id, username, full_name, referral_code, referred_by) 
        VALUES (?, ?, ?, ?, ?)''',
        (user_id, username, full_name, ref_code, referred_by))
    conn.commit()
    conn.close()
    return ref_code

def update_balance(user_id, gold=0, ton=0):
    conn = get_db()
    c = conn.cursor()
    c.execute('''UPDATE users SET 
        gold_balance = gold_balance + ?,
        ton_balance = ton_balance + ?,
        total_mined = total_mined + ?
        WHERE user_id = ?''', (gold, ton, max(0, gold), user_id))
    conn.commit()
    conn.close()

def add_transaction(user_id, type_, amount, currency, description):
    conn = get_db()
    c = conn.cursor()
    c.execute('''INSERT INTO transactions (user_id, type, amount, currency, description)
        VALUES (?, ?, ?, ?, ?)''', (user_id, type_, amount, currency, description))
    conn.commit()
    conn.close()

# ===================== KEYBOARDS =====================
def main_menu_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⛏️ تعدين الذهب", callback_data="mine"),
            InlineKeyboardButton(text="💰 رصيدي", callback_data="balance")
        ],
        [
            InlineKeyboardButton(text="📅 المكافأة اليومية", callback_data="daily"),
            InlineKeyboardButton(text="👥 الإحالات", callback_data="referrals")
        ],
        [
            InlineKeyboardButton(text="🎨 NFT الخاص بي", callback_data="my_nfts"),
            InlineKeyboardButton(text="💎 متجر NFT", callback_data="nft_shop")
        ],
        [
            InlineKeyboardButton(text="💸 سحب الأرباح", callback_data="withdraw"),
            InlineKeyboardButton(text="📊 إحصائياتي", callback_data="stats")
        ],
        [
            InlineKeyboardButton(text="🏆 لوحة الصدارة", callback_data="leaderboard"),
            InlineKeyboardButton(text="ℹ️ معلومات", callback_data="info")
        ],
        [
            InlineKeyboardButton(text="👨‍🏫 برنامج المعلمين", callback_data="teacher_program")
        ]
    ])
    return kb

def back_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 القائمة الرئيسية", callback_data="main_menu")]
    ])

def mining_keyboard(can_mine):
    if can_mine:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⛏️ ابدأ التعدين الآن!", callback_data="start_mine")],
            [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
        ])
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⏳ في انتظار دورة التعدين...", callback_data="mine_timer")],
            [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
        ])
    return kb

# ===================== MINING LOGIC =====================
MINE_INTERVAL_HOURS = 12
BASE_GOLD_PER_MINE = 0.5
GOLD_TO_TON_RATE = 0.001  # 1 جرام ذهب = 0.001 TON

def calculate_mining_reward(user):
    base = BASE_GOLD_PER_MINE
    speed = user[11] if user[11] else 1.0
    nft_boost = user[12] if user[12] else 1.0
    teacher_bonus = user[13] if user[13] else 0
    
    reward = base * speed * nft_boost
    reward += teacher_bonus
    
    # مكافأة عشوائية
    bonus_chance = random.random()
    if bonus_chance > 0.9:
        reward *= 2
        return reward, "🎉 مكافأة مضاعفة!"
    elif bonus_chance > 0.7:
        reward *= 1.5
        return reward, "⭐ مكافأة إضافية!"
    
    return reward, None

def can_mine(user):
    if not user[9]:  # last_mine is None
        return True
    last_mine = datetime.fromisoformat(user[9])
    return datetime.now() >= last_mine + timedelta(hours=MINE_INTERVAL_HOURS)

def time_until_mine(user):
    if not user[9]:
        return None
    last_mine = datetime.fromisoformat(user[9])
    next_mine = last_mine + timedelta(hours=MINE_INTERVAL_HOURS)
    remaining = next_mine - datetime.now()
    if remaining.total_seconds() <= 0:
        return None
    hours = int(remaining.total_seconds() // 3600)
    minutes = int((remaining.total_seconds() % 3600) // 60)
    return f"{hours}س {minutes}د"

# ===================== DAILY REWARDS =====================
DAILY_REWARDS = {
    1: 0.1, 2: 0.15, 3: 0.2, 4: 0.25, 5: 0.3,
    6: 0.35, 7: 0.5,  8: 0.2, 9: 0.25, 10: 0.3,
    11: 0.35, 12: 0.4, 13: 0.45, 14: 0.6, 15: 0.3,
    16: 0.35, 17: 0.4, 18: 0.45, 19: 0.5, 20: 0.55,
    21: 0.6, 22: 0.65, 23: 0.7, 24: 0.75, 25: 0.8,
    26: 0.85, 27: 0.9, 28: 0.95, 29: 1.0, 30: 2.0, 31: 2.5
}

def can_claim_daily(user):
    if not user[14]:
        return True
    last_daily = datetime.fromisoformat(user[14])
    now = datetime.now()
    return now.date() > last_daily.date()

def get_today_day():
    return datetime.now().day

def get_monthly_claims(user_id):
    conn = get_db()
    c = conn.cursor()
    now = datetime.now()
    c.execute('''SELECT day_number FROM daily_claims 
        WHERE user_id = ? AND month = ? AND year = ?''',
        (user_id, now.month, now.year))
    claimed = [row[0] for row in c.fetchall()]
    conn.close()
    return claimed

# ===================== HANDLERS =====================
@dp.message(CommandStart())
async def start_handler(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username or ""
    full_name = message.from_user.full_name or "مستخدم"
    
    # فحص كود الإحالة
    referred_by = None
    args = message.text.split()
    if len(args) > 1:
        ref_code = args[1]
        conn = get_db()
        c = conn.cursor()
        c.execute('SELECT user_id FROM users WHERE referral_code = ?', (ref_code,))
        ref_user = c.fetchone()
        conn.close()
        if ref_user and ref_user[0] != user_id:
            referred_by = ref_user[0]
    
    existing = get_user(user_id)
    if not existing:
        ref_code = create_user(user_id, username, full_name, referred_by)
        
        # مكافأة المُحيل
        if referred_by:
            conn = get_db()
            c = conn.cursor()
            c.execute('''UPDATE users SET 
                referral_count = referral_count + 1,
                referral_earnings = referral_earnings + 0.1,
                gold_balance = gold_balance + 0.1
                WHERE user_id = ?''', (referred_by,))
            conn.commit()
            conn.close()
            add_transaction(referred_by, 'referral', 0.1, 'GOLD', f'مكافأة إحالة من {full_name}')
            
            try:
                await bot.send_message(referred_by, 
                    f"🎉 <b>مكافأة إحالة جديدة!</b>\n"
                    f"انضم <b>{full_name}</b> عن طريق رابطك!\n"
                    f"حصلت على <b>+0.1 جرام ذهب</b> 🥇")
            except:
                pass
        
        # مكافأة ترحيب
        update_balance(user_id, gold=0.5)
        add_transaction(user_id, 'welcome', 0.5, 'GOLD', 'مكافأة التسجيل')
        
        welcome_text = (
            f"🥇 <b>مرحباً بك في بوت 1جرام للتعدين!</b>\n\n"
            f"⛏️ قم بتعدين الذهب كل <b>12 ساعة</b>\n"
            f"💱 حوّل ذهبك إلى <b>TON</b> واسحب أرباحك\n"
            f"🎁 حصلت على <b>0.5 جرام ذهب</b> كمكافأة ترحيب!\n\n"
            f"كود الإحالة الخاص بك: <code>{ref_code}</code>\n"
            f"شارك رابط الإحالة واكسب ذهباً أكثر! 🚀"
        )
    else:
        welcome_text = (
            f"👋 <b>أهلاً مجدداً في 1جرام!</b>\n\n"
            f"⛏️ استمر في تعدين الذهب وتحويله إلى TON\n"
            f"اختر من القائمة أدناه 👇"
        )
    
    await message.answer(welcome_text, reply_markup=main_menu_keyboard())

@dp.callback_query(F.data == "main_menu")
async def main_menu_handler(callback: CallbackQuery):
    await callback.message.edit_text(
        "🥇 <b>بوت 1جرام للتعدين</b>\n\nاختر من القائمة:",
        reply_markup=main_menu_keyboard()
    )

@dp.callback_query(F.data == "mine")
async def mine_menu_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    if not user:
        create_user(user_id, callback.from_user.username or "", callback.from_user.full_name or "")
        user = get_user(user_id)
    
    can = can_mine(user)
    time_left = time_until_mine(user)
    
    reward_preview, _ = calculate_mining_reward(user)
    
    text = (
        f"⛏️ <b>لوحة التعدين</b>\n\n"
        f"{'✅ جاهز للتعدين!' if can else f'⏳ الوقت المتبقي: {time_left}'}\n\n"
        f"💰 مكافأة التعدين المتوقعة: <b>{reward_preview:.4f} جرام ذهب</b>\n"
        f"⚡ سرعة التعدين: <b>×{user[11]:.1f}</b>\n"
        f"🎨 تعزيز NFT: <b>×{user[12]:.1f}</b>\n"
        f"⏱️ دورة التعدين: كل <b>12 ساعة</b>\n\n"
        f"🏭 إجمالي ما عدّنته: <b>{user[16]:.4f} جرام ذهب</b>"
    )
    
    await callback.message.edit_text(text, reply_markup=mining_keyboard(can))

@dp.callback_query(F.data == "start_mine")
async def start_mine_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    if not can_mine(user):
        time_left = time_until_mine(user)
        await callback.answer(f"⏳ انتظر {time_left} قبل التعدين التالي!", show_alert=True)
        return
    
    reward, bonus_msg = calculate_mining_reward(user)
    
    # تحديث قاعدة البيانات
    conn = get_db()
    c = conn.cursor()
    c.execute('''UPDATE users SET 
        gold_balance = gold_balance + ?,
        total_mined = total_mined + ?,
        last_mine = ?
        WHERE user_id = ?''', (reward, reward, datetime.now().isoformat(), user_id))
    conn.commit()
    conn.close()
    
    add_transaction(user_id, 'mine', reward, 'GOLD', 'تعدين ذهب')
    
    # مشاركة جزء مع المُحيل (5%)
    user = get_user(user_id)
    if user[5]:  # referred_by
        ref_bonus = reward * 0.05
        conn = get_db()
        c = conn.cursor()
        c.execute('''UPDATE users SET 
            gold_balance = gold_balance + ?,
            referral_earnings = referral_earnings + ?
            WHERE user_id = ?''', (ref_bonus, ref_bonus, user[5]))
        conn.commit()
        conn.close()
        add_transaction(user[5], 'referral_mine', ref_bonus, 'GOLD', f'عمولة تعدين إحالة')
    
    result_text = (
        f"⛏️ <b>تم التعدين بنجاح!</b>\n\n"
        f"🥇 حصلت على: <b>+{reward:.4f} جرام ذهب</b>\n"
        f"{bonus_msg if bonus_msg else ''}\n"
        f"💰 رصيدك الحالي: <b>{user[2] + reward:.4f} جرام</b>\n\n"
        f"⏰ موعد التعدين القادم بعد <b>12 ساعة</b>\n"
        f"💡 احصل على NFT لزيادة مكافآت تعدينك!"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💱 تحويل إلى TON", callback_data="convert_gold")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
    ])
    
    await callback.message.edit_text(result_text, reply_markup=kb)

@dp.callback_query(F.data == "balance")
async def balance_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    if not user:
        await callback.answer("يرجى بدء البوت أولاً")
        return
    
    gold = user[2]
    ton = user[3]
    ton_value = gold * GOLD_TO_TON_RATE
    
    text = (
        f"💰 <b>رصيدي في 1جرام</b>\n\n"
        f"🥇 ذهب: <b>{gold:.6f} جرام</b>\n"
        f"   ≈ <b>{ton_value:.6f} TON</b>\n\n"
        f"💎 TON جاهز للسحب: <b>{ton:.6f} TON</b>\n\n"
        f"📈 إجمالي المعدّن: <b>{user[16]:.6f} جرام</b>\n"
        f"👥 أرباح الإحالات: <b>{user[8]:.6f} جرام</b>\n\n"
        f"💱 سعر التحويل: <b>1 جرام = {GOLD_TO_TON_RATE} TON</b>"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💱 تحويل ذهب → TON", callback_data="convert_gold")],
        [InlineKeyboardButton(text="💸 سحب TON", callback_data="withdraw")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "convert_gold")
async def convert_gold_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    if user[2] <= 0:
        await callback.answer("❌ ليس لديك ذهب للتحويل!", show_alert=True)
        return
    
    gold = user[2]
    ton_amount = gold * GOLD_TO_TON_RATE
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''UPDATE users SET 
        gold_balance = 0,
        ton_balance = ton_balance + ?
        WHERE user_id = ?''', (ton_amount, user_id))
    conn.commit()
    conn.close()
    
    add_transaction(user_id, 'convert', ton_amount, 'TON', f'تحويل {gold:.6f} جرام ذهب')
    
    text = (
        f"✅ <b>تم التحويل بنجاح!</b>\n\n"
        f"🥇 ذهب محوّل: <b>{gold:.6f} جرام</b>\n"
        f"💎 TON مكتسب: <b>{ton_amount:.6f} TON</b>\n\n"
        f"💰 رصيد TON الجديد: <b>{user[3] + ton_amount:.6f} TON</b>\n\n"
        f"💸 الآن يمكنك سحب رصيد TON إلى محفظتك!"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💸 سحب الآن", callback_data="withdraw")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "daily")
async def daily_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    today = get_today_day()
    claimed_days = get_monthly_claims(user_id)
    can_claim = can_claim_daily(user)
    
    now = datetime.now()
    
    # بناء تقويم الشهر
    days_in_month = 30 if now.month in [4,6,9,11] else (28 if now.month == 2 else 31)
    
    calendar_text = "📅 <b>المكافآت اليومية - أيام الشهر</b>\n\n"
    
    for day in range(1, days_in_month + 1):
        reward = DAILY_REWARDS.get(day, 0.1)
        if day in claimed_days:
            status = "✅"
        elif day == today and can_claim:
            status = "🎁"
        elif day < today:
            status = "❌"
        else:
            status = "🔒"
        
        calendar_text += f"{status} يوم {day}: <b>{reward:.2f} جرام</b>\n"
    
    today_reward = DAILY_REWARDS.get(today, 0.1)
    calendar_text += f"\n🎁 مكافأة اليوم ({today}): <b>{today_reward:.2f} جرام ذهب</b>"
    
    if can_claim and today not in claimed_days:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🎁 استلام مكافأة اليوم {today}", callback_data=f"claim_daily_{today}")],
            [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
        ])
    else:
        next_claim = "غداً" if today in claimed_days else "الآن"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"⏳ تم الاستلام - العودة {next_claim}", callback_data="daily_claimed")],
            [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
        ])
    
    await callback.message.edit_text(calendar_text, reply_markup=kb)

@dp.callback_query(F.data.startswith("claim_daily_"))
async def claim_daily_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    day = int(callback.data.split("_")[2])
    
    if not can_claim_daily(user):
        await callback.answer("✅ لقد استلمت مكافأة اليوم مسبقاً!", show_alert=True)
        return
    
    claimed_days = get_monthly_claims(user_id)
    if day in claimed_days:
        await callback.answer("✅ هذا اليوم تم استلامه!", show_alert=True)
        return
    
    reward = DAILY_REWARDS.get(day, 0.1)
    now = datetime.now()
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''UPDATE users SET 
        gold_balance = gold_balance + ?,
        last_daily = ?,
        daily_streak = daily_streak + 1
        WHERE user_id = ?''', (reward, now.isoformat(), user_id))
    c.execute('''INSERT INTO daily_claims (user_id, day_number, month, year, gold_earned)
        VALUES (?, ?, ?, ?, ?)''', (user_id, day, now.month, now.year, reward))
    conn.commit()
    conn.close()
    
    add_transaction(user_id, 'daily', reward, 'GOLD', f'مكافأة يوم {day}')
    
    text = (
        f"🎁 <b>تم استلام مكافأة اليوم {day}!</b>\n\n"
        f"🥇 حصلت على: <b>+{reward:.2f} جرام ذهب</b>\n\n"
        f"💡 استمر يومياً للحصول على مكافآت أكبر!\n"
        f"🏆 مكافأة يوم 30: <b>2.0 جرام</b>\n"
        f"👑 مكافأة يوم 31: <b>2.5 جرام</b>"
    )
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

@dp.callback_query(F.data == "referrals")
async def referrals_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    ref_link = f"https://t.me/{(await bot.get_me()).username}?start={user[4]}"
    
    text = (
        f"👥 <b>نظام الإحالات</b>\n\n"
        f"🔗 رابط الإحالة الخاص بك:\n"
        f"<code>{ref_link}</code>\n\n"
        f"📊 <b>إحصائياتك:</b>\n"
        f"👤 عدد الإحالات: <b>{user[7]}</b> شخص\n"
        f"💰 أرباح الإحالات: <b>{user[8]:.4f} جرام</b>\n\n"
        f"🎁 <b>مكافآت الإحالة:</b>\n"
        f"• <b>0.1 جرام</b> عند تسجيل كل شخص جديد\n"
        f"• <b>5%</b> من كل عملية تعدين يقوم بها من أحلته\n\n"
        f"📤 شارك الرابط واكسب ذهباً بلا حدود!"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 مشاركة الرابط", 
            url=f"https://t.me/share/url?url={ref_link}&text=انضم+معي+في+بوت+1جرام+للتعدين+واكسب+ذهباً+حقيقياً!")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "nft_shop")
async def nft_shop_handler(callback: CallbackQuery):
    text = (
        f"💎 <b>متجر NFT - تعزيز التعدين</b>\n\n"
        f"🎨 <b>أنواع NFT المتاحة:</b>\n\n"
        f"⚡ <b>NFT البرونزي</b>\n"
        f"   تعزيز: ×1.5 سرعة التعدين\n"
        f"   السعر: <b>5 جرام ذهب</b>\n\n"
        f"🥈 <b>NFT الفضي</b>\n"
        f"   تعزيز: ×2.0 سرعة التعدين\n"
        f"   السعر: <b>15 جرام ذهب</b>\n\n"
        f"🥇 <b>NFT الذهبي</b>\n"
        f"   تعزيز: ×3.0 سرعة التعدين\n"
        f"   السعر: <b>35 جرام ذهب</b>\n\n"
        f"💎 <b>NFT الماسي</b>\n"
        f"   تعزيز: ×5.0 سرعة التعدين\n"
        f"   السعر: <b>80 جرام ذهب</b>\n\n"
        f"⚠️ <b>ملاحظة:</b> يُطبق أعلى NFT تمتلكه تلقائياً"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚡ شراء البرونزي (5 جرام)", callback_data="buy_nft_bronze")],
        [InlineKeyboardButton(text="🥈 شراء الفضي (15 جرام)", callback_data="buy_nft_silver")],
        [InlineKeyboardButton(text="🥇 شراء الذهبي (35 جرام)", callback_data="buy_nft_gold")],
        [InlineKeyboardButton(text="💎 شراء الماسي (80 جرام)", callback_data="buy_nft_diamond")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb)

NFT_PRICES = {
    'bronze': (5.0, 1.5, "البرونزي ⚡"),
    'silver': (15.0, 2.0, "الفضي 🥈"),
    'gold': (35.0, 3.0, "الذهبي 🥇"),
    'diamond': (80.0, 5.0, "الماسي 💎")
}

@dp.callback_query(F.data.startswith("buy_nft_"))
async def buy_nft_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    nft_type = callback.data.replace("buy_nft_", "")
    user = get_user(user_id)
    
    if nft_type not in NFT_PRICES:
        await callback.answer("❌ نوع غير معروف", show_alert=True)
        return
    
    price, boost, name = NFT_PRICES[nft_type]
    
    if user[2] < price:
        await callback.answer(f"❌ رصيدك غير كافٍ! تحتاج {price} جرام", show_alert=True)
        return
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''UPDATE users SET 
        gold_balance = gold_balance - ?,
        nft_boost = ?
        WHERE user_id = ?''', (price, boost, user_id))
    c.execute('''INSERT INTO nfts (user_id, nft_type, boost_percent)
        VALUES (?, ?, ?)''', (user_id, nft_type, boost))
    conn.commit()
    conn.close()
    
    add_transaction(user_id, 'nft_buy', -price, 'GOLD', f'شراء NFT {name}')
    
    text = (
        f"✅ <b>تم شراء NFT {name}!</b>\n\n"
        f"⚡ تعزيز التعدين النشط: <b>×{boost}</b>\n"
        f"💰 تم خصم: <b>{price} جرام ذهب</b>\n\n"
        f"🚀 ستعدن الآن <b>{boost}x</b> أضعاف المعتاد في كل دورة!"
    )
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

@dp.callback_query(F.data == "my_nfts")
async def my_nfts_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT nft_type, boost_percent, acquired_date FROM nfts WHERE user_id = ? ORDER BY boost_percent DESC', (user_id,))
    nfts = c.fetchall()
    conn.close()
    
    if not nfts:
        text = (
            f"🎨 <b>مجموعة NFT الخاصة بك</b>\n\n"
            f"❌ لا تمتلك أي NFT حالياً\n\n"
            f"💡 اشترِ NFT من المتجر لتعزيز سرعة تعدينك!"
        )
    else:
        text = f"🎨 <b>مجموعة NFT الخاصة بك</b>\n\n"
        text += f"⚡ تعزيز نشط: <b>×{user[12]:.1f}</b>\n\n"
        for nft in nfts:
            _, name = NFT_PRICES.get(nft[0], (0, 0, nft[0]))[0], NFT_PRICES.get(nft[0], (0, 0, nft[0]))[2]
            text += f"• NFT {name}: ×{nft[1]}\n"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 شراء المزيد", callback_data="nft_shop")],
        [InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")]
    ])
    
    await callback.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "withdraw")
async def withdraw_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    min_withdraw = 0.1  # TON
    
    text = (
        f"💸 <b>سحب الأرباح</b>\n\n"
        f"💎 رصيد TON المتاح: <b>{user[3]:.6f} TON</b>\n\n"
        f"📋 <b>شروط السحب:</b>\n"
        f"• الحد الأدنى: <b>{min_withdraw} TON</b>\n"
        f"• يجب ربط محفظة TON أولاً\n\n"
        f"🔗 المحفظة الحالية: {user[17] if user[17] else '❌ غير مربوطة'}\n\n"
        f"⚡ يتم معالجة السحب خلال <b>24 ساعة</b>"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    
    if not user[17]:
        kb.inline_keyboard.append([InlineKeyboardButton(text="🔗 ربط محفظة TON", callback_data="link_wallet")])
    
    if user[3] >= min_withdraw and user[17]:
        kb.inline_keyboard.append([InlineKeyboardButton(text=f"💸 سحب {user[3]:.4f} TON", callback_data="confirm_withdraw")])
    
    kb.inline_keyboard.append([InlineKeyboardButton(text="💱 تحويل ذهب أولاً", callback_data="convert_gold")])
    kb.inline_keyboard.append([InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")])
    
    await callback.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "confirm_withdraw")
async def confirm_withdraw_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    if user[3] < 0.1:
        await callback.answer("❌ رصيد غير كافٍ! الحد الأدنى 0.1 TON", show_alert=True)
        return
    
    amount = user[3]
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''INSERT INTO withdrawals (user_id, amount_gold, amount_ton) VALUES (?, ?, ?)''',
        (user_id, 0, amount))
    c.execute('UPDATE users SET ton_balance = 0 WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()
    
    add_transaction(user_id, 'withdraw', -amount, 'TON', f'طلب سحب إلى {user[17]}')
    
    # إشعار المالك
    try:
        await bot.send_message(config.OWNER_ID,
            f"💸 <b>طلب سحب جديد!</b>\n\n"
            f"👤 المستخدم: {user[2]} (ID: {user_id})\n"
            f"💎 المبلغ: <b>{amount:.6f} TON</b>\n"
            f"🔗 المحفظة: <code>{user[17]}</code>\n\n"
            f"⚡ يجب الإرسال من:\n<code>{config.OWNER_WALLET}</code>")
    except:
        pass
    
    text = (
        f"✅ <b>تم إرسال طلب السحب!</b>\n\n"
        f"💎 المبلغ: <b>{amount:.6f} TON</b>\n"
        f"🔗 إلى المحفظة: <code>{user[17]}</code>\n\n"
        f"⏳ سيتم المعالجة خلال <b>24 ساعة</b>\n"
        f"📲 ستتلقى إشعاراً عند اكتمال التحويل"
    )
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

@dp.callback_query(F.data == "link_wallet")
async def link_wallet_handler(callback: CallbackQuery):
    text = (
        f"🔗 <b>ربط محفظة TON</b>\n\n"
        f"أرسل عنوان محفظة TON الخاصة بك:\n"
        f"(يبدأ بـ UQ أو EQ)\n\n"
        f"مثال: <code>UQA2CLot73qOKb_2BSmqOsUA0TzHYPuyB4QFT3G2quUcZdTg</code>"
    )
    
    # حفظ حالة الانتظار
    conn = get_db()
    c = conn.cursor()
    c.execute('UPDATE users SET ton_wallet = ? WHERE user_id = ?', 
        ('PENDING', callback.from_user.id))
    conn.commit()
    conn.close()
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

@dp.message(F.text.startswith(("UQ", "EQ")))
async def wallet_input_handler(message: types.Message):
    user_id = message.from_user.id
    user = get_user(user_id)
    
    if not user or user[17] != 'PENDING':
        return
    
    wallet = message.text.strip()
    if len(wallet) < 48:
        await message.answer("❌ عنوان المحفظة غير صحيح! يجب أن يكون 48 حرفاً على الأقل")
        return
    
    conn = get_db()
    c = conn.cursor()
    c.execute('UPDATE users SET ton_wallet = ? WHERE user_id = ?', (wallet, user_id))
    conn.commit()
    conn.close()
    
    await message.answer(
        f"✅ <b>تم ربط المحفظة بنجاح!</b>\n\n"
        f"🔗 <code>{wallet}</code>\n\n"
        f"الآن يمكنك سحب أرباحك TON!",
        reply_markup=back_keyboard()
    )

@dp.callback_query(F.data == "teacher_program")
async def teacher_program_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    text = (
        f"👨‍🏫 <b>برنامج المعلمين</b>\n\n"
        f"كن معلماً وعلّم الآخرين التعدين!\n\n"
        f"<b>مزايا المعلم:</b>\n"
        f"• +0.05 جرام إضافي في كل دورة تعدين\n"
        f"• 10% من أرباح الطلاب المتعلمين\n"
        f"• شارة 👨‍🏫 المعلم الخاصة\n\n"
        f"<b>شروط التأهل:</b>\n"
        f"✅ 10+ إحالات نشطة\n"
        f"✅ 30+ يوم في البوت\n"
        f"✅ 50+ جرام إجمالي تعدين\n\n"
        f"<b>حالتك الحالية:</b>\n"
        f"👥 الإحالات: {user[7]}/10\n"
        f"⛏️ إجمالي التعدين: {user[16]:.2f}/50 جرام\n"
        f"👨‍🏫 البونص الحالي: {user[13]:.4f} جرام/دورة"
    )
    
    qualified = user[7] >= 10 and user[16] >= 50
    
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    if qualified and user[13] == 0:
        kb.inline_keyboard.append([InlineKeyboardButton(text="👨‍🏫 التقديم كمعلم", callback_data="apply_teacher")])
    kb.inline_keyboard.append([InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")])
    
    await callback.message.edit_text(text, reply_markup=kb)

@dp.callback_query(F.data == "apply_teacher")
async def apply_teacher_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    if user[7] < 10 or user[16] < 50:
        await callback.answer("❌ لا تستوفي الشروط بعد!", show_alert=True)
        return
    
    conn = get_db()
    c = conn.cursor()
    c.execute('UPDATE users SET teacher_bonus = 0.05 WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()
    
    await callback.message.edit_text(
        f"🎉 <b>مبروك! أصبحت معلماً في 1جرام!</b>\n\n"
        f"👨‍🏫 الآن تحصل على <b>+0.05 جرام</b> إضافي في كل دورة تعدين\n\n"
        f"استمر في دعوة المزيد وزيادة التعدين!",
        reply_markup=back_keyboard()
    )

@dp.callback_query(F.data == "stats")
async def stats_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = get_user(user_id)
    
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM transactions WHERE user_id = ?', (user_id,))
    tx_count = c.fetchone()[0]
    c.execute('SELECT COUNT(*) FROM nfts WHERE user_id = ?', (user_id,))
    nft_count = c.fetchone()[0]
    conn.close()
    
    join_date = user[17] if len(user) > 17 else "غير معروف"
    
    text = (
        f"📊 <b>إحصائياتي الكاملة</b>\n\n"
        f"💰 رصيد الذهب: <b>{user[2]:.6f} جرام</b>\n"
        f"💎 رصيد TON: <b>{user[3]:.6f} TON</b>\n"
        f"⛏️ إجمالي التعدين: <b>{user[16]:.6f} جرام</b>\n\n"
        f"👥 الإحالات: <b>{user[7]}</b>\n"
        f"💸 أرباح الإحالات: <b>{user[8]:.6f} جرام</b>\n\n"
        f"🎨 NFT المملوكة: <b>{nft_count}</b>\n"
        f"⚡ تعزيز التعدين: <b>×{user[12]:.1f}</b>\n"
        f"📅 سلسلة الأيام اليومية: <b>{user[15]} يوم</b>\n"
        f"📝 إجمالي المعاملات: <b>{tx_count}</b>\n\n"
        f"{'👨‍🏫 معلم معتمد ✅' if user[13] > 0 else '👤 مستخدم عادي'}"
    )
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

@dp.callback_query(F.data == "leaderboard")
async def leaderboard_handler(callback: CallbackQuery):
    conn = get_db()
    c = conn.cursor()
    c.execute('''SELECT user_id, full_name, total_mined, referral_count 
        FROM users ORDER BY total_mined DESC LIMIT 10''')
    top = c.fetchall()
    conn.close()
    
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    
    text = "🏆 <b>لوحة الصدارة - أكثر المعدنين</b>\n\n"
    
    for i, user_data in enumerate(top):
        name = user_data[1] or f"مستخدم {user_data[0]}"
        text += f"{medals[i]} <b>{name}</b>\n"
        text += f"   ⛏️ {user_data[2]:.4f} جرام | 👥 {user_data[3]} إحالة\n\n"
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

@dp.callback_query(F.data == "info")
async def info_handler(callback: CallbackQuery):
    text = (
        f"ℹ️ <b>معلومات بوت 1جرام</b>\n\n"
        f"⛏️ <b>كيفية التعدين:</b>\n"
        f"اضغط 'تعدين الذهب' كل 12 ساعة للحصول على ذهب\n\n"
        f"💱 <b>التحويل:</b>\n"
        f"1 جرام ذهب = {GOLD_TO_TON_RATE} TON\n\n"
        f"🎨 <b>NFT:</b>\n"
        f"تعزز سرعة التعدين من ×1.5 حتى ×5\n\n"
        f"📅 <b>المكافآت اليومية:</b>\n"
        f"سجّل يومياً للحصول على ذهب إضافي\n\n"
        f"👥 <b>الإحالات:</b>\n"
        f"0.1 جرام + 5% من تعدين كل إحالة\n\n"
        f"👨‍🏫 <b>برنامج المعلمين:</b>\n"
        f"علّم الآخرين واكسب بونصات إضافية\n\n"
        f"💸 <b>السحب:</b>\n"
        f"حوّل ذهبك إلى TON واسحبه لمحفظتك\n"
        f"الحد الأدنى: 0.1 TON"
    )
    
    await callback.message.edit_text(text, reply_markup=back_keyboard())

# ===================== ADMIN COMMANDS =====================
@dp.message(Command("admin"))
async def admin_handler(message: types.Message):
    if message.from_user.id != config.OWNER_ID:
        return
    
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM users')
    total_users = c.fetchone()[0]
    c.execute('SELECT SUM(gold_balance), SUM(ton_balance), SUM(total_mined) FROM users')
    totals = c.fetchone()
    c.execute('SELECT COUNT(*) FROM withdrawals WHERE status = "pending"')
    pending_withdrawals = c.fetchone()[0]
    conn.close()
    
    text = (
        f"🛡️ <b>لوحة تحكم المالك</b>\n\n"
        f"👥 إجمالي المستخدمين: <b>{total_users}</b>\n"
        f"🥇 إجمالي الذهب في التداول: <b>{totals[0]:.4f} جرام</b>\n"
        f"💎 إجمالي TON في التداول: <b>{totals[1]:.4f} TON</b>\n"
        f"⛏️ إجمالي ما تم تعدينه: <b>{totals[2]:.4f} جرام</b>\n"
        f"⏳ طلبات سحب معلقة: <b>{pending_withdrawals}</b>\n\n"
        f"💼 محفظة المالك:\n<code>{config.OWNER_WALLET}</code>"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 طلبات السحب المعلقة", callback_data="admin_withdrawals")],
        [InlineKeyboardButton(text="📢 إرسال إشعار للجميع", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="💰 إضافة رصيد لمستخدم", callback_data="admin_add_balance")]
    ])
    
    await message.answer(text, reply_markup=kb)

@dp.callback_query(F.data == "admin_withdrawals")
async def admin_withdrawals_handler(callback: CallbackQuery):
    if callback.from_user.id != config.OWNER_ID:
        return
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''SELECT w.id, w.user_id, u.full_name, w.amount_ton, u.ton_wallet, w.request_date
        FROM withdrawals w JOIN users u ON w.user_id = u.user_id
        WHERE w.status = "pending" LIMIT 10''')
    withdrawals = c.fetchall()
    conn.close()
    
    if not withdrawals:
        await callback.message.edit_text("✅ لا توجد طلبات سحب معلقة")
        return
    
    text = "📋 <b>طلبات السحب المعلقة:</b>\n\n"
    kb_buttons = []
    
    for w in withdrawals:
        text += (
            f"🔸 طلب #{w[0]}\n"
            f"👤 {w[2]} (ID: {w[1]})\n"
            f"💎 {w[3]:.6f} TON\n"
            f"🔗 <code>{w[4]}</code>\n\n"
        )
        kb_buttons.append([InlineKeyboardButton(
            text=f"✅ تأكيد #{w[0]}", callback_data=f"approve_withdraw_{w[0]}")])
    
    kb_buttons.append([InlineKeyboardButton(text="🔙 رجوع", callback_data="main_menu")])
    
    await callback.message.edit_text(text, 
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons))

@dp.callback_query(F.data.startswith("approve_withdraw_"))
async def approve_withdraw_handler(callback: CallbackQuery):
    if callback.from_user.id != config.OWNER_ID:
        return
    
    withdrawal_id = int(callback.data.split("_")[2])
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''UPDATE withdrawals SET status = "completed", process_date = ? 
        WHERE id = ?''', (datetime.now().isoformat(), withdrawal_id))
    c.execute('SELECT user_id, amount_ton FROM withdrawals WHERE id = ?', (withdrawal_id,))
    w = c.fetchone()
    conn.commit()
    conn.close()
    
    if w:
        try:
            await bot.send_message(w[0],
                f"✅ <b>تم تأكيد السحب!</b>\n\n"
                f"💎 تم إرسال <b>{w[1]:.6f} TON</b> إلى محفظتك\n"
                f"شكراً لاستخدامك بوت 1جرام! 🥇")
        except:
            pass
    
    await callback.answer("✅ تم تأكيد السحب!", show_alert=True)

# ===================== MAIN =====================
async def main():
    init_db()
    logger.info("🥇 بوت 1جرام يعمل...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
