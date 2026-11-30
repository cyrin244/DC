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
          data = resp.json()
          if isinstance(data, list):
            all_memes.extend(data)
          elif isinstance(data, dict) and "data" in data:
            all_memes.extend(data["data"])
        else:
          print(f"API 請求失敗，Page {page} 狀態碼：{resp.status_code}")

    if not all_memes:
      await interaction.followup.send(
          f"目前無法從梗圖倉庫取得資料（HTTP 狀態碼：`{last_status}`），請稍後再試。"
      )
      return

    if keyword:
      kw = keyword.strip().lower()
      filtered_memes = [
          m
          for m in all_memes
          if kw in str(m.get("title", "")).lower()
          or kw in str(m.get("hashtag", "")).lower()
      ]
      if not filtered_memes:
        await interaction.followup.send(
            f"找不到與「**{keyword}**」相關的近期梗圖，換個關鍵字試試看吧！"
        )
        return
      chosen = random.choice(filtered_memes)
    else:
      chosen = random.choice(all_memes)

    title = chosen.get("title") or "無標題梗圖"
    image_url = chosen.get("src")
    page_url = chosen.get("url", "https://memes.tw")
    author = chosen.get("author", {}).get("name", "匿名創作者")

    embed = discord.Embed(
        title=title, url=page_url, color=discord.Color.orange()
    )
    if image_url:
      embed.set_image(url=image_url)

    footer_text = f"作者：{author} | 來源：梗圖倉庫"
    if keyword:
      footer_text = f"搜尋關鍵字：{keyword} | " + footer_text
    embed.set_footer(text=footer_text)

    await interaction.followup.send(embed=embed)

  except Exception as e:
    await interaction.followup.send(f"發生錯誤：`{e}`")


bot.run(TOKEN)
