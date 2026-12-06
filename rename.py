
import re
import pycountry
from babel import Locale

RU = Locale.parse("ru")

SPECIAL_PATTERNS = [
    r"\bmlte\b",
    r"\blte\b",
    r"обход\w*",
    r"\bбс\b",
    r"бел\w*\s+списк\w*",
    r"для\s+улиц\w*",
]

def find_flag(text):
    match = re.match(r"^([\U0001F1E6-\U0001F1FF]{2})", text)
    if not match:
        return None

    flag = match.group(1)
    code = "".join(
        chr(ord(char) - 0x1F1E6 + ord("A"))
        for char in flag
    )

    country = pycountry.countries.get(alpha_2=code)
    return code if country else None


def is_special(text):
    return any(
        re.search(pattern, text, re.IGNORECASE)
        for pattern in SPECIAL_PATTERNS
    )


def country_name(code):
    return RU.territories.get(code, code)


def rename_name(name, source):
    name = str(name).strip()

    if "автовыбор" in name.lower():
        return "⚡ Автовыбор"

    if is_special(name):
        return "🇪🇺LTE"

    code = find_flag(name)

    if not code:
        return name

    flag = "".join(
        chr(0x1F1E6 + ord(char) - ord("A"))
        for char in code
    )

    return f"{flag}{country_name(code)} | {source}"
    
