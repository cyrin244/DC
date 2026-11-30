import asyncio
import os
import random
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands
from duckduckgo_search import DDGS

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


# 同步搜尋函式（放到背景執行緒執行，避免卡住 Discord 機器人）
def search_chinese_memes(query: str, max_results: int = 30):
  with DDGS() as ddgs:
    results = list(
        ddgs.images(
            keywords=query,
            region="tw-tzh",  # 鎖定繁體中文地區結果（台灣/香港梗圖最齊）
            safesearch="moderate",
            max_results=max_results,
        )
    )
    return results


@bot.tree.command(
    name="meme", description="隨機發送一張繁體中文梗圖，或輸入關鍵字搜尋"
)
@app_commands.describe(keyword="輸入想搜尋的中文關鍵字（例如：貓咪、返工、上班、崩潰）")
async def meme(interaction: discord.Interaction, keyword: str = None):
  await interaction.response.defer()

  try:
    if keyword:
      # 有輸入關鍵字：自動組合「關鍵字 + 梗圖」，精準搵出中文迷因
      search_query = f"{keyword.strip()} 梗圖"
    else:
      # 無輸入關鍵字：從熱門中文迷因主題隨機抽一個去搜
      random_topics = [
          "每日 梗圖",
          "好笑 梗圖",
          "迷因 梗圖",
          "貓咪 梗圖",
          "上班 梗圖",
          "地獄 梗圖",
      ]
      search_query = random.choice(random_topics)

    # 透過 asyncio.to_thread 執行搜尋
    results = await asyncio.to_thread(search_chinese_memes, search_query, 30)

    # 過濾掉無效連結或無法在 Discord 顯示的圖片網址
    valid_results = [
        r
        for r in results
        if r.get("image")
        and r["image"].startswith("http")
        and not r["image"].endswith(".svg")
    ]

    if not valid_results:
      await interaction.followup.send(
          f"搵唔到與「**{keyword}**」相關嘅中文梗圖，試下換個簡短啲嘅關鍵字！"
      )
      return

    chosen = random.choice(valid_results)
    title = chosen.get("title") or f"{keyword or '隨機'}梗圖"
    image_url = chosen.get("image")
    source_url = chosen.get("url") or "https://memes.tw"
    source_name = chosen.get("source") or "網路梗圖"

    embed = discord.Embed(
        title=title[:256], url=source_url, color=discord.Color.orange()
    )
    embed.set_image(url=image_url)

    footer_text = f"來源：{source_name}"
    if keyword:
      footer_text = f"搜尋關鍵字：{keyword} | " + footer_text
    embed.set_footer(text=footer_text)

    await interaction.followup.send(embed=embed)

  except Exception as e:
    await interaction.followup.send(f"搜尋時發生錯誤：`{e}`")


bot.run(TOKEN)
