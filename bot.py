import telebot
from telebot import types
from telebot.types import InlineKeyboardButton, InlineKeyboardMarkup, CopyTextButton
import requests
import time
import re
from langdetect import detect
import phonenumbers
from phonenumbers import geocoder
import threading

# ==================== CONFIGURATION ====================
BOT_TOKEN = "8906385956:AAEQ7I3XAXPxYJ-AZXu_vgwKXKTvywnyPRs"
ADMIN_ID = 8523774444  # এডমিন আইডি

# UnixSMS API Config
API_URL = "https://agent-api.unixsms.com/v2/cdr"
API_TOKEN = "simple_v2_IgE7OEF0mKW9-B1-XnFtk6ogDRpVp0MZrEY0VPpahx8a0tTO"

# গ্রুপ কনফিগারেশন
GROUPS_CONFIG = {
    "-1003850531522": {
        "bot_link": "https://t.me/hot_otp_bot",
        "support_link": "https://t.me/+2N8t3K8tE0I3NGE1"
    },
    "-1002414484554": {
        "bot_link": "https://t.me/hot_otp_bot",
        "support_link": "https://t.me/facboo578"
    }
}

bot = telebot.TeleBot(BOT_TOKEN)

# রিকোয়েস্ট স্পিড বাড়ানোর জন্য সেশন
http_session = requests.Session()

# ডেটাবেজ
added_numbers = []       # এডমিনের যুক্ত করা নম্বর
assigned_numbers = set() # এডমিনের ইউজ করা/অ্যাসাইন করা নম্বর
processed_ids = set()    # প্রসেস করা মেসেজ আইডি
is_first_run = True      # প্রথমবার রান ফ্ল্যাগ

# Country Code -> Flag Helper
def get_country_info(phone_number):
    try:
        clean = phone_number if phone_number.startswith('+') else '+' + phone_number
        parsed = phonenumbers.parse(clean)
        country_code = geocoder.region_code_for_number(parsed)
        if country_code:
            flag = "".join(chr(127397 + ord(c)) for c in country_code.upper())
            return flag, country_code
    except:
        pass
    return "🌐", "GLOBAL"

# Language Detector Helper
def detect_language(text):
    try:
        lang = detect(text).upper()
        return lang[:2]
    except:
        return "EN"

# Service Short Name (কোনো ইমোজি ছাড়া)
def get_service_short_name(cli, message):
    text = f"{cli} {message}".lower()
    if "whatsapp" in text:
        return "WP"
    elif "telegram" in text:
        return "TG"
    elif "tiktok" in text:
        return "TT"
    elif "facebook" in text or "fb" in text:
        return "FB"
    elif "google" in text:
        return "GO"
    elif "instagram" in text:
        return "IG"
    else:
        clean_cli = re.sub(r'[^a-zA-Z0-9]', '', cli).upper()
        return clean_cli[:3] if clean_cli else "SWI"

# OTP Extractor Helper
def extract_otp(message):
    match = re.search(r'\b\d{4,8}\b|\b\d{3}-\d{3}\b', message)
    if match:
        return match.group(0)
    return "N/A"

# Custom Number Formatter with Bold: 964751622344 -> <b>964</b>‣RABBI‣<b>344</b>
def format_custom_number_bold(number_str):
    clean = re.sub(r'\D', '', number_str)
    if len(clean) >= 6:
        first_3 = clean[:3]
        last_3 = clean[-3:]
        return f"<b>{first_3}</b>‣RABBI‣<b>{last_3}</b>"
    return f"<b>{clean}</b>"

# --- Admin Handlers ---
@bot.message_handler(commands=['start'])
def start_cmd(message):
    if message.chat.id == ADMIN_ID:
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add("➕ Add Number", "📱 Get Number")
        bot.send_message(ADMIN_ID, "👋 Welcome Admin Panel!", reply_markup=markup)
    else:
        bot.send_message(message.chat.id, "❌ Access Denied!")

@bot.message_handler(func=lambda m: m.text == "➕ Add Number" and m.chat.id == ADMIN_ID)
def add_num_prompt(message):
    msg = bot.send_message(ADMIN_ID, "নতুন নম্বরগুলো মেসেজ দিয়ে পাঠান (কমা বা নিউলাইন দিয়ে আলাদা করতে পারেন):")
    bot.register_next_step_handler(msg, process_add_number)

def process_add_number(message):
    raw_nums = re.findall(r'\+?\d{8,15}', message.text)
    added_count = 0
    for num in raw_nums:
        clean_num = num.replace("+", "")
        if clean_num not in added_numbers and clean_num not in assigned_numbers:
            added_numbers.append(clean_num)
            added_count += 1
    bot.send_message(ADMIN_ID, f"✅ {added_count} টি নতুন নম্বর যুক্ত হয়েছে! মোট বাকি নম্বর: {len(added_numbers)}")

