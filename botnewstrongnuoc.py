import discord
from discord.ext import commands, tasks
import feedparser
from google import genai
from flask import Flask
from threading import Thread
import os
import asyncio 

# ================= 1. CẤU HÌNH BẢO MẬT =================
DISCORD_TOKEN = os.environ.get('DISCORD_TOKEN')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
CHANNEL_ID = 1479354220602855464

# ================= 2. NGUỒN TIN TỨC =================
RSS_URLS = [
    'https://vnexpress.net/rss/tin-noi-bat.rss',
    'https://vnexpress.net/rss/the-gioi.rss',
    'https://news.zing.vn/rss/the-gioi.rss',
    'https://news.zing.vn/rss/giai-tri.rss',
    'https://news.zing.vn/rss/kinh-doanh-tai-chinh.rss',
    'https://tuoitre.vn/rss/phap-luat.rss',
    'https://tuoitre.vn/rss/kinh-doanh.rss',
    'https://tuoitre.vn/rss/the-gioi.rss'
]

# --- HÀM TÌM HÌNH ẢNH TRONG BÁO ---
def get_image_url(entry):
    if 'media_content' in entry and len(entry.media_content) > 0:
        return entry.media_content[0].get('url')
    if 'media_thumbnail' in entry and len(entry.media_thumbnail) > 0:
        return entry.media_thumbnail[0].get('url')
    if 'links' in entry:
        for link in entry.links:
            if 'image' in link.get('type', ''):
                return link.get('href')
    return None

# ================= 3. TRANG WEB ẢO =================
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot đang hoạt động 24/7 cực kỳ khỏe mạnh!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()

# ================= 4. KHỞI TẠO BOT & AI =================
client = genai.Client(api_key=GEMINI_API_KEY)
intents = discord.Intents.default()
intents.message_content = True 
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print('====================================')
    print(f'Thành công! Bot {bot.user} đã sẵn sàng trên đám mây.')
    print('====================================')
    if not check_news.is_running():
        check_news.start()

# ================= 5. QUÉT BÁO TỰ ĐỘNG =================
@tasks.loop(minutes=30) 
async def check_news():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        return

    for url in RSS_URLS:
        try:
            feed = feedparser.parse(url)
            if feed.entries:
                latest = feed.entries[0] 
                
                is_duplicate = False
                async for message in channel.history(limit=20):
                    if message.embeds:
                        for embed in message.embeds:
                            if embed.url == latest.link:
                                is_duplicate = True
                                break
                
                if not is_duplicate:
                    summary_text = latest.summary if 'summary' in latest else 'Không có tóm tắt.'
                    
                    prompt = f"""Tin tức: '{latest.title}'. Tóm tắt: '{summary_text}'. 
                    Nhiệm vụ:
                    1. Đóng vai chuyên gia thị trường sắc sảo.
                    2. Viết bình luận 2-3 câu bằng tiếng Việt.
                    3. Mở đầu bằng [HOT] nếu chấn động, [THƯỜNG] nếu bình thường.
                    4. TUYỆT ĐỐI KHÔNG dùng ký hiệu || trong câu trả lời."""
                    
                    try:
                        response = client.models.generate_content(
                            model='gemini-2.5-flash',
                            contents=prompt,
                        )
                        ai_comment = response.text
                    except Exception:
                        ai_comment = "[THƯỜNG] AI đang bận chút xíu, anh em bấm vào tiêu đề đọc tạm nhé!"

                    try:
                        domain_name = url.split('/')[2] 
                    except:
                        domain_name = "Nguồn bên ngoài"
                    
                    embed_color = 0x2ecc71 
                    # Đã sửa: Không để trống nội dung để tránh Discord gom tin nhắn
                    alert_msg = "📰 **Tin thị trường mới nhất:**" 
                    
                    if "[HOT]" in ai_comment.upper():
                        embed_color = 0xe74c3c 
                        alert_msg = "🚨 **CÓ BIẾN LỚN ANH EM ƠI!**"
                        ai_comment = ai_comment.replace("[HOT]", "").replace("[hot]", "").strip()
                    else:
                        ai_comment = ai_comment.replace("[THƯỜNG]", "").replace("[thường]", "").strip()

                    embed = discord.Embed(
                        title=latest.title, 
                        url=latest.link, 
                        description=f"🤖 **Góc nhìn chuyên gia:**\n{ai_comment}", 
                        color=embed_color
                    )
                    embed.set_author(name=f"Nguồn: {domain_name}")
                    
                    img = get_image_url(latest)
                    if img:
                        embed.set_image(url=img)

                    await channel.send(content=alert_msg, embed=embed)
                    await asyncio.sleep(5) # Tăng lên 5 giây để Discord không đánh dấu spam
                    
        except Exception:
            pass

# ================= 6. LỆNH GỌI THỦ CÔNG: !tinmoi =================
@bot.command(name='tinmoi')
async def tinmoi(ctx):
    await ctx.send("⏳ Đang lướt báo và nhờ AI phân tích từng tin một, sếp đợi em vài giây nhé...")
    for url in RSS_URLS:
        try:
            feed = feedparser.parse(url)
            if feed.entries:
                latest = feed.entries[0] 
                summary_text = latest.summary if 'summary' in latest else 'Không có tóm tắt.'
                
                prompt = f"""Tin tức: '{latest.title}'. Tóm tắt: '{summary_text}'. 
                Nhiệm vụ: Đóng vai chuyên gia tin tức kinh tế, bình luận 2-3 câu bằng tiếng Việt. 
                Mở đầu bằng [HOT] hoặc [THƯỜNG]. TUYỆT ĐỐI KHÔNG dùng ký hiệu ||."""
                
                try:
                    response = client.models.generate_content(
                        model='gemini-2.5-flash',
                        contents=prompt,
                    )
                    ai_comment = response.text
                except Exception:
                    ai_comment = "[THƯỜNG] AI đang bận, anh em bấm vào tiêu đề đọc tin gốc nhé!"

                try:
                    domain_name = url.split('/')[2] 
                except:
                    domain_name = "Nguồn bên ngoài"
                
                embed_color = 0x2ecc71
                # Đã sửa: Luôn có chữ đi kèm để tránh lỗi ẩn nội dung
                alert_msg = "📰 **Tin thị trường mới nhất:**"
                
                if "[HOT]" in ai_comment.upper():
                    embed_color = 0xe74c3c
                    alert_msg = "🚨 **TIN NÓNG ĐÂY!**"
                    ai_comment = ai_comment.replace("[HOT]", "").replace("[hot]", "").strip()
                else:
                    ai_comment = ai_comment.replace("[THƯỜNG]", "").replace("[thường]", "").strip()

                embed = discord.Embed(
                    title=latest.title, 
                    url=latest.link, 
                    description=f"🤖 **Góc nhìn chuyên gia:**\n{ai_comment}", 
                    color=embed_color
                )
                embed.set_author(name=f"Nguồn: {domain_name}")

                img = get_image_url(latest)
                if img:
                    embed.set_image(url=img)
                
                await ctx.send(content=alert_msg, embed=embed)
                await asyncio.sleep(5) # Tăng lên 5 giây để AI và Discord cùng kịp thở

        except Exception:
            pass

# ================= 7. KÍCH HOẠT HỆ THỐNG =================
keep_alive()

if DISCORD_TOKEN:
    bot.run(DISCORD_TOKEN)
else:
    print("LỖI: Chưa tìm thấy DISCORD_TOKEN trong ổ khóa của Replit!")