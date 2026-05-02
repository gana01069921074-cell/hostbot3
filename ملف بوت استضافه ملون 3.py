import telebot
from telebot import types
import os
import subprocess
import sqlite3

# --- الإعدادات ---
TOKEN = "8794432010:AAGyGTNbwSayhtYgMqQsfnSeq-axP0orQ6Q"
bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

UPLOAD_FOLDER = "hosting_space"
if not os.path.exists(UPLOAD_FOLDER): os.makedirs(UPLOAD_FOLDER)

DB_FILE = "system_data.db"
DEVELOPER_ID = 7399326697
running_processes = {}

# --- إدارة قاعدة البيانات (تأكد من شمول كل الجداول) ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, points INTEGER DEFAULT 0, referrals INTEGER DEFAULT 0)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS channels (channel_id TEXT PRIMARY KEY)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY, filename TEXT, user_id INTEGER)''')
    conn.commit()
    conn.close()

init_db()

def db_query(query, params=(), fetchone=False, fetchall=False):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(query, params)
    res = cursor.fetchone() if fetchone else cursor.fetchall() if fetchall else None
    conn.commit()
    conn.close()
    return res

def is_admin(user_id):
    res = db_query("SELECT user_id FROM admins WHERE user_id = ?", (user_id,), fetchone=True)
    return res is not None or user_id == DEVELOPER_ID

# --- القوائم ---
def main_menu():
    m = types.InlineKeyboardMarkup(row_width=2)
    m.add(types.InlineKeyboardButton("📤 رفع ملف .py", callback_data="upload_now", style='success'),
          types.InlineKeyboardButton("📂 ملفاتي المرفوعة", callback_data="my_files", style='primary'))
    m.add(types.InlineKeyboardButton("💰 نقاطي وإحالاتي", callback_data="points_info", style='success'),
          types.InlineKeyboardButton("🚀 رابط إحالتي", callback_data="ref_link", style='success'))
    m.add(types.InlineKeyboardButton("💳 شحن نقاط", callback_data="buy_points", style='primary'))
    m.add(types.InlineKeyboardButton("👨‍💻 لوحة الإدارة", callback_data="admin_panel", style='danger'))
    return m

def admin_menu():
    m = types.InlineKeyboardMarkup(row_width=2)
    m.add(types.InlineKeyboardButton("➕ إضافة أدمن", callback_data="add_adm", style='primary'),
          types.InlineKeyboardButton("➖ حذف أدمن", callback_data="rem_adm", style='danger'))
    m.add(types.InlineKeyboardButton("📢 إضافة قناة", callback_data="add_ch", style='primary'),
          types.InlineKeyboardButton("🗑️ حذف قناة", callback_data="rem_ch", style='primary'))
    m.add(types.InlineKeyboardButton("📊 الإحصائيات", callback_data="stats", style='primary'),
          types.InlineKeyboardButton("📧 إذاعة عامة", callback_data="broadcast", style='success'))
    m.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="home", style='success'))
    return m

# --- الأوامر ---
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    # نظام الإحالات
    args = message.text.split()
    if not db_query("SELECT user_id FROM users WHERE user_id = ?", (user_id,), fetchone=True):
        referrer = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
        if referrer and referrer != user_id:
            db_query("UPDATE users SET points = points + 1, referrals = referrals + 1 WHERE user_id = ?", (referrer,))
            try: bot.send_message(referrer, "✅ شخص جديد دخل عبر رابطك، حصلت على نقطة!")
            except: pass
        db_query("INSERT INTO users (user_id) VALUES (?)", (user_id,))
    
    bot.send_message(message.chat.id, "أهلاً بك في نظام الاستضافة المتكامل 🚀", reply_markup=main_menu())

