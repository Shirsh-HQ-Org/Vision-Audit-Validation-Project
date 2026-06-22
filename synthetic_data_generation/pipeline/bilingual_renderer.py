"""
Bilingual & Script Mixing Module - Handles multilingual document content.

Provides:
- Hindi-English mixing patterns
- Mixed numeral systems (Hindi १२३)
- Transliterated names
- Regional unit names
- Bilingual stamps and headers
- Script-aware font switching

Tools: Jinja, Faker, fontTools, Unicode handling
"""

import random
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union


class Script(Enum):
    """Indian scripts supported."""

    LATIN = "latin"
    DEVANAGARI = "devanagari"
    TAMIL = "tamil"
    TELUGU = "telugu"
    KANNADA = "kannada"
    MALAYALAM = "malayalam"
    BENGALI = "bengali"
    GUJARATI = "gujarati"
    GURMUKHI = "gurmukhi"
    ARABIC = "arabic"


class MixingPattern(Enum):
    """Patterns for script mixing."""

    ENGLISH_ONLY = "english_only"
    REGIONAL_ONLY = "regional_only"
    HEADERS_REGIONAL = "headers_regional"
    CONTENT_MIXED = "content_mixed"
    AMOUNTS_REGIONAL = "amounts_regional"
    BILINGUAL_PARALLEL = "bilingual_parallel"


@dataclass
class BilingualConfig:
    """Configuration for bilingual rendering."""

    primary_script: Script = Script.LATIN
    secondary_script: Optional[Script] = Script.DEVANAGARI

    mixing_pattern: MixingPattern = MixingPattern.CONTENT_MIXED
    regional_numeral_probability: float = 0.1
    transliteration_probability: float = 0.3

    regional_headers: bool = True
    regional_amounts_in_words: bool = True

    seed: Optional[int] = None


class NumeralConverter:
    """Converts between numeral systems."""

    NUMERAL_MAPS: Dict[Script, Dict[str, str]] = {
        Script.DEVANAGARI: {
            "0": "०",
            "1": "१",
            "2": "२",
            "3": "३",
            "4": "४",
            "5": "५",
            "6": "६",
            "7": "७",
            "8": "८",
            "9": "९",
        },
        Script.TAMIL: {
            "0": "௦",
            "1": "௧",
            "2": "௨",
            "3": "௩",
            "4": "௪",
            "5": "௫",
            "6": "௬",
            "7": "௭",
            "8": "௮",
            "9": "௯",
        },
        Script.TELUGU: {
            "0": "౦",
            "1": "౧",
            "2": "౨",
            "3": "౩",
            "4": "౪",
            "5": "౫",
            "6": "౬",
            "7": "౭",
            "8": "౮",
            "9": "౯",
        },
        Script.KANNADA: {
            "0": "೦",
            "1": "೧",
            "2": "೨",
            "3": "೩",
            "4": "೪",
            "5": "೫",
            "6": "೬",
            "7": "೭",
            "8": "೮",
            "9": "೯",
        },
        Script.BENGALI: {
            "0": "০",
            "1": "১",
            "2": "২",
            "3": "৩",
            "4": "৪",
            "5": "৫",
            "6": "৬",
            "7": "৭",
            "8": "৮",
            "9": "৯",
        },
        Script.GUJARATI: {
            "0": "૦",
            "1": "૧",
            "2": "૨",
            "3": "૩",
            "4": "૪",
            "5": "૫",
            "6": "૬",
            "7": "૭",
            "8": "૮",
            "9": "૯",
        },
        Script.GURMUKHI: {
            "0": "੦",
            "1": "੧",
            "2": "੨",
            "3": "੩",
            "4": "੪",
            "5": "੫",
            "6": "੬",
            "7": "੭",
            "8": "੮",
            "9": "੯",
        },
    }

    @classmethod
    def convert(cls, number_str: str, script: Script) -> str:
        """Convert Latin numerals to regional script."""
        if script not in cls.NUMERAL_MAPS:
            return number_str

        numeral_map = cls.NUMERAL_MAPS[script]
        result = ""
        for char in str(number_str):
            result += numeral_map.get(char, char)
        return result

    @classmethod
    def to_latin(cls, number_str: str) -> str:
        """Convert regional numerals back to Latin."""
        for script_map in cls.NUMERAL_MAPS.values():
            reverse_map = {v: k for k, v in script_map.items()}
            for regional, latin in reverse_map.items():
                number_str = number_str.replace(regional, latin)
        return number_str


