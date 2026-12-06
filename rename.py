
import json
import re
import sys
from pathlib import Path

import pycountry

RU_NAMES = {
    "CH": "Швейцария",
    "DE": "Германия",
    "NL": "Нидерланды",
    "FR": "Франция",
    "JP": "Япония",
    "US": "США",
    "GB": "Великобритания",
    "RU": "Россия",
    "FI": "Финляндия",
    "SE": "Швеция",
    "PL": "Польша",
    "IT": "Италия",
    "ES": "Испания",
    "CA": "Канада",
    "BR": "Бразилия",
    "AU": "Австралия",
    "TR": "Турция",
    "KZ": "Казахстан",
}

SPECIAL_WORDS = (
    "lte",
    "mlte",
    "обход",
    "обходы",
    "бс",
    "белый список",
    "белые списки",
    "для улицы",
)


def flag_to_code(flag):
    if len(flag) != 2:
        return None

    values = [ord(char) for char in flag]

    if not all(0x1F1E6 <= value <= 0x1F1FF for value in values):
        return None

    return "".join(
        chr(value - 0x1F1E6 + ord("A"))
        for value in values
    )


def find_start_flag(text):
    text = text.lstrip()

    match = re.match(
        r"^([\U0001F1E6-\U0001F1FF]{2})",
        text
    )

    if not match:
        return None

    code = flag_to_code(match.group(1))

    if code and pycountry.countries.get(alpha_2=code):
        return code

    return None


def is_special(text):
    lowered = text.lower()

    for word in SPECIAL_WORDS:
        if word == "бс":
            if re.search(r"(?<![а-яa-z])бс(?![а-яa-z])", lowered):
                return True
        elif word in lowered:
            return True

    return False


def get_country_name(code):
    if code in RU_NAMES:
        return RU_NAMES[code]

    country = pycountry.countries.get(alpha_2=code)

    if country:
        return country.name

    return "Европа"


def rename_record(record, source):
    if not isinstance(record, dict):
        return record

    field = next(
        (
            key for key in ("remarks", "name", "title")
            if isinstance(record.get(key), str)
        ),
        None
    )

    if field is None:
        return record

    original = record[field]

    if "автовыбор" in original.lower():
        record[field] = "⚡ Автовыбор"
        return record

    if is_special(original):
        record[field] = "🇪🇺LTE"
        return record

    code = find_start_flag(original)

    if code:
        country_name = get_country_name(code)

        flag = "".join(
            chr(ord(char) - ord("A") + 0x1F1E6)
            for char in code
        )

        record[field] = f"{flag}{country_name} | {source}"
    else:
        record[field] = f"🇪🇺Европа | {source}"

    return record


def main():
    input_path = Path(
        sys.argv[1] if len(sys.argv) > 1 else "test.json"
    )

    output_path = Path(
        sys.argv[2] if len(sys.argv) > 2 else "renamed.json"
    )

    source = (
        sys.argv[3]
        if len(sys.argv) > 3
        else "vlessforu"
    )

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if isinstance(data, list):
        data = [
            rename_record(item, source)
            for item in data
        ]
    elif isinstance(data, dict):
        data = rename_record(data, source)
    else:
        raise ValueError("Неподдерживаемая структура JSON")

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print(f"Готово: {output_path}")


if __name__ == "__main__":
    main()
    
