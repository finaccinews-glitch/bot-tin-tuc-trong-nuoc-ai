import discord
from discord.ext import commands, tasks
import feedparser
from google import genai
from flask import Flask
from threading import Thread
import os

# ================= ĐÃ ĐƯỢC BẢO MẬT BẰNG SECRETS =================
# CHÚ Ý: KHÔNG dán trực tiếp token thật vào đây nữa nhé!
# Lệnh os.environ.get() sẽ tự động chạy sang Render để lấy mã bí mật của bạn.
DISCORD_TOKEN = os.environ.get('DISCORD_TOKEN')
CHANNEL_ID = 1479354220602855464
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')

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

# --- PHẦN CODE MỚI: TẠO TRANG WEB ẢO ĐỂ GIỮ BOT THỨC ---
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot đang hoạt động 24/7 cực kỳ khỏe mạnh!"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.start()
# --------------------------------------------------------

client = genai.Client(api_key=GEMINI_API_KEY)

intents = discord.Intents.default()
intents.message_content = True # Bật quyền đọc tin nhắn để chống trùng lặp
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print('====================================')
    print(f'Thành công! Bot {bot.user} đã sẵn sàng trên đám mây.')
    print('====================================')
    if not check_news.is_running():
        check_news.start()

@tasks.loop(minutes=30) 
async def check_news():
    channel = bot.get_channel(CHANNEL_ID)
    if not channel:
        print("Không tìm thấy kênh Discord! Vui lòng kiểm tra lại CHANNEL_ID")
        return

    for url in RSS_URLS:
        try:
            feed = feedparser.parse(url)
            if feed.entries:
                latest = feed.entries[0]
                
                # --- BỘ LỌC CHỐNG TRÙNG LẶP ---
                is_duplicate = False
                async for message in channel.history(limit=20):
                    # Kiểm tra xem link đã có trong tin nhắn hoặc Embed nào chưa
                    if latest.link in message.content:
                        is_duplicate = True
                        break 
                    if message.embeds:
                        for embed in message.embeds:
                            if embed.url == latest.link:
                                is_duplicate = True
                                break
                
                if not is_duplicate:
                    summary_text = latest.summary if 'summary' in latest else 'Không có tóm tắt.'
                    
                    # === DẠY AI NHÂN CÁCH VÀ CÁCH PHÂN LOẠI TIN ===
                    prompt = f"""Tin tức: '{latest.title}'. Tóm tắt: '{summary_text}'. 
                    Nhiệm vụ của bạn:
                    1. Đóng vai một chuyên gia thị trường sắc sảo, thích cà khịa hài hước và hay dùng tiếng lóng của dân đầu tư.
                    2. Viết bình luận khoảng 2-3 câu bằng tiếng Việt cho tin tức này.
                    3. ĐÁNH GIÁ QUAN TRỌNG: Nếu đây là tin tức cực kỳ chấn động (ví dụ: bắt bớ, phá sản, thị trường sập, chính sách thay đổi lớn), bắt buộc phải mở đầu câu trả lời bằng chữ [HOT]. Nếu là tin bình thường, mở đầu bằng chữ [THƯỜNG].
                    """
                    
                    try:
                        response = client.models.generate_content(
                            model='gemini-2.5-flash',
                            contents=prompt,
                        )
                        ai_comment = response.text
                    except Exception as e:
                        print(f"Lỗi AI: {e}")
                        ai_comment = "[THƯỜNG] AI đang đi cà phê rồi, anh em tự đọc link gốc nhé!"

                    # Lấy tên nguồn báo
                    try:
                        domain_name = url.split('/')[2] 
                    except:
                        domain_name = "Nguồn bên ngoài"
                    
                    # === XỬ LÝ KẾT QUẢ VÀ THIẾT KẾ GIAO DIỆN EMBED ===
                    embed_color = 0x2ecc71 # Mặc định: Màu xanh lá cây (Tin thường)
                    alert_msg = "" # Mặc định: Không tag ai
                    
                    if "[HOT]" in ai_comment.upper():
                        embed_color = 0xe74c3c # Chuyển sang màu Đỏ báo động
                        alert_msg = "@everyone 🚨 **CÓ BIẾN LỚN ANH EM ƠI!**"
                        ai_comment = ai_comment.replace("[HOT]", "").replace("[hot]", "").strip()
                    else:
                        ai_comment = ai_comment.replace("[THƯỜNG]", "").replace("[thường]", "").strip()

                    # Tạo khung Embed xịn xò
                    embed = discord.Embed(
                        title=latest.title, 
                        url=latest.link, 
                        description=f"🤖 **Góc nhìn chuyên gia:**\n{ai_comment}", 
                        color=embed_color
                    )
                    embed.set_author(name=f"Nguồn: {domain_name}")
                    embed.set_footer(text="Cập nhật tự động bởi Trợ lý AI")

                    hidden_link = f"|| {latest.link} ||" 
                    
                    # Gửi lên kênh Discord
                    await channel.send(content=f"{alert_msg}\n{hidden_link}", embed=embed)
                    print(f"Đã gửi bài báo mới: {latest.title}")
                    
        except Exception as e:
            print(f"Lỗi khi xử lý {url}: {e}")
            pass

# Bật trang web ảo lên trước khi chạy bot
keep_alive()

# Chạy bot
if DISCORD_TOKEN:
    bot.run(DISCORD_TOKEN)
else:
    print("LỖI: Chưa tìm thấy DISCORD_TOKEN trong ổ khóa của Render!")