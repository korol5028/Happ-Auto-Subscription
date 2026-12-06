
import json
import re
import sys
from pathlib import Path

import pycountry
from babel import Locale

RU = Locale.parse("ru")

SPECIAL_PATTERNS = [
    r"(?<![а-яa-z])mlte(?![а-яa-z])",
    r"(?<![а-яa-z])lte(?![а-яa-z])",
    r"(?<![а-яa-z])обход\w*",
    r"(?<![а-яa-z])бс(?![а-яa-z])",
    r"бел\w*\s+списк\w*",
    r"для\s+улиц\w*",
]


def flag_to_code(flag):
    if len(flag) != 2:
        return None

    values = [ord(char) for char in flag]

    if not all(0x1F1E6 <= value <= 0x1F1FF for value in values):
        return None

    code = "".join(
        chr(value - 0x1F1E6 + ord("A"))
        for value in values
    )

    if pycountry.countries.get(alpha_2=code):
        return code

    return None


def find_start_flag(text):
    match = re.match(
        r"^\s*([\U0001F1E6-\U0001F1FF]{2})",
        text
    )

    if not match:
        return None

    return flag_to_code(match.group(1))


def code_to_flag(code):
    return "".join(
        chr(ord(char) - ord("A") + 0x1F1E6)
        for char in code
    )


def is_special(text):
    lowered = text.lower()

    return any(
        re.search(pattern, lowered)
        for pattern in SPECIAL_PATTERNS
    )


def get_country_name(code):
    return RU.territories.get(code, code)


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
    lowered = original.lower()

    # Автовыбор всегда защищён
    if "автовыбор" in lowered:
        record[field] = "⚡ Автовыбор"
        return record

    # Специальные названия
    if is_special(original):
        record[field] = "🇪🇺LTE"
        return record

    # Определение страны по флагу
    code = find_start_flag(original)

    if code:
        flag = code_to_flag(code)
        country = get_country_name(code)

        record[field] = f"{flag}{country} | {source}"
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
        else "Тест"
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
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(f"Готово: {output_path}")


if __name__ == "__main__":
    main()
    
