
import json
import re
import sys
from pathlib import Path

import pycountry

# Русские названия стран.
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
    "LV": "Латвия",
    "LT": "Литва",
    "EE": "Эстония",
    "UA": "Украина",
    "KZ": "Казахстан",
}

def flag_to_code(flag):
    """Преобразует флаг Unicode в ISO-код страны."""
    if len(flag) != 2:
        return None

    values = [ord(char) for char in flag]

    if not all(0x1F1E6 <= value <= 0x1F1FF for value in values):
        return None

    return "".join(
        chr(value - 0x1F1E6 + ord("A"))
        for value in values
    )


def find_flag(text):
    """Ищет флаг страны в названии."""
    for match in re.finditer(
        r"[\U0001F1E6-\U0001F1FF]{2}",
        text
    ):
        code = flag_to_code(match.group())

        if code and pycountry.countries.get(alpha_2=code):
            return code

    return None


def country_name(code):
    """Возвращает русское или английское название страны."""
    if code in RU_NAMES:
        return RU_NAMES[code]

    country = pycountry.countries.get(alpha_2=code)

    if country:
        return country.name

    return "Европа"


def rename_record(record, source):
    """Переименовывает тестовую JSON-запись."""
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

    if any(
        word in original.lower()
        for word in (
            "lte",
            "mlte",
            "обход",
            "белый список",
            "для улицы",
        )
    ):
        record[field] = "🇪🇺LTE"
        return record

    code = find_flag(original)

    if code:
        flag = "".join(
            chr(ord(char) - ord("A") + 0x1F1E6)
            for char in code
        )
        name = country_name(code)
        record[field] = f"{flag}{name} | {source}"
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

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    source = (
        sys.argv[3]
        if len(sys.argv) > 3
        else "vlessforu"
    )

    if isinstance(data, list):
        data = [
            rename_record(item, source)
            for item in data
        ]
    elif isinstance(data, dict):
        data = rename_record(data, source)
    else:
        raise ValueError("Ожидался JSON-объект или список")

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(f"Обработано. Результат: {output_path}")


if __name__ == "__main__":
    main()
    
