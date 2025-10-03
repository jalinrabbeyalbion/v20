"""
Albion price bot - v10 with enhanced /regear-pay, autocomplete, and CTA filtering
"""

import asyncio
import difflib
import json
import os
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from io import BytesIO

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont

# ---------------- CONFIGURAÇÕES ----------------
TOKEN = os.getenv("DISCORD_BOT_TOKEN")
CITIES = ["Bridgewatch", "Thetford", "Lymhurst", "Fort Sterling", "Martlock", "Brecilien"]
ITEMS_JSON_URL = (
    "https://raw.githubusercontent.com/ao-data/ao-bin-dumps/refs/heads/master/formatted/items.json"
)

# ---------------- VARIÁVEIS GLOBAIS ----------------
items_data = None
executor = ThreadPoolExecutor()
CURRENT_LANGUAGE = "EN-US"
log_money_channel_id = None

# Role selection system constants - Updated to game-specific roles
# IMPORTANT: Role names MUST match exactly with the roles created in the server
ROLE_EMOJI_MAPPING = {
    "⚔️": "⚔️ DPS",
    "💚": "💚 Healer",
    "🔵": "🔵 Tank",
    "🟡": "🟡 Support",
    "🐴": "🐴 BM",
    "💣": "💣 Bomb",
}
role_selection_message_id = None
role_selection_channel_id = None

# Role selection data persistence
ROLE_SELECTION_DATA_FILE = "role_selection_data.json"


def load_role_selection_data():
    """
    Load role selection message and channel IDs from JSON file.
    Handles FileNotFoundError gracefully for first run.
    """
    global role_selection_message_id, role_selection_channel_id

    try:
        with open(ROLE_SELECTION_DATA_FILE, encoding="utf-8") as f:
            data = json.load(f)
            role_selection_message_id = data.get("message_id")
            role_selection_channel_id = data.get("channel_id")

            if role_selection_message_id and role_selection_channel_id:
                print(
                    f"✅ Role selection data loaded: message_id={role_selection_message_id}, channel_id={role_selection_channel_id}"
                )
            else:
                print("⚠️  Role selection data file exists but is incomplete")

    except FileNotFoundError:
        print("ℹ️  No role selection data found - run /setup-roles to create")
    except json.JSONDecodeError as e:
        print(f"❌ Error decoding role selection data JSON: {e}")
    except Exception as e:
        print(f"❌ Error loading role selection data: {e}")


def save_role_selection_data(message_id: int, channel_id: int):
    """
    Save role selection message and channel IDs to JSON file.
    """
    try:
        data = {"message_id": message_id, "channel_id": channel_id}

        with open(ROLE_SELECTION_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

        print(f"✅ Role selection data saved: message_id={message_id}, channel_id={channel_id}")

    except Exception as e:
        print(f"❌ Error saving role selection data: {e}")


# Cache for autocomplete - language-specific normalized item names
items_autocomplete_cache = {}


# ---------------- TRADUÇÕES (CARREGADAS DO JSON) ----------------
def load_translations():
    # Path is relative to project root (one level up from src/)
    file_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "bot-language", "translations.json"
    )
    with open(file_path, encoding="utf-8") as f:
        return json.load(f)


TRANSLATIONS = load_translations()


# ---------------- FONT LOADING ----------------
def get_font_for_language(lang_code: str, size: int = 20):
    # Fonts are in assets/fonts/ (two levels up from src/ then into assets/fonts/)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fonts_dir = os.path.join(project_root, "assets", "fonts")
    font_map = {
        "JA": "NotoSansJP-VariableFont_wght.ttf",
        "KO": "NotoSansKR-VariableFont_wght.ttf",
        "ZH": "NotoSansSC-VariableFont_wght.ttf",
        "AR": "NotoSansArabic-VariableFont_wdth,wght.ttf",
    }
    if lang_code.startswith("ZH-TW") or lang_code.startswith("ZH_HK"):
        candidate = os.path.join(fonts_dir, "NotoSansTC-VariableFont_wght.ttf")
        if os.path.exists(candidate):
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    for prefix, fname in font_map.items():
        if lang_code.startswith(prefix):
            candidate = os.path.join(fonts_dir, fname)
            if os.path.exists(candidate):
                try:
                    return ImageFont.truetype(candidate, size)
                except Exception:
                    break
    fallback = os.path.join(fonts_dir, "NotoSans-Italic-VariableFont_wdth,wght.ttf")
    try:
        return ImageFont.truetype(fallback, size)
    except Exception:
        return ImageFont.load_default()


# ---------------- FUNÇÕES AUXILIARES ----------------
def T(key, **kwargs):
    """
    Função de tradução: retorna o texto traduzido no idioma atual.

    Args:
        key: Chave da tradução no arquivo translations.json
        **kwargs: Parâmetros para formatação do texto

    Returns:
        Texto traduzido e formatado no idioma atual
    """
    lang_map = TRANSLATIONS.get(CURRENT_LANGUAGE, TRANSLATIONS.get("EN-US", {}))
    val = lang_map.get(key, TRANSLATIONS.get("EN-US", {}).get(key, key))
    if isinstance(val, str):
        try:
            return val.format(**kwargs)
        except Exception:
            return val
    return val


def get_headers_translation():
    return T("headers")


def get_quality_translation(quality_number: int):
    qualities = TRANSLATIONS.get(CURRENT_LANGUAGE, TRANSLATIONS["EN-US"]).get("qualities", {})
    return qualities.get(str(int(quality_number)), str(quality_number))


def get_quality_choices():
    qualities = TRANSLATIONS.get(CURRENT_LANGUAGE, TRANSLATIONS["EN-US"]).get("qualities", {})
    return [
        app_commands.Choice(name=name, value=str(num))
        for num, name in qualities.items()
        if int(num) > 1  # exclui Normal (1)
    ]


def format_price(value):
    return f"{int(round(value)):,}".replace(",", ".")


def normalize_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    return unicodedata.normalize("NFKC", text).casefold().strip()


def generate_equivalent_ids(base_id: str):
    """
    Gera IDs equivalentes baseados no poder total (tier + encantamento).
    Exemplo: T4.1 e T5.0 têm o mesmo poder total (5), então são equivalentes.

    Args:
        base_id: ID do item no formato "T4_ITEM@1"

    Returns:
        Lista de IDs equivalentes com mesmo poder total
    """
    if "@" not in base_id:
        base_id += "@0"
    id_main, enchant_str = base_id.split("@")
    tier_str, *rest = id_main.split("_")
    if not tier_str.startswith("T"):
        return [base_id]
    try:
        tier = int(tier_str[1])
        enchant = int(enchant_str)
    except (ValueError, IndexError):
        return [base_id]
    equivalents = []
    total_power = tier + enchant
    for t in range(4, 9):
        e = total_power - t
        if 0 <= e <= 4:
            new_id = f"T{t}_{'_'.join(rest)}@{e}"
            equivalents.append(new_id)
    return equivalents


# ---------------- HTTP / API ----------------
async def fetch_price(session, url, params, item_id):
    result = []
    try:
        async with session.get(url, params=params, timeout=10) as response:
            data = await response.json()
            if data:
                for entry in data:
                    city = entry.get("city")
                    sell_price = entry.get("sell_price_min")
                    quality = entry.get("quality")
                    if sell_price and sell_price > 0 and quality:
                        qnum = int(quality)
                        if qnum == 1:  # ignora Normal
                            continue
                        qname = get_quality_translation(qnum)
                        result.append((city, qname, sell_price, item_id, qnum))
    except Exception as e:
        print(f"❌ Error fetching {item_id}: {e}")
    return result


async def get_sell_orders(item_ids, forced_quality=None, lang="EN-US"):
    results = []
    if isinstance(item_ids, str):
        item_ids = [item_ids]
    async with aiohttp.ClientSession() as session:
        tasks = []
        for item_id in item_ids:
            url = f"https://www.albion-online-data.com/api/v2/stats/prices/{item_id}.json"
            if forced_quality:
                qualities = [str(forced_quality)]
            else:
                qualities = [str(q) for q in range(2, 6)]  # somente qualidades > 1
            params = {
                "locations": ",".join(CITIES),
                "qualities": ",".join(qualities),
                "time-scale": 24,
            }
            tasks.append(fetch_price(session, url, params, item_id))
        responses = await asyncio.gather(*tasks)
        for res in responses:
            results.extend(res)
    return results


# ---------------- ICON FETCH ----------------
async def fetch_icon(session, used_id, quality_number):
    url = f"https://render.albiononline.com/v1/item/{used_id}.png?count=1&quality={quality_number}"
    max_retries = 3
    for attempt in range(max_retries):
        try:
            async with session.get(url, timeout=10) as response:
                if response.status == 200:
                    content = await response.read()
                    icon = Image.open(BytesIO(content)).convert("RGBA").resize((60, 60))
                    return icon
                else:
                    print(
                        f"⚠️  Attempt {attempt + 1}/{max_retries} failed for {used_id} - Status: {response.status}"
                    )
        except Exception as e:
            print(f"⚠️  Attempt {attempt + 1}/{max_retries} failed for {used_id} - Error: {e}")

        if attempt < max_retries - 1:
            await asyncio.sleep(0.5)

    print(f"❌ Failed to fetch icon for {used_id} after {max_retries} attempts")
    return None


# ---------------- CARREGAMENTO DE DADOS DE ITENS ----------------
async def load_items():
    """
    Carrega a base de dados de itens do Albion Online do repositório oficial.
    Baixa o arquivo items.json com todos os itens e suas traduções.
    """
    global items_data, items_autocomplete_cache
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(ITEMS_JSON_URL, timeout=20) as r:
                text = await r.text()
                items_data = json.loads(text)
        print(T("download_success"))

        # Build autocomplete cache for each language
        build_autocomplete_cache()
    except Exception as e:
        print(f"{T('download_fail')} {e}")
        raise


def build_autocomplete_cache():
    """Build language-specific autocomplete cache with normalized names"""
    global items_autocomplete_cache
    items_autocomplete_cache = {}

    if not items_data:
        return

    # Supported languages
    languages = ["EN-US", "PT-BR", "ES-ES", "DE-DE", "FR-FR", "RU-RU", "ZH-CN", "JA-JP", "KO-KR"]

    for lang in languages:
        items_autocomplete_cache[lang] = []

        for item in items_data:
            localized = item.get("LocalizedNames") or item.get("LocalizedName") or {}
            if not isinstance(localized, dict):
                continue

            item_name = localized.get(lang) or localized.get("EN-US")
            if not item_name:
                continue

            # Get base ID
            base_id = None
            if "ID" in item and isinstance(item["ID"], str) and item["ID"].startswith("T"):
                base_id = item["ID"]
            else:
                for _k, v in item.items():
                    if isinstance(v, str) and v.startswith("T"):
                        base_id = v
                        break

            if base_id:
                items_autocomplete_cache[lang].append(
                    {"name": item_name, "normalized": normalize_text(item_name), "base_id": base_id}
                )

    print(f"✅ Autocomplete cache built for {len(languages)} languages")


def get_item_name_by_id(item_id: str, lang: str = "EN-US") -> str:
    base = item_id.split("@")[0]
    if not items_data:
        return base
    for item in items_data:
        found = False
        for _k, v in item.items():
            if isinstance(v, str) and v.startswith("T") and v.split("@")[0] == base:
                found = True
                break
        if not found:
            continue
        localized = item.get("LocalizedNames") or item.get("LocalizedName") or {}
        if isinstance(localized, dict):
            return (
                localized.get(lang)
                or localized.get("EN-US")
                or next(iter(localized.values()), base)
            )
    return base