class AmountInWords:
    """Converts amounts to words in different languages."""

    HINDI_ONES = [
        "",
        "एक",
        "दो",
        "तीन",
        "चार",
        "पांच",
        "छह",
        "सात",
        "आठ",
        "नौ",
        "दस",
        "ग्यारह",
        "बारह",
        "तेरह",
        "चौदह",
        "पंद्रह",
        "सोलह",
        "सत्रह",
        "अठारह",
        "उन्नीस",
    ]

    HINDI_TENS = ["", "दस", "बीस", "तीस", "चालीस", "पचास", "साठ", "सत्तर", "अस्सी", "नब्बे"]

    ENGLISH_ONES = [
        "",
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Ten",
        "Eleven",
        "Twelve",
        "Thirteen",
        "Fourteen",
        "Fifteen",
        "Sixteen",
        "Seventeen",
        "Eighteen",
        "Nineteen",
    ]

    ENGLISH_TENS = ["", "Ten", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    @classmethod
    def to_hindi_words(cls, amount: float) -> str:
        """Convert amount to Hindi words (Indian numbering system)."""
        if amount == 0:
            return "शून्य रुपये"

        rupees = int(amount)
        paise = int((amount - rupees) * 100)

        result = cls._hindi_number_to_words(rupees) + " रुपये"

        if paise > 0:
            result += " और " + cls._hindi_number_to_words(paise) + " पैसे"

        return result

    @classmethod
    def _hindi_number_to_words(cls, n: int) -> str:
        """Convert number to Hindi words."""
        if n == 0:
            return "शून्य"

        if n < 20:
            return cls.HINDI_ONES[n]

        if n < 100:
            tens = n // 10
            ones = n % 10
            if ones == 0:
                return cls.HINDI_TENS[tens]
            return cls.HINDI_TENS[tens] + " " + cls.HINDI_ONES[ones]

        if n < 1000:
            hundreds = n // 100
            remainder = n % 100
            result = cls.HINDI_ONES[hundreds] + " सौ"
            if remainder:
                result += " " + cls._hindi_number_to_words(remainder)
            return result

        if n < 100000:
            thousands = n // 1000
            remainder = n % 1000
            result = cls._hindi_number_to_words(thousands) + " हज़ार"
            if remainder:
                result += " " + cls._hindi_number_to_words(remainder)
            return result

        if n < 10000000:
            lakhs = n // 100000
            remainder = n % 100000
            result = cls._hindi_number_to_words(lakhs) + " लाख"
            if remainder:
                result += " " + cls._hindi_number_to_words(remainder)
            return result

        crores = n // 10000000
        remainder = n % 10000000
        result = cls._hindi_number_to_words(crores) + " करोड़"
        if remainder:
            result += " " + cls._hindi_number_to_words(remainder)
        return result

    @classmethod
    def to_english_words(cls, amount: float) -> str:
        """Convert amount to English words (Indian numbering system)."""
        if amount == 0:
            return "Zero Rupees"

        rupees = int(amount)
        paise = int((amount - rupees) * 100)

        result = cls._english_number_to_words(rupees) + " Rupees"

        if paise > 0:
            result += " and " + cls._english_number_to_words(paise) + " Paise"

        result += " Only"

        return result

    @classmethod
    def _english_number_to_words(cls, n: int) -> str:
        """Convert number to English words."""
        if n == 0:
            return "Zero"

        if n < 20:
            return cls.ENGLISH_ONES[n]

        if n < 100:
            tens = n // 10
            ones = n % 10
            if ones == 0:
                return cls.ENGLISH_TENS[tens]
            return cls.ENGLISH_TENS[tens] + " " + cls.ENGLISH_ONES[ones]

        if n < 1000:
            hundreds = n // 100
            remainder = n % 100
            result = cls.ENGLISH_ONES[hundreds] + " Hundred"
            if remainder:
                result += " " + cls._english_number_to_words(remainder)
            return result

        if n < 100000:
            thousands = n // 1000
            remainder = n % 1000
            result = cls._english_number_to_words(thousands) + " Thousand"
            if remainder:
                result += " " + cls._english_number_to_words(remainder)
            return result

        if n < 10000000:
            lakhs = n // 100000
            remainder = n % 100000
            result = cls._english_number_to_words(lakhs) + " Lakh"
            if remainder:
                result += " " + cls._english_number_to_words(remainder)
            return result

        crores = n // 10000000
        remainder = n % 10000000
        result = cls._english_number_to_words(crores) + " Crore"
        if remainder:
            result += " " + cls._english_number_to_words(remainder)
        return result


class RegionalVocabulary:
    """Regional language vocabulary for documents."""

    DOCUMENT_TERMS: Dict[str, Dict[str, str]] = {
        "invoice": {
            "hindi": "बीजक / चालान",
            "tamil": "விலைப்பட்டியல்",
            "telugu": "ఇన్వాయిస్",
            "kannada": "ಇನ್ವಾಯ್ಸ್",
            "gujarati": "ઇન્વોઇસ",
            "marathi": "बीजक",
        },
        "date": {
            "hindi": "दिनांक",
            "tamil": "தேதி",
            "telugu": "తేదీ",
            "kannada": "ದಿನಾಂಕ",
            "gujarati": "તારીખ",
            "marathi": "दिनांक",
        },
        "total": {
            "hindi": "कुल",
            "tamil": "மொத்தம்",
            "telugu": "మొత్తం",
            "kannada": "ಒಟ್ಟು",
            "gujarati": "કુલ",
            "marathi": "एकूण",
        },
        "amount": {
            "hindi": "राशि",
            "tamil": "தொகை",
            "telugu": "మొత్తం",
            "kannada": "ಮೊತ್ತ",
            "gujarati": "રકમ",
            "marathi": "रक्कम",
        },
        "quantity": {
            "hindi": "मात्रा",
            "tamil": "அளவு",
            "telugu": "పరిమాణం",
            "kannada": "ಪ್ರಮಾಣ",
            "gujarati": "જથ્થો",
            "marathi": "प्रमाण",
        },
        "tax": {
            "hindi": "कर",
            "tamil": "வரி",
            "telugu": "పన్ను",
            "kannada": "ತೆರಿಗೆ",
            "gujarati": "કર",
            "marathi": "कर",
        },
        "received": {
            "hindi": "प्राप्त",
            "tamil": "பெறப்பட்டது",
            "telugu": "అందుకున్నది",
            "kannada": "ಸ್ವೀಕರಿಸಿದ್ದಾರೆ",
            "gujarati": "પ્રાપ્ત",
            "marathi": "प्राप्त",
        },
        "signature": {
            "hindi": "हस्ताक्षर",
            "tamil": "கையொப்பம்",
            "telugu": "సంతకం",
            "kannada": "ಸಹಿ",
            "gujarati": "સહી",
            "marathi": "स्वाक्षरी",
        },
    }

    UNITS: Dict[str, Dict[str, str]] = {
        "kg": {
            "hindi": "किलो",
            "full_hindi": "किलोग्राम",
            "marathi": "किलो",
        },
        "pieces": {
            "hindi": "नग",
            "marathi": "नग",
            "gujarati": "નંગ",
        },
        "dozen": {
            "hindi": "दर्जन",
            "marathi": "डझन",
        },
        "quintal": {
            "hindi": "क्विंटल",
            "marathi": "क्विंटल",
        },
        "maund": {
            "hindi": "मण",
            "gujarati": "મણ",
        },
        "seer": {
            "hindi": "सेर",
            "marathi": "शेर",
        },
        "tola": {
            "hindi": "तोला",
            "gujarati": "તોલા",
        },
    }

    @classmethod
    def get_term(cls, english_term: str, language: str) -> str:
        """Get regional translation of a term."""
        term_dict = cls.DOCUMENT_TERMS.get(english_term.lower(), {})
        return term_dict.get(language, english_term)

    @classmethod
    def get_unit(cls, english_unit: str, language: str) -> str:
        """Get regional translation of a unit."""
        unit_dict = cls.UNITS.get(english_unit.lower(), {})
        return unit_dict.get(language, english_unit)


class BilingualTextGenerator:
    """Generates bilingual text content."""

    def __init__(self, config: Optional[BilingualConfig] = None):
        self.config = config or BilingualConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def create_bilingual_header(self, english_text: str, language: str = "hindi") -> str:
        """Create bilingual header text."""
        regional = RegionalVocabulary.get_term(english_text, language)

        if self.config.mixing_pattern == MixingPattern.BILINGUAL_PARALLEL:
            return f"{english_text} / {regional}"
        elif self.config.mixing_pattern == MixingPattern.HEADERS_REGIONAL:
            return regional
        else:
            return english_text

    def format_amount_bilingual(self, amount: float, include_words: bool = True, language: str = "hindi") -> Dict[str, str]:
        """Format amount with bilingual representation."""
        result = {
            "numeric_latin": f"₹ {amount:,.2f}",
            "numeric_regional": None,
            "words_english": None,
            "words_regional": None,
        }

        if random.random() < self.config.regional_numeral_probability:
            script_map = {
                "hindi": Script.DEVANAGARI,
                "tamil": Script.TAMIL,
                "telugu": Script.TELUGU,
                "kannada": Script.KANNADA,
                "bengali": Script.BENGALI,
                "gujarati": Script.GUJARATI,
                "punjabi": Script.GURMUKHI,
            }
            script = script_map.get(language, Script.DEVANAGARI)
            regional_num = NumeralConverter.convert(f"{amount:,.2f}", script)
            result["numeric_regional"] = f"₹ {regional_num}"

        if include_words:
            result["words_english"] = AmountInWords.to_english_words(amount)

            if self.config.regional_amounts_in_words and language == "hindi":
                result["words_regional"] = AmountInWords.to_hindi_words(amount)

        return result

    def transliterate_name(self, name: str, to_script: Script = Script.DEVANAGARI) -> str:
        """Transliterate a name to regional script (basic)."""
        if to_script != Script.DEVANAGARI:
            return name

        transliteration_map = {
            "a": "अ",
            "aa": "आ",
            "i": "इ",
            "ee": "ई",
            "u": "उ",
            "oo": "ऊ",
            "e": "ए",
            "ai": "ऐ",
            "o": "ओ",
            "au": "औ",
            "k": "क",
            "kh": "ख",
            "g": "ग",
            "gh": "घ",
            "ch": "च",
            "chh": "छ",
            "j": "ज",
            "jh": "झ",
            "t": "त",
            "th": "थ",
            "d": "द",
            "dh": "ध",
            "n": "न",
            "p": "प",
            "ph": "फ",
            "b": "ब",
            "bh": "भ",
            "m": "म",
            "y": "य",
            "r": "र",
            "l": "ल",
            "v": "व",
            "w": "व",
            "sh": "श",
            "s": "स",
            "h": "ह",
        }

        name_lower = name.lower()

        for eng, dev in sorted(transliteration_map.items(), key=lambda x: -len(x[0])):
            name_lower = name_lower.replace(eng, dev)

        return name_lower

    def create_mixed_content_line(self, english_text: str, language: str = "hindi", mixing_level: float = 0.3) -> str:
        """Create a line with mixed script content."""
        if random.random() > mixing_level:
            return english_text

        words = english_text.split()
        result_words = []

        for word in words:
            if random.random() < 0.3:
                regional = RegionalVocabulary.get_term(word, language)
                if regional != word:
                    result_words.append(regional)
                else:
                    result_words.append(word)
            else:
                result_words.append(word)

        return " ".join(result_words)


class BilingualDocumentRenderer:
    """
    Renders bilingual document content.

    Handles font switching, layout for mixed scripts,
    and proper Unicode rendering.
    """

    def __init__(self, config: Optional[BilingualConfig] = None):
        self.config = config or BilingualConfig()
        self.text_generator = BilingualTextGenerator(config)

    def render_invoice_header(self, company_name: str, language: str = "hindi") -> Dict[str, Any]:
        """Render bilingual invoice header."""
        header = {
            "title_english": "TAX INVOICE",
            "title_regional": self.text_generator.create_bilingual_header("invoice", language),
            "company_name_english": company_name,
            "company_name_regional": None,
        }

        if random.random() < self.config.transliteration_probability:
            header["company_name_regional"] = self.text_generator.transliterate_name(
                company_name, Script.DEVANAGARI if language == "hindi" else Script.LATIN
            )

        return header

    def render_field_labels(self, fields: List[str], language: str = "hindi") -> Dict[str, Dict[str, str]]:
        """Render field labels in both languages."""
        result = {}

        for field in fields:
            result[field] = {
                "english": field.replace("_", " ").title(),
                "regional": RegionalVocabulary.get_term(field, language),
            }

        return result

    def render_line_item(self, description: str, quantity: float, unit: str, rate: float, amount: float, language: str = "hindi") -> Dict[str, Any]:
        """Render a line item with bilingual content."""
        return {
            "description": description,
            "description_regional": self.text_generator.create_mixed_content_line(description, language, mixing_level=0.2)
            if random.random() < self.config.transliteration_probability
            else None,
            "quantity": quantity,
            "unit_english": unit,
            "unit_regional": RegionalVocabulary.get_unit(unit, language),
            "rate": rate,
            "amount": amount,
            "amount_formatted": self.text_generator.format_amount_bilingual(amount, include_words=False, language=language),
        }

    def render_totals_section(self, subtotal: float, tax_amount: float, total: float, language: str = "hindi") -> Dict[str, Any]:
        """Render totals section with bilingual representation."""
        return {
            "subtotal": {
                "label_english": "Sub Total",
                "label_regional": RegionalVocabulary.get_term("total", language) + " (उप)",
                **self.text_generator.format_amount_bilingual(subtotal, False, language),
            },
            "tax": {
                "label_english": "Tax",
                "label_regional": RegionalVocabulary.get_term("tax", language),
                **self.text_generator.format_amount_bilingual(tax_amount, False, language),
            },
            "total": {
                "label_english": "Total",
                "label_regional": RegionalVocabulary.get_term("total", language),
                **self.text_generator.format_amount_bilingual(total, True, language),
            },
        }

    def get_font_requirements(self, language: str) -> Dict[str, Any]:
        """Get font requirements for rendering."""
        font_families = {
            "hindi": {
                "primary": ["Mangal", "Nirmala UI", "Arial Unicode MS"],
                "fallback": ["DejaVu Sans"],
                "script": "Devanagari",
            },
            "tamil": {
                "primary": ["Latha", "Nirmala UI", "Arial Unicode MS"],
                "fallback": ["DejaVu Sans"],
                "script": "Tamil",
            },
            "telugu": {
                "primary": ["Gautami", "Nirmala UI", "Arial Unicode MS"],
                "fallback": ["DejaVu Sans"],
                "script": "Telugu",
            },
            "kannada": {
                "primary": ["Tunga", "Nirmala UI", "Arial Unicode MS"],
                "fallback": ["DejaVu Sans"],
                "script": "Kannada",
            },
            "gujarati": {
                "primary": ["Shruti", "Nirmala UI", "Arial Unicode MS"],
                "fallback": ["DejaVu Sans"],
                "script": "Gujarati",
            },
            "bengali": {
                "primary": ["Vrinda", "Nirmala UI", "Arial Unicode MS"],
                "fallback": ["DejaVu Sans"],
                "script": "Bengali",
            },
        }

        return font_families.get(
            language,
            {
                "primary": ["Arial", "Helvetica"],
                "fallback": ["DejaVu Sans"],
                "script": "Latin",
            },
        )


class BilingualFactory:
    """Factory for common bilingual rendering scenarios."""

    @staticmethod
    def create_hindi_english_invoice_content(company_name: str, invoice_data: Dict[str, Any], seed: Optional[int] = None) -> Dict[str, Any]:
        """Create complete Hindi-English bilingual invoice content."""
        config = BilingualConfig(
            secondary_script=Script.DEVANAGARI,
            mixing_pattern=MixingPattern.CONTENT_MIXED,
            regional_amounts_in_words=True,
            seed=seed,
        )

        renderer = BilingualDocumentRenderer(config)

        header = renderer.render_invoice_header(company_name, "hindi")

        fields = ["date", "invoice", "quantity", "amount", "total", "tax"]
        labels = renderer.render_field_labels(fields, "hindi")

        totals = renderer.render_totals_section(invoice_data.get("subtotal", 0), invoice_data.get("tax", 0), invoice_data.get("total", 0), "hindi")

        return {
            "header": header,
            "labels": labels,
            "totals": totals,
            "fonts": renderer.get_font_requirements("hindi"),
            "language": "hindi",
            "script": "Devanagari",
        }
