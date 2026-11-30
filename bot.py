import os
import random
from aiohttp import web
from curl_cffi.requests import AsyncSession
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")


class MemeBot(commands.Bot):

  def __init__(self):
    intents = discord.Intents.default()
    super().__init__(command_prefix="!", intents=intents)

  async def setup_hook(self):
    await self.tree.sync()
    print(f"已同步斜線指令，登入身分：{self.user}")
    self.loop.create_task(start_web_server())


bot = MemeBot()


# --- 微型網頁伺服器（供 Render 健康檢查與 UptimeRobot 喚醒）---
async def handle_ping(request):
  return web.Response(text="MemeBot is alive!")


async def start_web_server():
  app = web.Application()
  app.router.add_get("/", handle_ping)
  runner = web.AppRunner(app)
  await runner.setup()
  port = int(os.getenv("PORT", 8080))
  site = web.TCPSite(runner, "0.0.0.0", port)
  await site.start()
  print(f"Web server started on port {port}")


# --- 梗圖斜線指令 ---
@bot.tree.command(
    name="meme", description="隨機發送一張梗圖，或輸入關鍵字搜尋特定梗圖"
)
@app_commands.describe(keyword="輸入想搜尋的關鍵字（例如：貓咪、上班、工程師）")
async def meme(interaction: discord.Interaction, keyword: str = None):
  await interaction.response.defer()
  api_url = "https://memes.tw/wtf/api"

  try:
    last_status = None
    all_memes = []

    # 使用 curl_cffi 模擬真實 Chrome 瀏覽器指紋繞過 Cloudflare
    async with AsyncSession(impersonate="chrome") as session:
      for page in range(1, 4):
        resp = await session.get(
            api_url,
            params={"page": page},
            headers={"Referer": "https://memes.tw/wtf"},
            timeout=15,
        )
        last_status = resp.status_code
        if resp.status_code == 200:
          data
