import json
import os
import random
from urllib.parse import quote
import aiohttp
from aiohttp import web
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


async def fetch_memes_tw_page(session: aiohttp.ClientSession, page: int):
  target_url = f"https://memes.tw/wtf/api?page={page}"
  encoded_url = quote(target_url, safe="")

  proxies = [
      f"https://plain-river-46c8.cyrin244.workers.dev/?page={page}",
      f"https://api.allorigins.win/raw?url={encoded_url}",
      f"https://api.codetabs.com/v1/proxy?quest={encoded_url}",
      target_url,
  ]

  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
      ),
      "Accept": "application/json",
  }

  for proxy_url in proxies:
    try:
      async with session.get(proxy_url, headers=headers, timeout=12) as resp:
        if resp.status == 200:
          text = await resp.text()
          data = json.loads(text)
          if isinstance(data, list):
            return data
          elif isinstance(data, dict) and "data" in data:
            return data["data"]
    except Exception as e:
      print(f"跳板 {proxy_url[:45]} 失敗：{e}")
      continue
  return []


@bot.tree.command(
    name="meme", description="從梗圖倉庫隨機抽圖，或輸入關鍵字搜尋"
)
@app_commands.describe(keyword="輸入想搜尋的關鍵字（例如：貓咪、上班、工程師）")
async def meme(interaction: discord.Interaction, keyword: str = None):
  await interaction.response.defer()

  try:
    all_memes = []
    async with aiohttp.ClientSession() as session:
      for page in range(1, 4):
        page_data = await fetch_memes_tw_page(session, page)
        if page_data:
          all_memes.extend(page_data)

    if not all_memes:
      await interaction.followup.send(
          "目前所有中轉通道皆無法連線至梗圖倉庫（可能跳板暫時繁忙或被擋），請稍後再試。"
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
            f"梗圖倉庫近期貼文中找不到與「**{keyword}**」相關的梗圖，換個關鍵字試試看吧！"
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


if __name__ == "__main__":
  if not TOKEN:
    print("錯誤：找不到 DISCORD_TOKEN 環境變數，請檢查 Render 設定！")
  else:
    bot.run(TOKEN)