# ---------------- PROCESSAMENTO DE INPUT DO USUÁRIO COM SUGESTÕES ----------------
def parse_user_input(user_input: str):
    """
    Processa o input do usuário e converte em ID de item do Albion.
    Suporta formatos como: "sword", "sword 5.1", "iron ore 10"

    Args:
        user_input: Texto digitado pelo usuário

    Returns:
        (item_id, lang_code, quantidade) ou (None, None, qtd) se não encontrado
    """
    try:
        parts = user_input.strip().split()
        if not parts:
            return None, None, 1
        qtd = 1
        if parts[-1].isdigit():
            qtd = int(parts[-1])
            parts = parts[:-1]
        tier = 4
        enchant = 0
        if parts and "." in parts[-1]:
            try:
                t_s, e_s = parts[-1].split(".")
                tier = int(t_s)
                enchant = int(e_s)
                parts = parts[:-1]
            except (ValueError, AttributeError):
                tier = 4
                enchant = 0
        name_input = normalize_text(" ".join(parts))
        if not name_input:
            return None, None, qtd
        all_names = []
        for item in items_data:
            localized = item.get("LocalizedNames") or item.get("LocalizedName") or {}
            if not isinstance(localized, dict):
                continue
            for lang_code, name in localized.items():
                if not name:
                    continue
                all_names.append((normalize_text(name), lang_code, item))
        close_matches = difflib.get_close_matches(
            name_input, [n for n, _, _ in all_names], n=6, cutoff=0.6
        )
        if not close_matches:
            return None, None, qtd
        for match_name in close_matches:
            for norm_name, lang_code, item in all_names:
                if norm_name == match_name:
                    base_id = None
                    if "ID" in item and isinstance(item["ID"], str) and item["ID"].startswith("T"):
                        base_id = item["ID"]
                    else:
                        for _k, v in item.items():
                            if isinstance(v, str) and v.startswith("T"):
                                base_id = v
                                break
                    if not base_id:
                        continue
                    id_parts = base_id.split("_")
                    id_parts[0] = f"T{tier}"
                    final_id = "_".join(id_parts) + f"@{enchant}"
                    return final_id, lang_code, qtd
        return None, None, qtd
    except Exception:
        return None, None, 1


def get_item_suggestions(user_input: str, lang: str = "EN-US", max_suggestions: int = 5):
    """
    Retorna sugestões de itens baseado em fuzzy matching para um input do usuário.

    Args:
        user_input: Texto digitado pelo usuário
        lang: Código do idioma para buscar
        max_suggestions: Número máximo de sugestões

    Returns:
        Lista de nomes de itens sugeridos
    """
    normalized_input = normalize_text(user_input)
    if not normalized_input or lang not in items_autocomplete_cache:
        return []

    cache = items_autocomplete_cache[lang]
    normalized_names = [item["normalized"] for item in cache]

    matches = difflib.get_close_matches(
        normalized_input, normalized_names, n=max_suggestions, cutoff=0.4
    )

    suggestions = []
    for match in matches:
        for item in cache:
            if item["normalized"] == match:
                suggestions.append(item["name"])
                break

    return suggestions


# ---------------- AUTOCOMPLETE PARA ITENS ----------------
async def item_autocomplete(interaction: discord.Interaction, current: str):
    """
    Autocomplete para nomes de itens baseado no idioma atual.
    Usa fuzzy matching para sugerir itens mesmo com digitação parcial/incorreta.
    """
    if not current or len(current) < 2:
        # Retorna itens populares quando não há input
        popular_items = []
        lang_cache = items_autocomplete_cache.get(CURRENT_LANGUAGE, [])
        for item in lang_cache[:25]:
            popular_items.append(
                app_commands.Choice(name=item["name"][:100], value=item["name"][:100])
            )
        return popular_items

    normalized_current = normalize_text(current)
    lang_cache = items_autocomplete_cache.get(CURRENT_LANGUAGE, [])

    # Fuzzy matching com cutoff mais baixo para autocomplete
    normalized_names = [item["normalized"] for item in lang_cache]
    matches = difflib.get_close_matches(normalized_current, normalized_names, n=25, cutoff=0.3)

    choices = []
    for match in matches:
        for item in lang_cache:
            if item["normalized"] == match:
                choices.append(
                    app_commands.Choice(name=item["name"][:100], value=item["name"][:100])
                )
                break
        if len(choices) >= 25:
            break

    return choices


# ---------------- GERAÇÃO DE IMAGENS ----------------
def create_price_image_with_icons_sync(results, total_sum, lang="EN-US"):
    """
    Cria imagem PNG com tabela de preços e ícones dos itens.
    Renderiza texto em múltiplos idiomas usando fontes apropriadas.

    Args:
        results: Lista de tuplas com dados dos itens
        total_sum: Soma total dos preços
        lang: Código do idioma (ex: "PT-BR", "EN-US")

    Returns:
        Objeto Image (PIL) com a tabela renderizada
    """
    font = get_font_for_language(lang, 20)
    line_height = 70
    rows = max(1, len(results))
    width = 1200
    height = 120 + line_height * rows
    img = Image.new("RGB", (width, height), color=(30, 30, 30))
    draw = ImageDraw.Draw(img)
    x_icon, x_name, x_tier, x_quality, x_city, x_qtd, x_price, x_total = (
        10,
        80,
        450,
        550,
        700,
        850,
        950,
        1080,
    )
    headers = TRANSLATIONS.get(lang, TRANSLATIONS["EN-US"]).get("headers", [])
    y = 10
    draw.text((x_icon, y), headers[0], fill="white", font=font)
    draw.text((x_tier, y), headers[1], fill="white", font=font)
    draw.text((x_quality, y), headers[2], fill="white", font=font)
    draw.text((x_city, y), headers[3], fill="white", font=font)
    draw.text((x_qtd, y), headers[4], fill="white", font=font)
    draw.text((x_price, y), headers[5], fill="white", font=font)
    draw.text((x_total, y), headers[6], fill="white", font=font)
    y += 50
    for tier_enchant, name, quality, city, price, _used_id, _quality_number, qtd, icon in results:
        if icon:
            try:
                img.paste(icon, (x_icon, y), icon)
            except Exception:
                img.paste(icon.convert("RGBA"), (x_icon, y))
        draw.text((x_name, y + 15), str(name), fill="white", font=font)
        draw.text((x_tier, y + 15), str(tier_enchant), fill="white", font=font)
        draw.text((x_quality, y + 15), str(quality), fill="white", font=font)
        draw.text((x_city, y + 15), str(city), fill="white", font=font)
        draw.text((x_qtd, y + 15), str(qtd), fill="white", font=font)
        draw.text((x_price, y + 15), format_price(price), fill="white", font=font)
        draw.text((x_total, y + 15), format_price(price * qtd), fill="white", font=font)
        y += line_height
    footer_label = headers[6].upper()
    draw.text((x_total - 120, y + 10), footer_label, fill="white", font=font)
    draw.text((x_total, y + 10), format_price(total_sum), fill="white", font=font)
    return img


# ---------------- DISCORD BOT ----------------
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

LANG_OPTIONS = [
    ("EN-US", "🇺🇸 English"),
    ("PT-BR", "🇧🇷 Português"),
    ("ES-ES", "🇪🇸 Español"),
    ("DE-DE", "🇩🇪 Deutsch"),
    ("FR-FR", "🇫🇷 Français"),
    ("RU-RU", "🇷🇺 Русский"),
    ("ZH-CN", "🇨🇳 中文"),
    ("JA-JP", "🇯🇵 日本語"),
    ("KO-KR", "🇰🇷 한국어"),
]


class LanguageSelect(discord.ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=label, value=code) for code, label in LANG_OPTIONS]
        super().__init__(
            placeholder="Select a language...", min_values=1, max_values=1, options=options
        )

    async def callback(self, interaction: discord.Interaction):
        global CURRENT_LANGUAGE
        selected = self.values[0]
        CURRENT_LANGUAGE = selected
        display = dict(LANG_OPTIONS).get(selected, selected)
        await interaction.response.send_message(T("language_changed", lang=display), ephemeral=True)


class LanguageView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(LanguageSelect())


# ---------------- BUTTON-BASED ROLE SELECTION ----------------
class RoleSelectionView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

        for emoji, role_name in ROLE_EMOJI_MAPPING.items():
            button = discord.ui.Button(
                label=role_name.split(" ", 1)[1],
                emoji=emoji,
                style=discord.ButtonStyle.primary,
                custom_id=f"role_select:{role_name}",
            )
            button.callback = self.create_role_callback(role_name)
            self.add_item(button)

    def create_role_callback(self, role_name):
        async def role_callback(interaction: discord.Interaction):
            try:
                guild = interaction.guild
                member = interaction.user
                role = discord.utils.get(guild.roles, name=role_name)

                if not role:
                    await interaction.response.send_message(
                        f"❌ Role {role_name} not found!", ephemeral=True
                    )
                    return

                user_role_count = sum(
                    1
                    for emoji, rname in ROLE_EMOJI_MAPPING.items()
                    if discord.utils.get(member.roles, name=rname)
                )

                if role in member.roles:
                    await interaction.response.send_message(
                        T("role_button_no_removal"), ephemeral=True
                    )
                elif user_role_count >= 2:
                    await interaction.response.send_message(
                        T("role_button_max_error"), ephemeral=True
                    )
                else:
                    await member.add_roles(role)
                    await interaction.response.send_message(
                        T("role_button_success", role=role.mention), ephemeral=True
                    )
                    print(f"✅ Added role {role_name} to {member.name}")

            except Exception as e:
                print(f"❌ Error in role button callback: {e}")
                await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)

        return role_callback


# ---------------- AUTO-SETUP ROLE SELECTION ----------------
async def auto_setup_role_selection():
    """
    Automatically creates role selection channel on bot startup with button-based selection.
    Uses existing server roles instead of creating new ones.
    """
    global role_selection_message_id, role_selection_channel_id

    try:
        for guild in bot.guilds:
            missing_roles = []
            for _emoji, role_name in ROLE_EMOJI_MAPPING.items():
                role = discord.utils.get(guild.roles, name=role_name)
                if not role:
                    missing_roles.append(role_name)

            if missing_roles:
                print(f"⚠️  Missing roles in {guild.name}: {', '.join(missing_roles)}")
                print(
                    "ℹ️  Please create these roles manually or the bot will skip role selection setup for this server"
                )
                continue

            if role_selection_message_id and role_selection_channel_id:
                channel = guild.get_channel(role_selection_channel_id)
                if channel:
                    try:
                        message = await channel.fetch_message(role_selection_message_id)
                        print(f"✅ Role selection channel already exists in {guild.name}")
                        continue
                    except Exception:
                        pass

            channel_name = "🎭select-your-role"
            channel = discord.utils.get(guild.text_channels, name=channel_name)

            if not channel:
                channel = await guild.create_text_channel(channel_name)
                print(f"✅ Created channel: {channel_name}")

            try:
                async for message in channel.history(limit=100):
                    await message.delete()
            except Exception:
                pass

            embed = discord.Embed(
                title=T("role_select_button_title"),
                description=T("role_select_button_desc"),
                color=discord.Color.blue(),
            )

            description_lines = []
            for emoji, role_name in ROLE_EMOJI_MAPPING.items():
                role = discord.utils.get(guild.roles, name=role_name)
                if role:
                    description_lines.append(f"{emoji} {role.mention}")
                else:
                    description_lines.append(f"{emoji} @{role_name}")

            embed.add_field(
                name="Available Roles", value="\n".join(description_lines), inline=False
            )

            view = RoleSelectionView()
            message = await channel.send(embed=embed, view=view)

            role_selection_message_id = message.id
            role_selection_channel_id = channel.id

            save_role_selection_data(message.id, channel.id)

            print(f"✅ Button-based role selection auto-setup completed in {guild.name}")

    except Exception as e:
        print(f"❌ Error in auto_setup_role_selection: {e}")


