import discord
from discord.ext import commands
import yt_dlp as youtube_dl
import asyncio
import os

# === CONFIGURACIÓN ===
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise ValueError("Falta DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Cola de música
queue = asyncio.Queue()
voice_clients = {}

# === YTDL ===
ytdl_format_options = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0'
}

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

ytdl = youtube_dl.YoutubeDL(ytdl_format_options)

class YTDLSource(discord.PCMVolumeTransformer):
    def __init__(self, source, *, data, volume=0.5):
        super().__init__(source, volume)
        self.data = data
        self.title = data.get('title')
        self.url = data.get('url')

    @classmethod
    async def from_url(cls, url, *, loop=None):
        loop = loop or asyncio.get_event_loop()
        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url, download=False))
        if 'entries' in data:
            data = data['entries'][0]
        filename = data['url']
        return cls(discord.FFmpegPCMAudio(filename, **ffmpeg_options), data=data)

# === COMANDOS DE MÚSICA ===
@bot.command()
async def play(ctx, *, url):
    if not ctx.author.voice:
        await ctx.send("¡Entra a un canal de voz!")
        return

    channel = ctx.author.voice.channel
    if ctx.guild.id not in voice_clients:
        voice_clients[ctx.guild.id] = await channel.connect()

    async with ctx.typing():
        player = await YTDLSource.from_url(url, loop=bot.loop)
        await queue.put(player)
        await ctx.send(f"**Zagara:** Añadido: `{player.title}`")

    if not voice_clients[ctx.guild.id].is_playing():
        await play_next(ctx.guild.id)

async def play_next(guild_id):
    if queue.empty():
        return
    player = await queue.get()
    vc = voice_clients[guild_id]
    vc.play(player, after=lambda e: bot.loop.create_task(play_next(guild_id)))
    # No enviamos mensaje aquí para evitar spam

@bot.command()
async def pause(ctx):
    if ctx.guild.id in voice_clients and voice_clients[ctx.guild.id].is_playing():
        voice_clients[ctx.guild.id].pause()
        await ctx.send("**Zagara:** Pausado.")

@bot.command()
async def resume(ctx):
    if ctx.guild.id in voice_clients and voice_clients[ctx.guild.id].is_paused():
        voice_clients[ctx.guild.id].resume()
        await ctx.send("**Zagara:** Reanudado.")

@bot.command()
async def stop(ctx):
    if ctx.guild.id in voice_clients:
        queue.queue.clear()
        voice_clients[ctx.guild.id].stop()
        await ctx.send("**Zagara:** Detenido.")

@bot.command()
async def skip(ctx):
    if ctx.guild.id in voice_clients and voice_clients[ctx.guild.id].is_playing():
        voice_clients[ctx.guild.id].stop()
        await ctx.send("**Zagara:** Saltado.")

@bot.command()
async def leave(ctx):
    if ctx.guild.id in voice_clients:
        await voice_clients[ctx.guild.id].disconnect()
        del voice_clients[ctx.guild.id]
        queue.queue.clear()
        await ctx.send("**Zagara:** Abandono el nido.")

# === COMANDOS ZERG (TEXT-ONLY) ===
@bot.command()
async def say(ctx, *, texto):
    await ctx.send(f"**Zagara dice:** {texto}")

# === INICIO ===
@bot.event
async def on_ready():
    print(f"Zagara Music encendido: {bot.user}")

bot.run(TOKEN)