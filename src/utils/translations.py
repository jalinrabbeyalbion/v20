"""
Translation and internationalization utilities
"""

import os
import json
from typing import Any, Dict
from PIL import ImageFont


class Translator:
    """Manages translations and language settings"""

    def __init__(self):
        self.current_language = "EN-US"
        self.translations: Dict[str, Any] = {}
        self._load_translations()

    def _load_translations(self) -> None:
        """Load translations from JSON file"""
        file_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "bot-language",
            "translations.json",
        )
        with open(file_path, "r", encoding="utf-8") as f:
            self.translations = json.load(f)

    def set_language(self, language_code: str) -> None:
        """Set the current language"""
        self.current_language = language_code

    def get(self, key: str, **kwargs) -> Any:
        """
        Get translated string for the current language

        Args:
            key: Translation key
            **kwargs: Format parameters

        Returns:
            Translated and formatted string
        """
        lang_map = self.translations.get(
            self.current_language, self.translations.get("EN-US", {})
        )
        val = lang_map.get(key, self.translations.get("EN-US", {}).get(key, key))

        if isinstance(val, str):
            try:
                return val.format(**kwargs)
            except Exception:
                return val
        return val

    def get_headers(self):
        """Get translated headers"""
        return self.get("headers")

    def get_quality_translation(self, quality_number: int) -> str:
        """Get quality name translation"""
        qualities = self.translations.get(
            self.current_language, self.translations["EN-US"]
        ).get("qualities", {})
        return qualities.get(str(int(quality_number)), str(quality_number))

    def get_quality_choices(self):
        """Get quality choices for Discord autocomplete"""
        from discord import app_commands

        qualities = self.translations.get(
            self.current_language, self.translations["EN-US"]
        ).get("qualities", {})
        return [
            app_commands.Choice(name=name, value=str(num))
            for num, name in qualities.items()
            if int(num) > 1
        ]


def get_font_for_language(lang_code: str, size: int = 20):
    """
    Get appropriate font for the given language code

    Args:
        lang_code: Language code (e.g., "EN-US", "JA-JP")
        size: Font size in pixels

    Returns:
        PIL ImageFont object
    """
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