@bot.message_handler(func=lambda m: m.text == "📱 Get Number" and m.chat.id == ADMIN_ID)
def get_number_handler(message):
    if len(added_numbers) < 2:
        bot.send_message(ADMIN_ID, f"⚠️ পর্যাপ্ত নম্বর নেই! বর্তমানে লিস্টে {len(added_numbers)} টি নম্বর আছে। আগে নম্বর যুক্ত করুন।")
        return
    
    num1 = added_numbers.pop(0)
    num2 = added_numbers.pop(0)
    
    assigned_numbers.add(num1)
    assigned_numbers.add(num2)
    
    response = (
        f"📱 <b>Assigned Numbers:</b>\n\n"
        f"1️⃣ <code>+{num1}</code>\n"
        f"2️⃣ <code>+{num2}</code>\n\n"
        f"<i>এই ২টি নম্বরে ওটিপি আসলে সরাসরি আপনার ইনবক্সে চলে আসবে।</i>"
    )
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔄 Change Number", callback_data="change_number"))
    
    bot.send_message(ADMIN_ID, response, parse_mode="HTML", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "change_number")
def callback_change_num(call):
    if call.message.chat.id == ADMIN_ID:
        get_number_handler(call.message)

# --- Ultra-Fast SMS Fetcher & Forwarder ---
def fetch_and_forward():
    global is_first_run
    
    limit = 5 if is_first_run else 10
    params = {"token": API_TOKEN, "records": limit}
    
    try:
        res = http_session.get(API_URL, params=params, timeout=5)
        if res.status_code != 200:
            return
        
        data = res.json()
        records = data if isinstance(data, list) else data.get("data", [])
        if isinstance(records, list):
            records.reverse()

        if not records:
            return

        for item in records:
            if not isinstance(item, dict):
                continue

            sms_time = item.get('dt', '')
            number = str(item.get('num', ''))
            cli = item.get('cli', 'N/A')
            sms_text = item.get('message', '')

            unique_id = f"{number}_{sms_time}_{sms_text}"
            if unique_id in processed_ids:
                continue

            flag, country_code = get_country_info(number)
            service_short = get_service_short_name(cli, sms_text)
            lang = detect_language(sms_text)
            otp_code = extract_otp(sms_text)

            clean_num = number.replace("+", "")
            formatted_num_bold = format_custom_number_bold(clean_num)

            # ১. গ্রুপে ফরোয়ার্ড
            for group_id, cfg in GROUPS_CONFIG.items():
                group_msg = (
                    f"{flag} {country_code} » {service_short} » {formatted_num_bold} ‣ {lang}"
                )
                
                markup = InlineKeyboardMarkup(row_width=2)
                
                # সরাসরি টেলিগ্রাম কপি টেক্সট বাটন
                copy_btn = InlineKeyboardButton(
                    text=f"{otp_code}", 
                    copy_text=CopyTextButton(text=str(otp_code))
                )
                bot_btn = InlineKeyboardButton("🤖 Nmbr Bot", url=cfg["bot_link"])
                support_btn = InlineKeyboardButton("👥 Sprt Grup", url=cfg["support_link"])
                
                markup.add(copy_btn)
                markup.add(bot_btn, support_btn)

                try:
                    bot.send_message(group_id, group_msg, parse_mode="HTML", reply_markup=markup)
                except Exception as e:
                    print(f"Error sending to group {group_id}: {e}")

            # ২. এডমিন ইনবক্সে ফরোয়ার্ড (শুধুমাত্র নির্ধারিত নম্বরের ওটিপি)
            if clean_num in assigned_numbers:
                admin_msg = (
                    f"<code>+{clean_num}</code>\n"
                    f"<code>{otp_code}</code>"
                )
                try:
                    bot.send_message(ADMIN_ID, admin_msg, parse_mode="HTML")
                except Exception as e:
                    print(f"Error sending to Admin DM: {e}")

            processed_ids.add(unique_id)

        if is_first_run:
            is_first_run = False
            print("✅ Initial 5 old messages processed! Running real-time mode...")

    except Exception as e:
        print(f"Error in polling: {e}")

# --- Background Listener (High Speed) ---
def background_worker():
    while True:
        fetch_and_forward()
        if len(processed_ids) > 2000:
            processed_ids.clear()
        time.sleep(0.1)

if __name__ == "__main__":
    print("🤖 Ultra-Fast OTP Bot Active...")
    t = threading.Thread(target=background_worker)
    t.daemon = True
    t.start()
    
    bot.infinity_polling()