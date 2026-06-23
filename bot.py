import discord
from discord.ext import commands
import yt_dlp as youtube_dl
import asyncio
import os
from dotenv import load_dotenv

# تحميل المتغيرات من ملف .env
load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

# إعدادات yt-dlp لتشغيل الصوت فقط
ytdl_format_options = {
    'format': 'bestaudio/best',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
}

ffmpeg_options = {
    'options': '-vn',
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5'
}

ytdl = youtube_dl.YoutubeDL(ytdl_format_options)

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')

    @classmethod
    async def from_url(cls, url, *, loop=None, stream=False):
        loop = loop or asyncio.get_event_loop()
        
        def extract_info():
            return ytdl.extract_info(url, download=not stream)
        
        data = await loop.run_in_executor(None, extract_info)
        
        if 'entries' in data:
            data = data['entries'][0]

        filename = data['url'] if stream else ytdl.prepare_filename(data)
        return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=data)

# إعداد البوت
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# متغير لتخزين حالة البوت
is_playing = False

@bot.event
async def on_ready():
    print(f'✅ البوت {bot.user} جاهز ويعمل!')
    print(f'📌 البوت لن يغادر القناة الصوتية تلقائياً')
    print(f'📌 استخدم !leave لإخراجه من القناة')

@bot.command()
async def play(ctx, *, query):
    """تشغيل مقطع صوتي من يوتيوب"""
    global is_playing
    
    if not ctx.author.voice:
        await ctx.send("⚠️ يجب أن تكون في قناة صوتية أولاً!")
        return
    
    channel = ctx.author.voice.channel
    voice_client = ctx.voice_client
    
    if voice_client is None:
        voice_client = await channel.connect()
        await ctx.send(f"🔊 دخلت القناة الصوتية **{channel.name}**")
    elif voice_client.channel != channel:
        await voice_client.move_to(channel)
        await ctx.send(f"🔊 انتقلت إلى **{channel.name}**")

    await ctx.send(f"🔍 جاري البحث عن: {query}")
    
    try:
        async with ctx.typing():
            player = await YTDLSource.from_url(query, loop=bot.loop, stream=True)
            
            def after_playing(error):
                global is_playing
                if error:
                    print(f'❌ خطأ في التشغيل: {error}')
                is_playing = False
                print('🎵 انتهت الأغنية، البوت لا يزال في القناة')
            
            voice_client.play(player, after=after_playing)
            is_playing = True
            await ctx.send(f"🎵 الآن يشغل: **{player.title}**")
            
    except Exception as e:
        await ctx.send(f"❌ حدث خطأ: {str(e)}")

@bot.command()
async def stop(ctx):
    """إيقاف التشغيل (البوت يبقى في القناة)"""
    voice_client = ctx.voice_client
    if voice_client and voice_client.is_playing():
        voice_client.stop()
        global is_playing
        is_playing = False
        await ctx.send("⏹️ تم إيقاف التشغيل (البوت لا يزال في القناة)")
    else:
        await ctx.send("❌ لا يوجد مقطع قيد التشغيل")

@bot.command()
async def leave(ctx):
    """أمر يدوي لإخراج البوت من القناة الصوتية"""
    voice_client = ctx.voice_client
    if voice_client:
        await voice_client.disconnect()
        global is_playing
        is_playing = False
        await ctx.send("👋 تم إخراج البوت من القناة الصوتية")
    else:
        await ctx.send("❌ البوت ليس في قناة صوتية")

@bot.command()
async def pause(ctx):
    """إيقاف التشغيل مؤقتاً"""
    voice_client = ctx.voice_client
    if voice_client and voice_client.is_playing():
        voice_client.pause()
        await ctx.send("⏸️ تم الإيقاف المؤقت")
    else:
        await ctx.send("❌ لا يوجد مقطع قيد التشغيل")

@bot.command()
async def resume(ctx):
    """استئناف التشغيل"""
    voice_client = ctx.voice_client
    if voice_client and voice_client.is_paused():
        voice_client.resume()
        await ctx.send("▶️ تم استئناف التشغيل")
    else:
        await ctx.send("❌ لا يوجد مقطع متوقف مؤقتاً")

@bot.command()
async def skip(ctx):
    """تخطي المقطع الحالي"""
    voice_client = ctx.voice_client
    if voice_client and voice_client.is_playing():
        voice_client.stop()
        global is_playing
        is_playing = False
        await ctx.send("⏭️ تم تخطي المقطع (البوت يبقى في القناة)")
    else:
        await ctx.send("❌ لا يوجد مقطع قيد التشغيل")

@bot.command()
async def status(ctx):
    """عرض حالة البوت"""
    voice_client = ctx.voice_client
    if voice_client and voice_client.is_connected():
        channel = voice_client.channel
        members = [m.name for m in channel.members]
        status_text = "▶️ يشغل" if is_playing else "⏸️ في انتظار الأوامر"
        await ctx.send(f"📊 **حالة البوت:**\n"
                      f"• القناة: **{channel.name}**\n"
                      f"• الحالة: {status_text}\n"
                      f"• الأعضاء في القناة: {', '.join(members)}")
    else:
        await ctx.send("📊 البوت غير متصل بأي قناة صوتية")

@bot.command()
async def helpme(ctx):
    """عرض الأوامر المتاحة"""
    embed = discord.Embed(
        title="🎵 بوت الموسيقى - الأوامر",
        description="البوت يبقى في القناة الصوتية حتى تأمره بالخروج!",
        color=discord.Color.blue()
    )
    embed.add_field(name="!play <اسم أو رابط>", value="تشغيل مقطع صوتي", inline=False)
    embed.add_field(name="!stop", value="إيقاف التشغيل (البوت يبقى في القناة)", inline=False)
    embed.add_field(name="!pause", value="إيقاف التشغيل مؤقتاً", inline=False)
    embed.add_field(name="!resume", value="استئناف التشغيل", inline=False)
    embed.add_field(name="!skip", value="تخطي المقطع الحالي", inline=False)
    embed.add_field(name="!leave", value="⚠️ إخراج البوت من القناة الصوتية (يدوياً)", inline=False)
    embed.add_field(name="!status", value="عرض حالة البوت والقناة", inline=False)
    embed.set_footer(text="البوت لن يغادر تلقائياً، استخدم !leave لإخراجه")
    await ctx.send(embed=embed)

# تشغيل البوت
bot.run(TOKEN)