# ---------------- TAREFA DE VERIFICAÇÃO AUTOMÁTICA DE MULTADOS ----------------
async def check_multados_task():
    """Tarefa que roda a cada 24 horas para verificar e atualizar cargos de multados"""
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            for guild in bot.guilds:
                for user_id, balance in balances.items():
                    member = guild.get_member(user_id)
                    if member:
                        await check_and_update_multado_role(guild, member, balance)
            print("✅ Verificação automática de multados concluída")
        except Exception as e:
            print(f"❌ Erro na verificação automática de multados: {e}")

        await asyncio.sleep(86400)  # 24 horas


@bot.event
async def on_ready():
    print(f"✅ Bot conectado como {bot.user}. Iniciando sincronização de comandos...")

    # Load role selection data from file
    load_role_selection_data()

    # Register persistent view for button-based role selection
    bot.add_view(RoleSelectionView())

    # Auto-create role selection channel if not exists
    await auto_setup_role_selection()

    try:
        synced = await bot.tree.sync()
        print(f"✅ Sincronização concluída. Comandos sincronizados: {len(synced)}")
    except Exception as e:
        print(f"❌ Erro ao sincronizar comandos: {e}")

    try:
        cmds = await bot.tree.fetch_commands()
        sorted_cmds = sorted(cmds, key=lambda x: x.name)

        print("\n" + "=" * 80)
        print("📋 COMANDOS DISPONÍVEIS (ORDEM ALFABÉTICA)")
        print("=" * 80)

        command_permissions = {
            "balance-add": {"exec": "Admin/Manager O Rebanho", "view": "Everyone"},
            "balance-check": {"exec": "Everyone", "view": "Everyone"},
            "balance-remove": {"exec": "Admin/Manager O Rebanho", "view": "Everyone"},
            "bot-delete": {"exec": "Server Owner", "view": "Server Owner"},
            "bot-install": {"exec": "Server Owner", "view": "Server Owner"},
            "bot-language": {"exec": "Everyone", "view": "Everyone"},
            "build-price": {"exec": "Everyone", "view": "Everyone"},
            "cta-close": {"exec": "Admin/Manager O Rebanho", "view": "Admin/Manager O Rebanho"},
            "cta-open": {"exec": "Admin/Manager O Rebanho", "view": "Admin/Manager O Rebanho"},
            "lb": {"exec": "Everyone", "view": "Everyone"},
            "balance-reset": {"exec": "Server Owner", "view": "Server Owner"},
            "multa-add": {"exec": "Admin/Manager O Rebanho", "view": "Admin/Manager O Rebanho"},
            "multa-remove": {"exec": "Admin/Manager O Rebanho", "view": "Admin/Manager O Rebanho"},
            "regear-pay": {"exec": "Admin/Manager O Rebanho", "view": "Admin/Manager O Rebanho"},
            "regear-post": {"exec": "Role Members", "view": "Role Members"},
            "set-log-money": {"exec": "Admin/Manager O Rebanho", "view": "Admin/Manager O Rebanho"},
        }

        for c in sorted_cmds:
            perms = command_permissions.get(c.name, {"exec": "Unknown", "view": "Unknown"})
            print(f"\n/{c.name}")
            print(f"  📝 Description: {c.description}")
            print(f"  ✅ Can Execute: {perms['exec']}")
            print(f"  👁️  Can View: {perms['view']}")

        print("\n" + "=" * 80)
        print(f"Total Commands: {len(sorted_cmds)}")
        print("=" * 80 + "\n")

    except Exception as e:
        print(f"❌ Erro ao buscar lista de comandos: {e}")

    bot.loop.create_task(check_multados_task())


# ---------------- REACTION HANDLERS FOR ROLE SELECTION ----------------
@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    """Handle reactions for role assignment"""
    global role_selection_message_id

    # Ignore bot reactions
    if payload.user_id == bot.user.id:
        return

    # Only process if this is the role selection message
    if role_selection_message_id is None or payload.message_id != role_selection_message_id:
        return

    try:
        guild = bot.get_guild(payload.guild_id)
        if not guild:
            return

        member = guild.get_member(payload.user_id)
        if not member:
            return

        emoji_str = str(payload.emoji)

        # Check if this emoji is in our mapping
        if emoji_str not in ROLE_EMOJI_MAPPING:
            return

        role_name = ROLE_EMOJI_MAPPING[emoji_str]
        role = discord.utils.get(guild.roles, name=role_name)

        if not role:
            print(f"❌ Role {role_name} not found in guild")
            return

        # Count how many roles from the mapping the user already has
        user_role_count = sum(
            1
            for emoji, rname in ROLE_EMOJI_MAPPING.items()
            if discord.utils.get(member.roles, name=rname)
        )

        # If user already has 2 or more roles, don't add another
        if user_role_count >= 2 and role not in member.roles:
            # Send ephemeral message
            try:
                await member.send(T("setup_roles_max_roles_error"))
            except Exception:
                # If DM fails, try to send in channel (ephemeral not possible here)
                pass

            # Remove the reaction
            channel = bot.get_channel(payload.channel_id)
            if channel:
                message = await channel.fetch_message(payload.message_id)
                await message.remove_reaction(payload.emoji, member)
            return

        # Add the role
        if role not in member.roles:
            await member.add_roles(role)
            print(f"✅ Added role {role_name} to {member.name}")

    except Exception as e:
        print(f"❌ Error in on_raw_reaction_add: {e}")


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    """Handle reaction removal - prevent role removal"""
    global role_selection_message_id

    # Ignore bot reactions
    if payload.user_id == bot.user.id:
        return

    # Only process if this is the role selection message
    if role_selection_message_id is None or payload.message_id != role_selection_message_id:
        return

    try:
        guild = bot.get_guild(payload.guild_id)
        if not guild:
            return

        member = guild.get_member(payload.user_id)
        if not member:
            return

        emoji_str = str(payload.emoji)

        # Check if this emoji is in our mapping
        if emoji_str not in ROLE_EMOJI_MAPPING:
            return

        # Send message that role removal is not allowed
        try:
            await member.send(T("setup_roles_remove_role_error"))
        except Exception:
            pass

        # Re-add the reaction
        channel = bot.get_channel(payload.channel_id)
        if channel:
            message = await channel.fetch_message(payload.message_id)
            await message.add_reaction(payload.emoji)

    except Exception as e:
        print(f"❌ Error in on_raw_reaction_remove: {e}")