# --- معالجة الأزرار (Callback) ---
@bot.callback_query_handler(func=lambda call: True)
def handle_clicks(call):
    uid = call.from_user.id
    cid = call.message.chat.id

    if call.data == "home":
        bot.edit_message_text("🔽 القائمة الرئيسية:", cid, call.message.message_id, reply_markup=main_menu())

    elif call.data == "points_info":
        user = db_query("SELECT points, referrals FROM users WHERE user_id = ?", (uid,), fetchone=True)
        bot.answer_callback_query(call.id, f"💎 نقاطك: {user[0]} | 👥 إحالاتك: {user[1]}", show_alert=True)

    elif call.data == "ref_link":
        bot.edit_message_text(f"🚀 رابط إحالتك الخاص:\nhttps://t.me/{bot.get_me().username}?start={uid}", cid, call.message.message_id, reply_markup=main_menu())

    elif call.data == "my_files":
        files = db_query("SELECT filename FROM files WHERE user_id = ?", (uid,), fetchall=True)
        if not files: return bot.answer_callback_query(call.id, "❌ ليس لديك ملفات مرفوعة.")
        m = types.InlineKeyboardMarkup()
        for f in files: m.add(types.InlineKeyboardButton(f[0], callback_data=f"manage_{f[0]}"))
        m.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="home", style='success'))
        bot.edit_message_text("📂 ملفاتك المرفوعة:", cid, call.message.message_id, reply_markup=m)

    elif call.data == "admin_panel":
        if is_admin(uid):
            bot.edit_message_text("⚙️ لوحة الإدارة:", cid, call.message.message_id, reply_markup=admin_menu())
        else: bot.answer_callback_query(call.id, "❌ للمطور فقط!", show_alert=True)

    # --- معالجة وظائف الإدارة ---
    elif call.data == "add_adm":
        msg = bot.send_message(cid, "👤 أرسل ID الأدمن الجديد:")
        bot.register_next_step_handler(msg, lambda m: db_query("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (int(m.text),)) or bot.send_message(cid, "✅ تم الإضافة"))

    elif call.data == "rem_adm":
        msg = bot.send_message(cid, "➖ أرسل ID الأدمن المراد حذفه:")
        bot.register_next_step_handler(msg, lambda m: db_query("DELETE FROM admins WHERE user_id = ?", (int(m.text),)) or bot.send_message(cid, "✅ تم الحذف"))

    elif call.data == "add_ch":
        msg = bot.send_message(cid, "📢 أرسل ID القناة (يبدأ بـ -100):")
        bot.register_next_step_handler(msg, lambda m: db_query("INSERT OR IGNORE INTO channels (channel_id) VALUES (?)", (m.text,)) or bot.send_message(cid, "✅ تم إضافة القناة"))

    elif call.data == "rem_ch":
        msg = bot.send_message(cid, "🗑️ أرسل ID القناة المراد حذفها:")
        bot.register_next_step_handler(msg, lambda m: db_query("DELETE FROM channels WHERE channel_id = ?", (m.text,)) or bot.send_message(cid, "✅ تم الحذف"))

    elif call.data == "broadcast":
        msg = bot.send_message(cid, "📧 أرسل رسالة الإذاعة الآن:")
        bot.register_next_step_handler(msg, broadcast_func)

    elif call.data == "stats":
        u = db_query("SELECT COUNT(*) FROM users", fetchone=True)[0]
        f = db_query("SELECT COUNT(*) FROM files", fetchone=True)[0]
        bot.edit_message_text(f"📊 الإحصائيات:\n- المستخدمين: {u}\n- الملفات: {f}\n- الاستضافات النشطة: {len(running_processes)}", cid, call.message.message_id, reply_markup=admin_menu())

    elif call.data == "upload_now":
        msg = bot.send_message(cid, "📤 أرسل ملف الـ .py الآن:")
        bot.register_next_step_handler(msg, process_upload)

    elif call.data.startswith("run_"):
        fname = call.data.replace("run_", "")
        try:
            p = subprocess.Popen(["python", os.path.join(UPLOAD_FOLDER, fname)])
            running_processes[fname] = p
            bot.answer_callback_query(call.id, "✅ تم التشغيل!", show_alert=True)
        except Exception as e: bot.send_message(cid, f"❌ خطأ: {e}")

# --- وظائف إضافية ---
def broadcast_func(message):
    users = db_query("SELECT user_id FROM users", fetchall=True)
    for u in users:
        try: bot.copy_message(u[0], message.chat.id, message.message_id)
        except: continue
    bot.send_message(message.chat.id, "✅ تم إرسال الإذاعة.")

def process_upload(message):
    if not message.document or not message.document.file_name.endswith('.py'):
        return bot.send_message(message.chat.id, "❌ أرسل ملف .py فقط!")
    
    f_info = bot.get_file(message.document.file_id)
    downloaded = bot.download_file(f_info.file_path)
    f_path = os.path.join(UPLOAD_FOLDER, message.document.file_name)
    with open(f_path, 'wb') as f: f.write(downloaded)
    
    db_query("INSERT INTO files (filename, user_id) VALUES (?, ?)", (message.document.file_name, message.from_user.id))
    m = types.InlineKeyboardMarkup()
    m.add(types.InlineKeyboardButton("▶️ تشغيل الآن", callback_data=f"run_{message.document.file_name}", style='primary'))
    bot.reply_to(message, "✅ تم الحفظ. اضغط للتشغيل:", reply_markup=m)

bot.polling(none_stop=True)
