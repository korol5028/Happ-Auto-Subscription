
import json
import re
import sys
from pathlib import Path

import pycountry

RU_COUNTRIES = {
    "россия": "RU",
    "сша": "US",
    "германия": "DE",
    "швейцария": "CH",
    "нидерланды": "NL",
    "франция": "FR",
    "финляндия": "FI",
    "польша": "PL",
    "швеция": "SE",
    "япония": "JP",
    "сингапур": "SG",
    "турция": "TR",
    "италия": "IT",
    "испания": "ES",
    "британия": "GB",
    "великобритания": "GB",
    "канада": "CA",
    "австралия": "AU",
    "бразилия": "BR",
    "австрия": "AT",
    "бельгия": "BE",
    "чехия": "CZ",
    "норвегия": "NO",
    "дания": "DK",
    "эстония": "EE",
    "латвия": "LV",
    "литва": "LT",
    "украина": "UA",
    "казахстан": "KZ",
    "румыния": "RO",
    "болгария": "BG",
    "португалия": "PT",
    "греция": "GR",
    "ирландия": "IE",
    "исландия": "IS",
    "южная корея": "KR",
    "корея": "KR",
    "гонконг": "HK",
    "тайвань": "TW",
    "индия": "IN",
    "индонезия": "ID",
    "малайзия": "MY",
    "таиланд": "TH",
    "вьетнам": "VN",
    "мексика": "MX",
    "аргентина": "AR",
    "чили": "CL",
    "израиль": "IL",
    "оаэ": "AE",
    "саудовская аравия": "SA",
    "юар": "ZA",
}

BYPASS_WORDS = (
    "mlte",
    "lte",
    "обход",
    "белый список",
    "белые списки",
    "для улицы",
    "бс",
)

SOURCE_NAMES = {
    "vlessforu": "vlessforu",
    "pizduk": "PizdukVPN",
}


def make_flag(code):
    if len(code) != 2 or not code.isalpha():
        return "🇪🇺"

    return "".join(
        chr( ord(char) - ord("A") + 0x1F1E6 )
        for char in code.upper()
    )


def find_country(name):
    text = name.lower()

    for russian_name, code in RU_COUNTRIES.items():
        pattern = r"(?<![a-zа-я])" + re.escape(russian_name) + r"(?![a-zа-я])"
        if re.search(pattern, text):
            country = pycountry.countries.get(alpha_2=code)
            return country

    countries = sorted(
        pycountry.countries,
        key=lambda country: len(country.name),
        reverse=True,
    )

    for country in countries:
        names = [country.name]

        if hasattr(country, "official_name"):
            names.append(country.official_name)

        if hasattr(country, "common_name"):
            names.append(country.common_name)

        for country_name in names:
            pattern = (
                r"(?<![a-z])"
                + re.escape(country_name.lower())
                + r"(?![a-z])"
            )

            if re.search(pattern, text):
                return country

    return None


def find_source(name):
    text = name.lower()

    for key, source in SOURCE_NAMES.items():
        if key in text:
            return source

    return "источник"


def rename_profile(profile):
    if not isinstance(profile, dict):
        return profile

    field = "remarks" if "remarks" in profile else "name"

    if field not in profile or not isinstance(profile[field], str):
        return profile

    original_name = profile[field]
    lowered = original_name.lower()

    if "автовыбор" in lowered:
        profile[field] = "⚡ Автовыбор"
        return profile

    if any(word in lowered for word in BYPASS_WORDS):
        profile[field] = "🇪🇺LTE"
        return profile

    country = find_country(original_name)
    source = find_source(original_name)

    if country:
        flag = make_flag(country.alpha_2)
        country_name = RU_COUNTRIES.get(
            country.name.lower(),
            country.name
        )
        profile[field] = f"{flag}{country_name} | {source}"
    else:
        profile[field] = f"🇪🇺Европа | {source}"

    return profile


def main():
    input_file = Path(
        sys.argv[1] if len(sys.argv) > 1 else "subscription.json"
    )
    output_file = Path(
        sys.argv[2] if len(sys.argv) > 2 else "renamed.json"
    )

    with input_file.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        data = [rename_profile(item) for item in data]
    elif isinstance(data, dict):
        data = rename_profile(data)
    else:
        raise ValueError("Неподдерживаемая структура JSON")

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print(f"Готово: {output_file}")


if __name__ == "__main__":
    main()
