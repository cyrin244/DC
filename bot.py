import os
import random
import aiohttp
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands

TOKEN = os.getenv("DISCORD_TOKEN")

# Imgur 官方公開網頁版共用的匿名 Client-ID，穩定且不擋雲端 IP
IMGUR_HEADERS = {
    "Authorization": "Client-ID 546c25a59c58ad7",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}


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
@app_commands.describe(keyword="輸入想搜尋的關鍵字（支援中文，例如：貓咪、上班、迷因）")
async def meme(interaction: discord.Interaction, keyword: str = None):
  await interaction.response.defer()

  try:
    async with aiohttp.ClientSession(headers=IMGUR_HEADERS) as session:
      if keyword:
        # 搜尋模式：自動加上「梗圖」或直接搜尋關鍵字，提高中文迷因命中率
        url = "https://api.imgur.com/3/gallery/search/viral/all/0"
        params = {"q": keyword.strip()}
      else:
        # 隨機模式：抓取熱門迷因標籤（memes）
        url = "https://api.imgur.com/3/gallery/t/memes/viral/week/0"
        params = {}

      async with session.get(url, params=params, timeout=15) as resp:
        if resp.status != 200:
          await interaction.followup.send(
              f"目前無法取得圖片資料（HTTP 狀態碼：`{resp.status}`），請稍後再試。"
          )
          return

        payload = await resp.json()
        items = payload.get("data", [])
        if isinstance(items, dict):
          items = items.get("items", [])

        # 篩選出非 18 禁且包含有效圖片（jpg/png/gif）的貼文
        valid_memes = []
        for item in items:
          if item.get("nsfw"):
            continue
          # 若為相簿（album），取第一張圖；若為單圖，直接取 link
          if item.get("is_album") and item.get("images"):
            img = item["images"][0]
            img_link = img.get("link", "")
            img_type = img.get("type", "")
          else:
            img_link = item.get("link", "")
            img_type = item.get("type", "")

          if img_type.startswith("image/") and img_link.endswith(
              (".jpg", ".jpeg", ".png", ".gif")
          ):
            valid_memes.append({
                "title": item.get("title") or "無標題梗圖",
                "image_url": img_link,
                "page_url": item.get("link", "https://imgur.com"),
                "author": item.get("account_url") or "匿名用戶",
            })

    if not valid_memes:
      msg = (
          f"找不到與「**{keyword}**」相關的梗圖，試試看加個「梗圖」或換個字詞（例如：`{keyword} 梗圖`）！"
          if keyword
          else "暫時抽不到圖片，請再試一次！"
      )
      await interaction.followup.send(msg)
      return

    chosen = random.choice(valid_memes)

    embed = discord.Embed(
        title=chosen["title"][:256],
        url=chosen["page_url"],
        color=discord.Color.orange(),
    )
    embed.set_image(url=chosen["image_url"])

    footer_text = f"作者：{chosen['author']} | 來源：Imgur"
    if keyword:
      footer_text = f"搜尋關鍵字：{keyword} | " + footer_text
    embed.set_footer(text=footer_text)

    await interaction.followup.send(embed=embed)

  except Exception as e:
    await interaction.followup.send(f"發生錯誤：`{e}`")


bot.run(TOKEN)