@bot.tree.command(name="bot-language", description="Select bot language")
async def language_cmd(interaction: discord.Interaction):
    try:
        if interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message(T("only_owner_permission"), ephemeral=True)
            return

        view = LanguageView()
        await interaction.response.send_message(T("language_select"), view=view, ephemeral=True)
    except Exception as e:
        print(f"❌ Error in bot-language command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)


# -------- autocomplete para qualidade --------
async def quality_autocomplete(interaction: discord.Interaction, current: str):
    return get_quality_choices()


# -------- autocomplete para topico --------
async def topico_autocomplete(interaction: discord.Interaction, current: str):
    """Sugere tópicos (threads) do canal correto conforme cargo escolhido - APENAS TÓPICOS ABERTOS"""
    cargo_val = interaction.namespace.cargo if hasattr(interaction, "namespace") else None
    if hasattr(cargo_val, "value"):
        cargo_val = cargo_val.value

    cargo_map = {
        "dps": ["⚔️-regear-dps", "regear-dps"],
        "healer": ["💚-regear-healer", "regear-healer"],
        "support": ["🟡-regear-support", "regear-support"],
        "tank": ["🔵-regear-tank", "regear-tank"],
        "bm": ["🐴-regear-bm", "regear-bm"],
        "bomb": ["💣-regear-bomb", "regear-bomb"],
    }
    channel_names = cargo_map.get(cargo_val, [])
    if not channel_names:
        return []

    channel = None
    for channel_name in channel_names:
        channel = discord.utils.get(interaction.guild.text_channels, name=channel_name)
        if channel:
            break

    if not channel:
        return []

    threads = [t for t in list(channel.threads) if not t.archived]
    if not current:
        return [app_commands.Choice(name=t.name, value=t.name) for t in threads[:25]]

    current_low = current.lower()
    filtered = [t for t in threads if current_low in t.name.lower()]
    return [app_commands.Choice(name=t.name, value=t.name) for t in filtered[:25]]


# -------- /build-price command with autocomplete --------
@bot.tree.command(
    name="build-price", description="Search Albion Online item build prices with autocomplete"
)
@app_commands.describe(itens="Comma-separated items like: 'iron ore, t5_hunter 2, sword 5 5.1'")
@app_commands.autocomplete(quality=quality_autocomplete)
async def build_price(interaction: discord.Interaction, itens: str, quality: str = None):
    try:
        quality_filter = int(quality) if quality else None
        queries = [q.strip() for q in itens.split(",") if q.strip()]
        results = []
        total_sum = 0
        not_found_items = []

        await interaction.response.send_message(T("searching", percent=0), ephemeral=False)
        async with aiohttp.ClientSession() as session:
            for index, item_str in enumerate(queries, start=1):
                item_id, lang_used, qtd = parse_user_input(item_str)
                if not item_id:
                    results.append(("-", item_str, "-", "-", 0, item_id, 0, qtd, None))
                    not_found_items.append(item_str)
                else:
                    eq_ids = generate_equivalent_ids(item_id)
                    sell_orders = await get_sell_orders(
                        eq_ids, forced_quality=quality_filter, lang=CURRENT_LANGUAGE
                    )
                    if sell_orders:
                        city, quality_text, price, used_id, quality_number = min(
                            sell_orders, key=lambda x: x[2]
                        )
                        official_name = get_item_name_by_id(used_id, CURRENT_LANGUAGE)
                        tier_number = (
                            int(used_id[1]) if len(used_id) > 1 and used_id[1].isdigit() else 4
                        )
                        enchant_number = int(used_id.split("@")[1]) if "@" in used_id else 0
                        tier_enchant_str = f"{tier_number}.{enchant_number}"
                        icon = await fetch_icon(session, used_id, quality_number)
                        results.append(
                            (
                                tier_enchant_str,
                                official_name,
                                quality_text,
                                city,
                                price,
                                used_id,
                                quality_number,
                                qtd,
                                icon,
                            )
                        )
                        total_sum += price * qtd
                    else:
                        results.append(("-", item_str, "-", "-", 0, item_id, 0, qtd, None))
                        not_found_items.append(item_str)
                percent = int((index / max(1, len(queries))) * 100)
                try:
                    await interaction.edit_original_response(
                        content=T("searching", percent=percent)
                    )
                except Exception:
                    pass

        loop = asyncio.get_running_loop()
        img = await loop.run_in_executor(
            None,
            lambda: create_price_image_with_icons_sync(results, total_sum, lang=CURRENT_LANGUAGE),
        )
        with BytesIO() as image_binary:
            img.save(image_binary, "PNG")
            image_binary.seek(0)
            discord_file = discord.File(fp=image_binary, filename="build_price.png")

            message_content = T("search_done", total=format_price(total_sum))

            # Add simple message for items not found (no suggestions)
            if not_found_items:
                suggestions_text = "\n\n⚠️ **Itens não encontrados:**\n"
                for item_str in not_found_items:
                    suggestions_text += f"❌ **{item_str}** - Item não encontrado. Verifique se escreveu o nome correto.\n"
                message_content += suggestions_text

            try:
                await interaction.edit_original_response(
                    content=message_content, attachments=[discord_file]
                )
            except Exception:
                await interaction.followup.send(content=message_content, file=discord_file)
    except Exception as e:
        print(f"❌ Error in build-price command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /set-log-money command ----------------
@bot.tree.command(
    name="set-log-money", description="Define o canal de log para comandos de dinheiro"
)
@app_commands.checks.has_permissions(administrator=True)
async def set_log_money(interaction: discord.Interaction, canal: discord.TextChannel):
    try:
        global log_money_channel_id
        log_money_channel_id = canal.id
        await interaction.response.send_message(
            T("set_log_money_confirm", channel=canal.mention), ephemeral=True
        )
    except Exception as e:
        print(f"❌ Error in set-log-money command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /balance-add command ----------------
@bot.tree.command(name="balance-add", description="Adiciona saldo para um membro específico")
async def add_money(interaction: discord.Interaction, membro: discord.Member, valor: int):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        add_balance(membro.id, valor)
        await interaction.response.send_message(
            T("add_money_success", amount=format_price(valor), member=membro.mention),
            ephemeral=False,
        )

        if log_money_channel_id:
            canal = interaction.guild.get_channel(log_money_channel_id)
            if canal:
                await canal.send(
                    T(
                        "log_message_add_money",
                        author=interaction.user.mention,
                        amount=format_price(valor),
                        member=membro.mention,
                    )
                )
    except Exception as e:
        print(f"❌ Error in add_money command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- AUTO SETUP DE CARGOS E CANAIS ----------------
@bot.event
async def on_guild_join(guild: discord.Guild):
    print(f"⚙️ Configurando servidor: {guild.name}")

    roles_config = {
        "⚔️ DPS": discord.Color.red(),
        "💚 Healer": discord.Color.green(),
        "🟡 Support": discord.Color.gold(),
        "🔵 Tank": discord.Color.blue(),
        "🐴 BM": discord.Color.light_grey(),
        "💣 Bomb": discord.Color.dark_theme(),
        "Manager O Rebanho": discord.Color.purple(),
        "Multado": discord.Color.from_rgb(255, 0, 0),
    }

    created_roles = {}

    for role_name, color in roles_config.items():
        role = discord.utils.get(guild.roles, name=role_name)
        if not role:
            role = await guild.create_role(name=role_name, color=color)
            print(f"✅ Cargo criado: {role_name}")
        created_roles[role_name] = role

    category = discord.utils.get(guild.categories, name="Bank")
    if not category:
        category = await guild.create_category("Bank")
        print("✅ Categoria Bank criada.")

    channels_config = {
        "⚔️-regear-dps": "⚔️ DPS",
        "💚-regear-healer": "💚 Healer",
        "🟡-regear-support": "🟡 Support",
        "🔵-regear-tank": "🔵 Tank",
        "🐴-regear-bm": "🐴 BM",
        "💣-regear-bomb": "💣 Bomb",
        "💸-multas": None,
        "📊-balance-checker": None,
        "💰-log-money": None,
    }

    for channel_name, role_name in channels_config.items():
        existing_channel = discord.utils.get(guild.text_channels, name=channel_name)
        if not existing_channel:
            overwrites = {guild.default_role: discord.PermissionOverwrite(view_channel=False)}
            if role_name:
                overwrites[created_roles[role_name]] = discord.PermissionOverwrite(
                    view_channel=True
                )
            else:
                overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=True)
            new_channel = await category.create_text_channel(channel_name, overwrites=overwrites)
            print(f"✅ Canal criado: #{channel_name}")

            if channel_name == "💰-log-money":
                global log_money_channel_id
                log_money_channel_id = new_channel.id
                print(f"✅ Canal 💰-log-money configurado automaticamente (ID: {new_channel.id})")

    # Auto-setup role selection channel
    await auto_setup_role_selection()


# ---------------- Confirmation View for Negative Balance ----------------
class NegativeBalanceConfirmView(discord.ui.View):
    def __init__(self, author_id: int, member: discord.Member, amount: int, guild: discord.Guild):
        super().__init__(timeout=60)
        self.author_id = author_id
        self.member = member
        self.amount = amount
        self.guild = guild

    @discord.ui.button(label="Sim", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return

        remove_balance(self.member.id, self.amount)
        await interaction.response.send_message(
            T("remove_money_success", amount=format_price(self.amount), member=self.member.mention),
            ephemeral=False,
        )

        if log_money_channel_id:
            canal = self.guild.get_channel(log_money_channel_id)
            if canal:
                await canal.send(
                    T(
                        "log_message_remove_money",
                        author=interaction.user.mention,
                        amount=format_price(self.amount),
                        member=self.member.mention,
                    )
                )
        self.stop()

    @discord.ui.button(label="Não", style=discord.ButtonStyle.gray)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return
        await interaction.response.send_message(T("money_remove_cancelled"), ephemeral=True)
        self.stop()


# ---------------- /balance-remove command ----------------
@bot.tree.command(name="balance-remove", description="Remove saldo de um membro específico")
async def remove_money(interaction: discord.Interaction, membro: discord.Member, valor: int):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        current_balance = get_balance(membro.id)
        new_balance = current_balance - valor

        if new_balance < 0:
            view = NegativeBalanceConfirmView(interaction.user.id, membro, valor, interaction.guild)
            await interaction.response.send_message(
                T(
                    "money_remove_negative_warning",
                    member=membro.mention,
                    current=format_price(current_balance),
                    new=format_price(new_balance),
                ),
                view=view,
                ephemeral=True,
            )
            return

        remove_balance(membro.id, valor)
        await interaction.response.send_message(
            T("remove_money_success", amount=format_price(valor), member=membro.mention),
            ephemeral=False,
        )

        if log_money_channel_id:
            canal = interaction.guild.get_channel(log_money_channel_id)
            if canal:
                await canal.send(
                    T(
                        "log_message_remove_money",
                        author=interaction.user.mention,
                        amount=format_price(valor),
                        member=membro.mention,
                    )
                )
    except Exception as e:
        print(f"❌ Error in remove_money command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /money-reset command ----------------
class MoneyResetConfirmView(discord.ui.View):
    def __init__(self, author_id: int, guild: discord.Guild):
        super().__init__(timeout=60)
        self.author_id = author_id
        self.guild = guild

    @discord.ui.button(label="Confirm Reset", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return

        global balances
        member_count = len(balances)
        balances.clear()

        await interaction.response.send_message(
            T("money_reset_success", count=member_count), ephemeral=False
        )

        if log_money_channel_id:
            canal = self.guild.get_channel(log_money_channel_id)
            if canal:
                await canal.send(
                    T(
                        "log_message_money_reset",
                        author=interaction.user.mention,
                        count=member_count,
                    )
                )
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.gray)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return
        await interaction.response.send_message(T("money_reset_cancelled"), ephemeral=True)
        self.stop()


@bot.tree.command(
    name="balance-reset",
    description="Reset all member balances to zero (Owner only - IRREVERSIBLE)",
)
async def balance_reset(interaction: discord.Interaction):
    try:
        if interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message(T("only_owner_permission"), ephemeral=True)
            return

        member_count = len(balances)
        view = MoneyResetConfirmView(author_id=interaction.user.id, guild=interaction.guild)
        await interaction.response.send_message(
            T("money_reset_warning", count=member_count), view=view, ephemeral=True
        )
    except Exception as e:
        print(f"❌ Error in balance_reset command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- SALDOS (em memória) ----------------
balances = {}


def get_balance(user_id: int) -> int:
    return balances.get(user_id, 0)


def add_balance(user_id: int, amount: int):
    balances[user_id] = get_balance(user_id) + amount


def remove_balance(user_id: int, amount: int):
    balances[user_id] = get_balance(user_id) - amount


# ---------------- MULTA PERMISSIONS ----------------
MULTA_PERMISSIONS_FILE = "multa_permissions.json"


def load_multa_permissions():
    """Load multa permissions from JSON file"""
    try:
        with open(MULTA_PERMISSIONS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"members": [], "roles": []}
    except Exception as e:
        print(f"❌ Error loading multa permissions: {e}")
        return {"members": [], "roles": []}


def save_multa_permissions(data):
    """Save multa permissions to JSON file"""
    try:
        with open(MULTA_PERMISSIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"❌ Error saving multa permissions: {e}")


def has_multa_permission(user: discord.Member) -> bool:
    """Check if a user has permission to use multa commands"""
    if user.guild_permissions.administrator:
        return True

    if discord.utils.get(user.roles, name="Manager O Rebanho"):
        return True

    perms = load_multa_permissions()

    if user.id in perms.get("members", []):
        return True

    for role in user.roles:
        if role.id in perms.get("roles", []):
            return True

    return False


# ---------------- GESTÃO DE CARGO MULTADO ----------------
async def check_and_update_multado_role(
    guild: discord.Guild, member: discord.Member, balance: int, thread: discord.Thread = None
):
    """Verifica e atualiza o cargo Multado baseado no saldo do membro"""
    multado_role = discord.utils.get(guild.roles, name="Multado")
    if not multado_role:
        multado_role = await guild.create_role(
            name="Multado", color=discord.Color.from_rgb(255, 0, 0)
        )

    multas_channel = discord.utils.get(guild.text_channels, name="💸-multas")
    if not multas_channel:
        multas_channel = discord.utils.get(guild.text_channels, name="multas")

    if balance < 0:
        if multado_role not in member.roles:
            await member.add_roles(multado_role)
            target = thread if thread else multas_channel
            if target:
                await target.send(
                    T("multado_role_added", member=member.mention, balance=format_price(balance))
                )
    else:
        if multado_role in member.roles:
            await member.remove_roles(multado_role)
            target = thread if thread else multas_channel
            if target:
                await target.send(
                    T("multado_role_removed", member=member.mention, balance=format_price(balance))
                )


# ---------------- /balance-check command ----------------
@bot.tree.command(
    name="balance-check",
    description="Mostra o saldo de um membro específico ou de quem executou o comando",
)
async def balance(interaction: discord.Interaction, membro: discord.Member = None):
    try:
        if membro is None:
            membro = interaction.user
        saldo = get_balance(membro.id)

        balance_channel = discord.utils.get(
            interaction.guild.text_channels, name="📊-balance-checker"
        )
        if not balance_channel:
            balance_channel = discord.utils.get(
                interaction.guild.text_channels, name="balance-checker"
            )
        if not balance_channel:
            balance_channel = discord.utils.get(interaction.guild.text_channels, name="balance")

        message_content = T("balance_of_user", member=membro.mention, amount=format_price(saldo))

        if balance_channel:
            await balance_channel.send(message_content)
            await interaction.response.send_message(T("message_sent_to_balance"), ephemeral=True)
        else:
            await interaction.response.send_message(message_content, ephemeral=False)
    except Exception as e:
        print(f"❌ Error in balance command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /lb (Leaderboard) com Paginação ----------------
class LeaderboardView(discord.ui.View):
    def __init__(self, guild, all_balances, lang, author_id):
        super().__init__(timeout=180)
        self.guild = guild
        self.all_balances = all_balances
        self.lang = lang
        self.author_id = author_id
        self.current_page = 0
        self.items_per_page = 20

        self.update_buttons()

    def update_buttons(self):
        self.clear_items()

        total_pages = max(1, (len(self.all_balances) - 1) // self.items_per_page + 1)

        if total_pages > 1:
            prev_button = discord.ui.Button(
                label="◀️ " + T("button_previous"),
                style=discord.ButtonStyle.gray,
                disabled=(self.current_page == 0),
            )
            prev_button.callback = self.previous_page
            self.add_item(prev_button)

            next_button = discord.ui.Button(
                label=T("button_next") + " ▶️",
                style=discord.ButtonStyle.gray,
                disabled=(self.current_page >= total_pages - 1),
            )
            next_button.callback = self.next_page
            self.add_item(next_button)

    def create_embed(self):
        start_idx = self.current_page * self.items_per_page
        end_idx = start_idx + self.items_per_page
        page_balances = self.all_balances[start_idx:end_idx]

        embed = discord.Embed(
            title="🏆 " + T("leaderboard_title"),
            description=T("leaderboard_positive_description"),
            color=discord.Color.gold(),
        )

        saldos_formatados = [format_price(abs(saldo)) for _, saldo in page_balances]
        max_len = max(len(s) for s in saldos_formatados) if saldos_formatados else 0

        linhas = []
        for idx, ((user_id, saldo), saldo_fmt) in enumerate(
            zip(page_balances, saldos_formatados, strict=False), start=start_idx + 1
        ):
            user = self.guild.get_member(user_id)
            mention = user.mention if user else f"<@{user_id}>"
            saldo_fmt_alinhado = saldo_fmt.rjust(max_len, " ")

            medal = ""
            if idx == 1:
                medal = "🥇 "
            elif idx == 2:
                medal = "🥈 "
            elif idx == 3:
                medal = "🥉 "

            if saldo >= 0:
                linhas.append(f"{medal}**{idx}.** {mention} — 💰 `{saldo_fmt_alinhado}`")
            else:
                linhas.append(f"{medal}**{idx}.** {mention} — ⚠️ `-{saldo_fmt_alinhado}`")

        embed.description = "\n".join(linhas) if linhas else T("no_balances")

        total_to_pay = sum(saldo for _, saldo in self.all_balances if saldo > 0)
        total_to_receive = sum(abs(saldo) for _, saldo in self.all_balances if saldo < 0)

        embed.add_field(
            name=T("total_to_pay_label"), value=f"**{format_price(total_to_pay)}**", inline=True
        )

        embed.add_field(
            name=T("total_to_receive_label"),
            value=f"**{format_price(total_to_receive)}**",
            inline=True,
        )

        total_pages = max(1, (len(self.all_balances) - 1) // self.items_per_page + 1)
        if total_pages > 1:
            embed.set_footer(
                text=T("page_footer", current=self.current_page + 1, total=total_pages)
            )

        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return True

    async def previous_page(self, interaction: discord.Interaction):
        self.current_page = max(0, self.current_page - 1)
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    async def next_page(self, interaction: discord.Interaction):
        total_pages = max(1, (len(self.all_balances) - 1) // self.items_per_page + 1)
        self.current_page = min(total_pages - 1, self.current_page + 1)
        self.update_buttons()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)


@bot.tree.command(name="lb", description="Mostra o ranking de todos os membros com saldo")
async def leaderboard(interaction: discord.Interaction):
    try:
        if not balances:
            balance_channel = discord.utils.get(
                interaction.guild.text_channels, name="📊-balance-checker"
            )
            if not balance_channel:
                balance_channel = discord.utils.get(
                    interaction.guild.text_channels, name="balance-checker"
                )
            if not balance_channel:
                balance_channel = discord.utils.get(interaction.guild.text_channels, name="balance")

            message_content = T("no_balances")

            if balance_channel:
                await balance_channel.send(message_content)
                await interaction.response.send_message(
                    T("message_sent_to_balance"), ephemeral=True
                )
            else:
                await interaction.response.send_message(message_content, ephemeral=False)
            return

        positive_balances = [(user_id, saldo) for user_id, saldo in balances.items() if saldo >= 0]
        negative_balances = [(user_id, saldo) for user_id, saldo in balances.items() if saldo < 0]

        positive_balances.sort(key=lambda x: x[1], reverse=True)
        negative_balances.sort(key=lambda x: x[1])

        all_balances = positive_balances + negative_balances

        view = LeaderboardView(
            interaction.guild, all_balances, CURRENT_LANGUAGE, interaction.user.id
        )
        embed = view.create_embed()

        balance_channel = discord.utils.get(
            interaction.guild.text_channels, name="📊-balance-checker"
        )
        if not balance_channel:
            balance_channel = discord.utils.get(
                interaction.guild.text_channels, name="balance-checker"
            )
        if not balance_channel:
            balance_channel = discord.utils.get(interaction.guild.text_channels, name="balance")

        if balance_channel:
            await balance_channel.send(embed=embed, view=view)
            await interaction.response.send_message(T("message_sent_to_balance"), ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, view=view, ephemeral=False)
    except Exception as e:
        print(f"❌ Error in leaderboard command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /regear-post command ----------------
@bot.tree.command(
    name="regear-post", description="Enviar pedido de regear (apenas para cargos que você possui)"
)
@app_commands.describe(
    cargo="Escolha a função",
    topico="Escolha um tópico aberto (autocomplete)",
    arquivo1="(Opcional) Anexe o primeiro arquivo",
    arquivo2="(Opcional) Anexe o segundo arquivo",
    arquivo3="(Opcional) Anexe o terceiro arquivo",
    arquivo4="(Opcional) Anexe o quarto arquivo",
    arquivo5="(Opcional) Anexe o quinto arquivo",
)
@app_commands.choices(
    cargo=[
        app_commands.Choice(name="DPS", value="dps"),
        app_commands.Choice(name="Healer", value="healer"),
        app_commands.Choice(name="Support", value="support"),
        app_commands.Choice(name="Tank", value="tank"),
        app_commands.Choice(name="BM", value="bm"),
        app_commands.Choice(name="Bomb", value="bomb"),
    ]
)
@app_commands.autocomplete(topico=topico_autocomplete)
async def regear_post(
    interaction: discord.Interaction,
    cargo: str,
    topico: str,
    arquivo1: discord.Attachment = None,
    arquivo2: discord.Attachment = None,
    arquivo3: discord.Attachment = None,
    arquivo4: discord.Attachment = None,
    arquivo5: discord.Attachment = None,
):
    try:
        await interaction.response.defer(ephemeral=True)

        cargo_role_map = {
            "dps": ["⚔️ DPS", "DPS"],
            "healer": ["💚 Healer", "Healer"],
            "support": ["🟡 Support", "Support"],
            "tank": ["🔵 Tank", "Tank"],
            "bm": ["🐴 BM", "BM"],
            "bomb": ["💣 Bomb", "Bomb"],
        }

        cargo_map = {
            "dps": ["⚔️-regear-dps", "regear-dps"],
            "healer": ["💚-regear-healer", "regear-healer"],
            "support": ["🟡-regear-support", "regear-support"],
            "tank": ["🔵-regear-tank", "regear-tank"],
            "bm": ["🐴-regear-bm", "regear-bm"],
            "bomb": ["💣-regear-bomb", "regear-bomb"],
        }

        guild = interaction.guild
        if not guild:
            await interaction.followup.send(T("server_command_only"), ephemeral=True)
            return

        role_names = cargo_role_map.get(cargo, [])
        user_has_role = False
        for role_name in role_names:
            role = discord.utils.get(guild.roles, name=role_name)
            if role and role in interaction.user.roles:
                user_has_role = True
                break

        if not user_has_role:
            await interaction.followup.send(
                T("regear_post_no_role", role=cargo.upper()), ephemeral=True
            )
            return

        channel_names = cargo_map.get(cargo, [])
        if not channel_names:
            await interaction.followup.send(T("post_regear_invalid_role"), ephemeral=True)
            return

        channel = None
        for channel_name in channel_names:
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            if channel:
                break

        if not channel:
            await interaction.followup.send(T("post_regear_no_channel", role=cargo), ephemeral=True)
            return

        thread = None
        for t in channel.threads:
            if t.name == topico and not t.archived:
                thread = t
                break

        if not thread:
            available = [t.name for t in list(channel.threads) if not t.archived][:10]
            if available:
                sample = "\\n".join(f"- {n}" for n in available)
                await interaction.followup.send(
                    T(
                        "thread_not_found_sample",
                        topic=topico,
                        channel=channel.mention,
                        sample=sample,
                    ),
                    ephemeral=True,
                )
            else:
                await interaction.followup.send(
                    T("no_threads_available", channel=channel.mention), ephemeral=True
                )
            return

        attachments = [
            a for a in [arquivo1, arquivo2, arquivo3, arquivo4, arquivo5] if a is not None
        ]

        if attachments:
            files = []
            for attachment in attachments:
                file = await attachment.to_file()
                files.append(file)

            await thread.send(
                T(
                    "thread_post_sent_with_attachments",
                    user=interaction.user.mention,
                    count=len(files),
                ),
                files=files,
            )
        else:
            await thread.send(T("thread_post_sent_no_attachment", user=interaction.user.mention))

        await interaction.followup.send(
            T("post_regear_success", thread=thread.name), ephemeral=True
        )
    except Exception as e:
        print(f"❌ Error in regear_post command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /cta-open command ----------------
@bot.tree.command(name="cta-open", description="Cria tópicos de CTA em todos os canais de regear")
@app_commands.describe(data="Data do CTA (dd/mm/yyyy)", hora="Hora do CTA (hh:mm)")
async def set_cta(interaction: discord.Interaction, data: str, hora: str):
    try:
        await interaction.response.defer(ephemeral=False)

        try:
            dt = datetime.strptime(f"{data} {hora}", "%d/%m/%Y %H:%M")
        except ValueError:
            await interaction.followup.send(T("cta_invalid_format"), ephemeral=True)
            return

        guild = interaction.guild
        if not guild:
            await interaction.followup.send(T("server_command_only"), ephemeral=True)
            return

        channels_map = {
            "⚔️-regear-dps": "⚔️ DPS",
            "💚-regear-healer": "💚 Healer",
            "🟡-regear-support": "🟡 Support",
            "🔵-regear-tank": "🔵 Tank",
            "🐴-regear-bm": "🐴 BM",
            "💣-regear-bomb": "💣 Bomb",
            "regear-dps": "DPS",
            "regear-healer": "Healer",
            "regear-support": "Support",
            "regear-tank": "Tank",
            "regear-bm": "BM",
            "regear-bomb": "Bomb",
        }

        created_threads = []
        for channel_name, role_name in channels_map.items():
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            role = discord.utils.get(guild.roles, name=role_name)
            if not channel or not role:
                continue
            try:
                thread_name = f"CTA {data} {hora} UTC {role_name}"
                thread = await channel.create_thread(
                    name=thread_name,
                    type=discord.ChannelType.public_thread,
                    auto_archive_duration=1440,
                )
                created_threads.append(thread)

                await thread.send(T("cta_thread_initial_message", role=role.mention))

                delay = (dt + timedelta(hours=24) - datetime.now()).total_seconds()
                if delay > 0:

                    async def close_thread_later(th: discord.Thread, wait: float):
                        await asyncio.sleep(wait)
                        try:
                            await th.send(T("cta_thread_closing_message"))
                            await asyncio.sleep(2)
                            await th.edit(archived=True, locked=True)
                        except Exception as e:
                            print(f"Erro ao fechar thread {th.name}: {e}")

                    asyncio.create_task(close_thread_later(thread, delay))

            except Exception as e:
                print(f"Erro ao criar thread em {channel_name}: {e}")

        if created_threads:
            await interaction.followup.send(
                T("cta_created", date=data, time=hora, count=len(created_threads)), ephemeral=False
            )
        else:
            await interaction.followup.send(T("cta_no_channels_found"), ephemeral=True)
    except Exception as e:
        print(f"❌ Error in set_cta command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /cta-close command with unified CTA list ----------------
class CTACloseSelect(discord.ui.Select):
    def __init__(self, cta_groups):
        # cta_groups format: {"CTA 02/10/2025 12:00": [thread1, thread2, ...]}
        self.cta_groups = cta_groups

        options = []
        for cta_label in sorted(cta_groups.keys())[:25]:
            threads = cta_groups[cta_label]
            options.append(
                discord.SelectOption(
                    label=cta_label, value=cta_label, description=f"{len(threads)} canais"
                )
            )

        super().__init__(
            placeholder="Selecione os tópicos de CTA que deseja fechar...",
            min_values=1,
            max_values=len(options),
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)

        closed_count = 0
        for cta_label in self.values:
            threads = self.cta_groups.get(cta_label, [])

            for thread in threads:
                if thread and not thread.archived:
                    try:
                        # Get role mention from channel
                        role_mention = None
                        if thread.parent:
                            channel_name = thread.parent.name
                            role_mapping = {
                                "⚔️-regear-dps": "⚔️ DPS",
                                "💚-regear-healer": "💚 Healer",
                                "🟡-regear-support": "🟡 Support",
                                "🔵-regear-tank": "🔵 Tank",
                                "🐴-regear-bm": "🐴 BM",
                                "💣-regear-bomb": "💣 Bomb",
                                "regear-dps": "DPS",
                                "regear-healer": "Healer",
                                "regear-support": "Support",
                                "regear-tank": "Tank",
                                "regear-bm": "BM",
                                "regear-bomb": "Bomb",
                            }
                            role_name = role_mapping.get(channel_name, "")
                            if role_name:
                                role = discord.utils.get(interaction.guild.roles, name=role_name)
                                if role:
                                    role_mention = role.mention

                        # Send final message with role mention
                        if role_mention:
                            await thread.send(
                                f"🔒 Os Regears para esse CTA foram encerrados. Caso tenha esquecido de postar, ou qualquer outro motivo, abra um ticket ou mande mensagem para {role_mention}."
                            )
                        else:
                            await thread.send(T("cta_close_final_message"))

                        await asyncio.sleep(1)
                        await thread.edit(archived=True, locked=True)
                        closed_count += 1
                    except Exception as e:
                        print(f"Erro ao fechar thread {thread.name}: {e}")

        if closed_count > 0:
            await interaction.followup.send(
                T("cta_close_success", count=closed_count), ephemeral=False
            )
        else:
            await interaction.followup.send(T("cta_close_no_threads"), ephemeral=True)

        self.view.stop()


class CTACloseView(discord.ui.View):
    def __init__(self, cta_groups, author_id):
        super().__init__(timeout=120)
        self.author_id = author_id
        self.add_item(CTACloseSelect(cta_groups))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return False
        return True


@bot.tree.command(
    name="cta-close",
    description="Fecha tópicos de CTA - mostra lista unificada de todos os CTAs abertos",
)
async def cta_close(interaction: discord.Interaction):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        guild = interaction.guild
        if not guild:
            await interaction.response.send_message(T("server_command_only"), ephemeral=True)
            return

        channel_names = [
            "⚔️-regear-dps",
            "💚-regear-healer",
            "🟡-regear-support",
            "🔵-regear-tank",
            "🐴-regear-bm",
            "💣-regear-bomb",
            "regear-dps",
            "regear-healer",
            "regear-support",
            "regear-tank",
            "regear-bm",
            "regear-bomb",
        ]

        # Group CTAs by date/time (unified view)
        cta_groups = {}  # {"CTA 02/10/2025 12:00": [thread1, thread2, ...]}

        for channel_name in channel_names:
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            if not channel:
                continue

            for thread in channel.threads:
                if thread.name.startswith("CTA") and not thread.archived:
                    # Parse thread name: "CTA dd/mm/yyyy hh:mm UTC Role"
                    match = re.search(r"CTA (\d{2}/\d{2}/\d{4}) (\d{2}:\d{2})", thread.name)
                    if match:
                        thread_date = match.group(1)
                        thread_time = match.group(2)
                        cta_label = f"CTA {thread_date} {thread_time}"

                        if cta_label not in cta_groups:
                            cta_groups[cta_label] = []
                        cta_groups[cta_label].append(thread)

        if not cta_groups:
            await interaction.response.send_message(T("cta_close_no_threads"), ephemeral=True)
            return

        total_threads = sum(len(threads) for threads in cta_groups.values())
        view = CTACloseView(cta_groups, interaction.user.id)

        await interaction.response.send_message(
            f"📋 **Selecione os tópicos de CTA que deseja fechar:**\n\n"
            f"Total de CTAs diferentes: {len(cta_groups)}\n"
            f"Total de canais: {total_threads}",
            view=view,
            ephemeral=True,
        )
    except Exception as e:
        print(f"❌ Error in cta_close command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /multa-add command ----------------
@bot.tree.command(
    name="multa-add", description="Aplicar multa a um membro (reduz saldo e cria tópico)"
)
@app_commands.describe(
    membro="Membro que receberá a multa",
    valor="Valor da multa",
    motivo="Motivo da multa (OBRIGATÓRIO)",
)
async def multa_add(
    interaction: discord.Interaction, membro: discord.Member, valor: int, motivo: str
):
    try:
        if not has_multa_permission(interaction.user):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        await interaction.response.defer(ephemeral=False)

        saldo_atual = get_balance(membro.id)

        remove_balance(membro.id, valor)
        novo_saldo = get_balance(membro.id)

        multas_channel = discord.utils.get(interaction.guild.text_channels, name="💸-multas")
        if not multas_channel:
            multas_channel = discord.utils.get(interaction.guild.text_channels, name="multas")

        if not multas_channel:
            await interaction.followup.send(T("multa_channel_not_found"), ephemeral=True)
            return

        channel_message = await multas_channel.send(
            T(
                "multa_channel_notification",
                member=membro.mention,
                value=format_price(valor),
                applied_by=interaction.user.mention,
                reason=motivo,
                thread="(creating thread...)",
            )
        )

        thread_name = f"Multa - {membro.display_name} - {format_price(valor)}"
        thread = await channel_message.create_thread(name=thread_name, auto_archive_duration=1440)

        await channel_message.edit(
            content=T(
                "multa_channel_notification",
                member=membro.mention,
                value=format_price(valor),
                applied_by=interaction.user.mention,
                reason=motivo,
                thread=thread.mention,
            )
        )

        if saldo_atual > valor:
            mensagem_topico = T(
                "multa_topic_balance_sufficient",
                member=membro.mention,
                value=format_price(valor),
                applied_by=interaction.user.mention,
                reason=motivo,
            )
        elif saldo_atual > 0 and saldo_atual < valor:
            valor_restante = valor - saldo_atual
            mensagem_topico = T(
                "multa_topic_balance_insufficient",
                member=membro.mention,
                value=format_price(valor),
                applied_by=interaction.user.mention,
                reason=motivo,
                remaining=format_price(valor_restante),
            )
        else:
            mensagem_topico = T(
                "multa_topic_balance_zero",
                member=membro.mention,
                value=format_price(valor),
                applied_by=interaction.user.mention,
                reason=motivo,
            )

        await thread.send(mensagem_topico)

        await interaction.followup.send(
            T("multa_success", member=membro.mention, amount=format_price(valor)), ephemeral=True
        )

        if log_money_channel_id:
            canal = interaction.guild.get_channel(log_money_channel_id)
            if canal:
                await canal.send(
                    T(
                        "log_message_multa",
                        author=interaction.user.mention,
                        amount=format_price(valor),
                        member=membro.mention,
                        reason=f" - Motivo: {motivo}",
                    )
                )

        await check_and_update_multado_role(interaction.guild, membro, novo_saldo, thread)
    except Exception as e:
        print(f"❌ Error in multa_add command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /multa-remove command ----------------
@bot.tree.command(name="multa-remove", description="Remove multa e restaura o saldo de um membro")
@app_commands.describe(
    membro="Membro que terá a multa removida", valor="Valor da multa a ser removido"
)
async def multa_remove(interaction: discord.Interaction, membro: discord.Member, valor: int):
    try:
        if not has_multa_permission(interaction.user):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        saldo_atual = get_balance(membro.id)

        class MultaRemoveConfirmView(discord.ui.View):
            def __init__(self, author_id: int):
                super().__init__(timeout=60)
                self.author_id = author_id

            async def interaction_check(self, interaction_check: discord.Interaction) -> bool:
                if interaction_check.user.id != self.author_id:
                    await interaction_check.response.send_message(
                        T("only_command_author_buttons"), ephemeral=True
                    )
                    return False
                return True

            @discord.ui.button(label="Confirmar", style=discord.ButtonStyle.green)
            async def confirm(
                self, interaction_btn: discord.Interaction, button: discord.ui.Button
            ):
                add_balance(membro.id, valor)
                novo_saldo = get_balance(membro.id)

                await interaction_btn.response.send_message(
                    T(
                        "multa_remove_success",
                        member=membro.mention,
                        amount=format_price(valor),
                        new_balance=format_price(novo_saldo),
                    ),
                    ephemeral=False,
                )

                if log_money_channel_id:
                    canal = interaction_btn.guild.get_channel(log_money_channel_id)
                    if canal:
                        await canal.send(
                            T(
                                "log_message_multa_remove",
                                author=interaction_btn.user.mention,
                                amount=format_price(valor),
                                member=membro.mention,
                            )
                        )

                await check_and_update_multado_role(interaction_btn.guild, membro, novo_saldo)
                self.stop()

            @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.gray)
            async def cancel(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                await interaction_btn.response.send_message(
                    T("multa_remove_cancelled"), ephemeral=True
                )
                self.stop()

        view = MultaRemoveConfirmView(interaction.user.id)
        await interaction.response.send_message(
            T(
                "multa_remove_confirm",
                member=membro.mention,
                amount=format_price(valor),
                current_balance=format_price(saldo_atual),
            ),
            view=view,
            ephemeral=True,
        )
    except Exception as e:
        print(f"❌ Error in multa_remove command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /multa-perms command group ----------------
multa_perms_group = app_commands.Group(
    name="multa-perms", description="Manage multa permissions (Admin/Manager only)"
)


@multa_perms_group.command(name="add", description="Grant multa permissions to a member or role")
@app_commands.describe(
    member="(Optional) Member to grant multa permissions",
    role="(Optional) Role to grant multa permissions",
)
async def multa_perms_add(
    interaction: discord.Interaction, member: discord.Member = None, role: discord.Role = None
):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        if not member and not role:
            await interaction.response.send_message(
                "❌ Please provide either a member or a role.", ephemeral=True
            )
            return

        if member and role:
            await interaction.response.send_message(
                "❌ Please provide either a member OR a role, not both.", ephemeral=True
            )
            return

        perms = load_multa_permissions()

        if member:
            if member.id in perms.get("members", []):
                await interaction.response.send_message(
                    f"❌ {member.mention} already has multa permissions.", ephemeral=True
                )
                return

            if "members" not in perms:
                perms["members"] = []

            perms["members"].append(member.id)
            save_multa_permissions(perms)
            await interaction.response.send_message(
                f"✅ Multa permissions granted to {member.mention}.", ephemeral=True
            )

        elif role:
            if role.id in perms.get("roles", []):
                await interaction.response.send_message(
                    f"❌ {role.mention} already has multa permissions.", ephemeral=True
                )
                return

            if "roles" not in perms:
                perms["roles"] = []

            perms["roles"].append(role.id)
            save_multa_permissions(perms)
            await interaction.response.send_message(
                f"✅ Multa permissions granted to {role.mention}.", ephemeral=True
            )

    except Exception as e:
        print(f"❌ Error in multa_perms_add: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)


@multa_perms_group.command(
    name="remove", description="Revoke multa permissions from a member or role"
)
@app_commands.describe(
    member="(Optional) Member to revoke multa permissions from",
    role="(Optional) Role to revoke multa permissions from",
)
async def multa_perms_remove(
    interaction: discord.Interaction, member: discord.Member = None, role: discord.Role = None
):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        if not member and not role:
            await interaction.response.send_message(
                "❌ Please provide either a member or a role.", ephemeral=True
            )
            return

        if member and role:
            await interaction.response.send_message(
                "❌ Please provide either a member OR a role, not both.", ephemeral=True
            )
            return

        perms = load_multa_permissions()

        if member:
            if member.id not in perms.get("members", []):
                await interaction.response.send_message(
                    f"❌ {member.mention} does not have multa permissions.", ephemeral=True
                )
                return

            perms["members"].remove(member.id)
            save_multa_permissions(perms)
            await interaction.response.send_message(
                f"✅ Multa permissions revoked from {member.mention}.", ephemeral=True
            )

        elif role:
            if role.id not in perms.get("roles", []):
                await interaction.response.send_message(
                    f"❌ {role.mention} does not have multa permissions.", ephemeral=True
                )
                return

            perms["roles"].remove(role.id)
            save_multa_permissions(perms)
            await interaction.response.send_message(
                f"✅ Multa permissions revoked from {role.mention}.", ephemeral=True
            )

    except Exception as e:
        print(f"❌ Error in multa_perms_remove: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)


@multa_perms_group.command(name="list", description="Show all members/roles with multa permissions")
async def multa_perms_list(interaction: discord.Interaction):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        perms = load_multa_permissions()

        embed = discord.Embed(
            title="🔐 Multa Permissions",
            description="Members and roles authorized to use multa commands",
            color=discord.Color.blue(),
        )

        member_list = []
        for member_id in perms.get("members", []):
            member = interaction.guild.get_member(member_id)
            if member:
                member_list.append(member.mention)
            else:
                member_list.append(f"Unknown Member (ID: {member_id})")

        role_list = []
        for role_id in perms.get("roles", []):
            role = interaction.guild.get_role(role_id)
            if role:
                role_list.append(role.mention)
            else:
                role_list.append(f"Unknown Role (ID: {role_id})")

        embed.add_field(
            name="👥 Authorized Members",
            value="\n".join(member_list) if member_list else "None",
            inline=False,
        )

        embed.add_field(
            name="🎭 Authorized Roles",
            value="\n".join(role_list) if role_list else "None",
            inline=False,
        )

        embed.set_footer(
            text="Note: Administrators and Manager O Rebanho always have multa permissions"
        )

        await interaction.response.send_message(embed=embed, ephemeral=True)
    except Exception as e:
        print(f"❌ Error in multa_perms_list: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)


bot.tree.add_command(multa_perms_group)

# ================== NOVO COMANDO /regear-pay v11 ==================


# Modal for collecting items
class ItemsModal(discord.ui.Modal, title="Informe os itens"):
    items_input = discord.ui.TextInput(
        label="Itens (separados por vírgula)",
        style=discord.TextStyle.paragraph,
        placeholder="Ex: sword 5.1, t5 helmet, iron ore 10",
        required=True,
        max_length=1000,
    )

    def __init__(self, target_member: discord.Member, author_id: int):
        super().__init__()
        self.target_member = target_member
        self.author_id = author_id

    async def on_submit(self, interaction: discord.Interaction):
        try:
            await interaction.response.defer(ephemeral=True)
            items_str = self.items_input.value

            # Calculate prices
            quality_filter = None
            queries = [q.strip() for q in items_str.split(",") if q.strip()]
            results = []
            total_sum = 0
            not_found_items = []

            await interaction.followup.send(T("searching", percent=0), ephemeral=True)

            async with aiohttp.ClientSession() as session:
                for _index, item_str in enumerate(queries, start=1):
                    item_id, lang_used, qtd = parse_user_input(item_str)
                    if not item_id:
                        results.append(("-", item_str, "-", "-", 0, item_id, 0, qtd, None))
                        not_found_items.append(item_str)
                    else:
                        eq_ids = generate_equivalent_ids(item_id)
                        sell_orders = await get_sell_orders(
                            eq_ids, forced_quality=quality_filter, lang=CURRENT_LANGUAGE
                        )
                        if sell_orders:
                            city, quality_text, price, used_id, quality_number = min(
                                sell_orders, key=lambda x: x[2]
                            )
                            official_name = get_item_name_by_id(used_id, CURRENT_LANGUAGE)
                            tier_number = (
                                int(used_id[1]) if len(used_id) > 1 and used_id[1].isdigit() else 4
                            )
                            enchant_number = int(used_id.split("@")[1]) if "@" in used_id else 0
                            tier_enchant_str = f"{tier_number}.{enchant_number}"
                            icon = await fetch_icon(session, used_id, quality_number)
                            results.append(
                                (
                                    tier_enchant_str,
                                    official_name,
                                    quality_text,
                                    city,
                                    price,
                                    used_id,
                                    quality_number,
                                    qtd,
                                    icon,
                                )
                            )
                            total_sum += price * qtd
                        else:
                            results.append(("-", item_str, "-", "-", 0, item_id, 0, qtd, None))
                            not_found_items.append(item_str)

            loop = asyncio.get_running_loop()
            img = await loop.run_in_executor(
                None,
                lambda: create_price_image_with_icons_sync(
                    results, total_sum, lang=CURRENT_LANGUAGE
                ),
            )

            with BytesIO() as image_binary:
                img.save(image_binary, "PNG")
                image_binary.seek(0)
                image_bytes = image_binary.getvalue()

            discord_file = discord.File(BytesIO(image_bytes), filename="regear_pay.png")

            message_content = T("search_done", total=format_price(total_sum))

            # Add simple message for items not found (no suggestions)
            if not_found_items:
                suggestions_text = "\n\n⚠️ **Itens não encontrados:**\n"
                for item_str in not_found_items:
                    suggestions_text += f"❌ **{item_str}** - Item não encontrado. Verifique se escreveu o nome correto.\n"
                message_content += suggestions_text

            message_content += "\n\n" + T("regear_pay_deposit_question")

            # Ask if should deposit to balance
            deposit_view = DepositConfirmView(
                self.author_id, self.target_member, total_sum, image_bytes
            )
            await interaction.followup.send(
                content=message_content, file=discord_file, view=deposit_view, ephemeral=True
            )
        except Exception as e:
            print(f"❌ Error in ItemsModal.on_submit: {e}")
            await interaction.followup.send(f"❌ Erro ao processar itens: {e}", ephemeral=True)


# View for deposit confirmation (simplified - only Yes/No)
class DepositConfirmView(discord.ui.View):
    def __init__(
        self, author_id: int, target_member: discord.Member, total_sum: int, image_bytes: bytes
    ):
        super().__init__(timeout=120)
        self.author_id = author_id
        self.target_member = target_member
        self.total_sum = int(total_sum)
        self.image_bytes = image_bytes

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Sim", style=discord.ButtonStyle.green)
    async def deposit_yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            await interaction.response.defer(ephemeral=True)

            # Add balance
            add_balance(self.target_member.id, self.total_sum)

            # Send public message with image
            file_public = discord.File(BytesIO(self.image_bytes), filename="regear_pay.png")
            public_content = T(
                "regear_pay_full",
                member=self.target_member.mention,
                amount=format_price(self.total_sum),
            )

            await interaction.followup.send(
                content=public_content, file=file_public, ephemeral=False
            )

            if log_money_channel_id:
                canal = interaction.guild.get_channel(log_money_channel_id)
                if canal:
                    log_message = T(
                        "log_message_regear_pay_full",
                        author=interaction.user.mention,
                        amount=format_price(self.total_sum),
                        member=self.target_member.mention,
                    )
                    await canal.send(log_message)

            await interaction.followup.send(
                T("regear_pay_processed", status="deposited", member=self.target_member.mention),
                ephemeral=True,
            )

            self.stop()
        except Exception as e:
            print(f"❌ Error in DepositConfirmView.deposit_yes: {e}")
            await interaction.followup.send(f"❌ Erro ao depositar: {e}", ephemeral=True)

    @discord.ui.button(label="Não", style=discord.ButtonStyle.gray)
    async def deposit_no(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            await interaction.response.defer(ephemeral=True)

            # Don't add balance, just send message
            file_public = discord.File(BytesIO(self.image_bytes), filename="regear_pay.png")
            public_content = T(
                "regear_pay_full_no_deposit",
                member=self.target_member.mention,
                amount=format_price(self.total_sum),
            )

            await interaction.followup.send(
                content=public_content, file=file_public, ephemeral=False
            )

            if log_money_channel_id:
                canal = interaction.guild.get_channel(log_money_channel_id)
                if canal:
                    log_message = T(
                        "log_message_regear_pay_full_no_deposit",
                        author=interaction.user.mention,
                        amount=format_price(self.total_sum),
                        member=self.target_member.mention,
                    )
                    await canal.send(log_message)

            await interaction.followup.send(
                T(
                    "regear_pay_processed_no_deposit",
                    status="not deposited",
                    member=self.target_member.mention,
                ),
                ephemeral=True,
            )

            self.stop()
        except Exception as e:
            print(f"❌ Error in DepositConfirmView.deposit_no: {e}")
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


@bot.tree.command(
    name="regear-pay", description="Processa pagamento de regear (admin/Manager O Rebanho)"
)
@app_commands.describe(membro="Membro que receberá o pagamento")
async def regear_pay(interaction: discord.Interaction, membro: discord.Member):
    try:
        if not (
            interaction.user.guild_permissions.administrator
            or discord.utils.get(interaction.user.roles, name="Manager O Rebanho")
        ):
            await interaction.response.send_message(T("regear_pay_no_permission"), ephemeral=True)
            return

        # Open modal to collect items
        items_modal = ItemsModal(membro, interaction.user.id)
        await interaction.response.send_modal(items_modal)
    except Exception as e:
        print(f"❌ Error in regear_pay command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /bot-install command ----------------
class BotInstallConfirmView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=60)
        self.author_id = author_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild

        roles_config = {
            "⚔️ DPS": discord.Color.red(),
            "💚 Healer": discord.Color.green(),
            "🟡 Support": discord.Color.gold(),
            "🔵 Tank": discord.Color.blue(),
            "🐴 BM": discord.Color.light_grey(),
            "💣 Bomb": discord.Color.dark_theme(),
            "Manager O Rebanho": discord.Color.purple(),
        }

        created_roles = {}
        roles_count = 0

        for role_name, color in roles_config.items():
            role = discord.utils.get(guild.roles, name=role_name)
            if not role:
                role = await guild.create_role(name=role_name, color=color)
                roles_count += 1
            created_roles[role_name] = role

        category = discord.utils.get(guild.categories, name="Bank")
        if not category:
            category = await guild.create_category("Bank")

        channels_config = {
            "⚔️-regear-dps": "⚔️ DPS",
            "💚-regear-healer": "💚 Healer",
            "🟡-regear-support": "🟡 Support",
            "🔵-regear-tank": "🔵 Tank",
            "🐴-regear-bm": "🐴 BM",
            "💣-regear-bomb": "💣 Bomb",
            "💸-multas": None,
            "📊-balance-checker": None,
            "💰-log-money": None,
        }

        channels_count = 0
        for channel_name, role_name in channels_config.items():
            existing_channel = discord.utils.get(guild.text_channels, name=channel_name)
            if not existing_channel:
                overwrites = {guild.default_role: discord.PermissionOverwrite(view_channel=False)}
                if role_name:
                    overwrites[created_roles[role_name]] = discord.PermissionOverwrite(
                        view_channel=True
                    )
                else:
                    overwrites[guild.default_role] = discord.PermissionOverwrite(view_channel=True)
                new_channel = await category.create_text_channel(
                    channel_name, overwrites=overwrites
                )
                channels_count += 1

                if channel_name == "💰-log-money":
                    global log_money_channel_id
                    log_money_channel_id = new_channel.id

        # Auto-setup role selection channel after installing everything
        await auto_setup_role_selection()

        await interaction.followup.send(
            T("bot_install_confirm", roles_count=roles_count, channels_count=channels_count),
            ephemeral=True,
        )
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.red)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(T("bot_install_cancelled"), ephemeral=True)
        self.stop()


@bot.tree.command(name="bot-install", description="Install all bot roles and channels (Owner only)")
async def bot_install(interaction: discord.Interaction):
    try:
        if interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message(T("only_owner_permission"), ephemeral=True)
            return

        view = BotInstallConfirmView(author_id=interaction.user.id)
        await interaction.response.send_message(T("bot_install_warning"), view=view, ephemeral=True)
    except Exception as e:
        print(f"❌ Error in bot_install command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- /bot-delete command ----------------
class BotDeleteConfirmView(discord.ui.View):
    def __init__(self, author_id: int):
        super().__init__(timeout=60)
        self.author_id = author_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                T("only_command_author_buttons"), ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild

        roles_to_delete = [
            "⚔️ DPS",
            "💚 Healer",
            "🟡 Support",
            "🔵 Tank",
            "🐴 BM",
            "💣 Bomb",
            "Manager O Rebanho",
            "Multado",
        ]
        channels_to_delete = [
            "⚔️-regear-dps",
            "💚-regear-healer",
            "🟡-regear-support",
            "🔵-regear-tank",
            "🐴-regear-bm",
            "💣-regear-bomb",
            "💸-multas",
            "📊-balance-checker",
            "💰-log-money",
        ]

        roles_count = 0
        for role_name in roles_to_delete:
            role = discord.utils.get(guild.roles, name=role_name)
            if role:
                try:
                    await role.delete()
                    roles_count += 1
                except Exception as e:
                    print(f"Error deleting role {role_name}: {e}")

        channels_count = 0
        for channel_name in channels_to_delete:
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            if channel:
                try:
                    await channel.delete()
                    channels_count += 1
                except Exception as e:
                    print(f"Error deleting channel {channel_name}: {e}")

        category = discord.utils.get(guild.categories, name="Bank")
        if category:
            try:
                await category.delete()
            except Exception as e:
                print(f"Error deleting category Bank: {e}")

        await interaction.followup.send(
            T("bot_delete_confirm", roles_count=roles_count, channels_count=channels_count),
            ephemeral=True,
        )
        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.gray)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(T("bot_delete_cancelled"), ephemeral=True)
        self.stop()


@bot.tree.command(name="bot-delete", description="Delete all bot roles and channels (Owner only)")
async def bot_delete(interaction: discord.Interaction):
    try:
        if interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message(T("only_owner_permission"), ephemeral=True)
            return

        view = BotDeleteConfirmView(author_id=interaction.user.id)
        await interaction.response.send_message(T("bot_delete_warning"), view=view, ephemeral=True)
    except Exception as e:
        print(f"❌ Error in bot_delete command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- ROLE SELECTION COMMAND ----------------
@bot.tree.command(
    name="setup-roles", description="Setup role selection channel with buttons (Admin only)"
)
async def setup_roles(interaction: discord.Interaction):
    try:
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message(T("no_permission"), ephemeral=True)
            return

        global role_selection_message_id, role_selection_channel_id

        channel_name = "🎭select-your-role"
        channel = discord.utils.get(interaction.guild.text_channels, name=channel_name)

        if not channel:
            channel = await interaction.guild.create_text_channel(channel_name)

        embed = discord.Embed(
            title=T("role_select_button_title"),
            description=T("role_select_button_desc"),
            color=discord.Color.blue(),
        )

        description_lines = []
        for emoji, role_name in ROLE_EMOJI_MAPPING.items():
            role = discord.utils.get(interaction.guild.roles, name=role_name)
            if role:
                description_lines.append(f"{emoji} {role.mention}")
            else:
                description_lines.append(f"{emoji} @{role_name}")

        embed.add_field(name="Available Roles", value="\n".join(description_lines), inline=False)

        view = RoleSelectionView()
        message = await channel.send(embed=embed, view=view)

        role_selection_message_id = message.id
        role_selection_channel_id = channel.id

        save_role_selection_data(message.id, channel.id)

        await interaction.response.send_message(
            T("setup_roles_channel_created", channel=channel.mention), ephemeral=True
        )

        print(f"✅ Button-based role selection setup completed in {channel.name}")

    except Exception as e:
        print(f"❌ Error in setup-roles command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
        else:
            await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


# ---------------- HOW-TO-USE DOCUMENTATION COMMAND ----------------
class HowToUseLanguageSelect(discord.ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=label, value=code) for code, label in LANG_OPTIONS]
        super().__init__(
            placeholder="Select documentation language...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        try:
            # CRITICAL: Defer immediately to prevent interaction timeout (3 seconds)
            await interaction.response.defer(ephemeral=True)

            global CURRENT_LANGUAGE
            selected_lang = self.values[0]

            # Create or find the documentation channel
            channel_name = "📖how-to-use"
            channel = discord.utils.get(interaction.guild.text_channels, name=channel_name)

            if not channel:
                # Create the channel
                channel = await interaction.guild.create_text_channel(channel_name)
            else:
                # Delete all previous messages
                async for message in channel.history(limit=100):
                    await message.delete()

            # Generate documentation in the selected language
            # Temporarily set language for documentation generation
            original_lang = CURRENT_LANGUAGE
            CURRENT_LANGUAGE = selected_lang

            # Command documentation data with translated descriptions
            commands_doc = {
                "bot-language": {
                    "syntax": "/bot-language",
                    "description": T("cmd_bot_language_desc"),
                    "permission": "Everyone",
                    "example": "Use the dropdown to select your preferred language",
                },
                "balance-check": {
                    "syntax": "/balance-check [member]",
                    "description": T("cmd_balance_check_desc"),
                    "permission": "Everyone",
                    "example": "/balance-check @user or /balance-check",
                },
                "lb": {
                    "syntax": "/lb",
                    "description": T("cmd_lb_desc"),
                    "permission": "Everyone",
                    "example": "/lb",
                },
                "set-log-money": {
                    "syntax": "/set-log-money <channel>",
                    "description": T("cmd_set_log_money_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/set-log-money #logs",
                },
                "balance-add": {
                    "syntax": "/balance-add <member> <amount>",
                    "description": T("cmd_balance_add_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/balance-add @user 1000",
                },
                "balance-remove": {
                    "syntax": "/balance-remove <member> <amount>",
                    "description": T("cmd_balance_remove_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/balance-remove @user 500",
                },
                "balance-reset": {
                    "syntax": "/balance-reset",
                    "description": T("cmd_balance_reset_desc"),
                    "permission": "Server Owner",
                    "example": "/balance-reset",
                },
                "bot-install": {
                    "syntax": "/bot-install",
                    "description": T("cmd_bot_install_desc"),
                    "permission": "Server Owner",
                    "example": "/bot-install",
                },
                "bot-delete": {
                    "syntax": "/bot-delete",
                    "description": T("cmd_bot_delete_desc"),
                    "permission": "Server Owner",
                    "example": "/bot-delete",
                },
                "build-price": {
                    "syntax": "/build-price <items> [quality]",
                    "description": T("cmd_build_price_desc"),
                    "permission": "Everyone",
                    "example": "/build-price 'INFINITY BLADE 8.1 2'",
                },
                "regear-post": {
                    "syntax": "/regear-post <role> <topic> [note]",
                    "description": T("cmd_regear_post_desc"),
                    "permission": "Role Members",
                    "example": "/regear-post dps 'CTA Avalon' note: 'Need full set'",
                },
                "regear-pay": {
                    "syntax": "/regear-pay <member>",
                    "description": T("cmd_regear_pay_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/regear-pay @user (then add items like: INFINITY BLADE 8.1 2)",
                },
                "cta-open": {
                    "syntax": "/cta-open <date> <time>",
                    "description": T("cmd_cta_open_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/cta-open 25/12/2024 20:00",
                },
                "cta-close": {
                    "syntax": "/cta-close <date> <time>",
                    "description": T("cmd_cta_close_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/cta-close 25/12/2024 20:00",
                },
                "multa-add": {
                    "syntax": "/multa-add <member> <amount> <reason>",
                    "description": T("cmd_multa_add_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/multa-add @user 500 'Late to CTA'",
                },
                "multa-remove": {
                    "syntax": "/multa-remove <member> <amount> <reason>",
                    "description": T("cmd_multa_remove_desc"),
                    "permission": "Admin/Manager O Rebanho",
                    "example": "/multa-remove @user 500 'Fine cancelled'",
                },
            }

            # Post documentation
            for cmd_name, cmd_info in commands_doc.items():
                embed = discord.Embed(title=f"/{cmd_name}", color=discord.Color.blue())
                embed.add_field(
                    name=T("doc_field_syntax"), value=f"`{cmd_info['syntax']}`", inline=False
                )
                embed.add_field(
                    name=T("doc_field_description"), value=cmd_info["description"], inline=False
                )
                embed.add_field(
                    name=T("doc_field_permission"), value=cmd_info["permission"], inline=False
                )
                if cmd_info.get("example"):
                    embed.add_field(
                        name=T("doc_field_example"), value=f"`{cmd_info['example']}`", inline=False
                    )

                await channel.send(embed=embed)

            # Add the update message using translated text
            await channel.send(T("doc_update_message"))

            # Restore original language
            CURRENT_LANGUAGE = original_lang

            # Use followup since we deferred earlier
            await interaction.followup.send(
                f"✅ Documentation created in {channel.mention} ({dict(LANG_OPTIONS).get(selected_lang, selected_lang)})",
                ephemeral=True,
            )

        except Exception as e:
            print(f"❌ Error in HowToUseLanguageSelect callback: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)
            else:
                await interaction.followup.send(f"❌ Erro: {e}", ephemeral=True)


class HowToUseLanguageView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(HowToUseLanguageSelect())


@bot.tree.command(name="how-to-use", description="Generate bot documentation in your language")
async def how_to_use(interaction: discord.Interaction):
    try:
        view = HowToUseLanguageView()
        # Use translation key
        await interaction.response.send_message(
            T("how_to_use_select_lang"), view=view, ephemeral=True
        )
    except Exception as e:
        print(f"❌ Error in how-to-use command: {e}")
        if not interaction.response.is_done():
            await interaction.response.send_message(f"❌ Erro: {e}", ephemeral=True)


# ---------------- STARTUP ----------------
async def main():
    if TOKEN is None or TOKEN == "":
        print("❌ ERROR: DISCORD_BOT_TOKEN environment variable is not set!")
        print("Please set the DISCORD_BOT_TOKEN secret in your Replit environment.")
        print("Exiting...")
        return

    await load_items()
    await bot.start(TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Exiting...")
