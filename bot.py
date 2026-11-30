import os
import random
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

# 直接填入你的 Discord Bot Token（只存在你部手機本地，唔好上傳去公開 GitHub）
TOKEN = "填入你的_DISCORD_BOT_TOKEN"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like"
        " Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://memes.tw/wtf",
}


class MemeBot(commands.Bot):

  def __init__(self):
    intents = discord.Intents.default()
    super().__init__(command_prefix="!", intents=intents)

  async def setup_hook(self):
    await self.tree.sync()
    print(f"已同步斜線指令，登入身分：{self.user}")


bot = MemeBot()


@bot.tree.command(
    name="meme", description="從梗圖倉庫隨機抽圖，或輸入關鍵字搜尋"
)
@app_commands.describe(keyword="輸入想搜尋的關鍵字（例如：貓咪、上班、工程師）")
async def meme(interaction: discord.Interaction, keyword: str = None):
  await interaction.response.defer()
  api_url = "https://memes.tw/wtf/api"

  try:
    all_memes = []
    async with aiohttp.ClientSession(headers=HEADERS) as session:
      for page in range(1, 5):
        async with session.get(
            api_url, params={"page": page}, timeout=15
        ) as resp:
          if resp.status == 200:
            data = await resp.json(content_type=None)
            if isinstance(data, list):
              all_memes.extend(data)
            elif isinstance(data, dict) and "data" in data:
              all_memes.extend(data["data"])

    if not all_memes:
      await interaction.followup.send(
          "目前無法從梗圖倉庫取得資料，請檢查手機網絡連線。"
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
