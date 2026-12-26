#!/usr/bin/env python3
# Переносит переводы из Russian_Strings.json в английские поля дампа UABEA.
# Исходные файлы не изменяются.

import json
import re
import sys
from pathlib import Path

DUMP_FILE = Path("I2Languages_Dump.txt")
TRANSLATIONS_FILE = Path("Russian_Strings.json")
OUTPUT_FILE = Path("I2Languages_Russian_Dump.txt")

EXPECTED_TERMS = 7104
EXPECTED_FIELDS = EXPECTED_TERMS * 4

PATTERN = re.compile(
    r'(1 string data = )("(?:\\.|[^"\\])*")',
    re.DOTALL
)


def decode_string(raw_token: str) -> str:
    """Декодирует строку JSON, включая неэкранированные control characters."""
    escaped_controls = re.sub(
        r"[\x00-\x1f]",
        lambda match: "\\u%04x" % ord(match.group(0)),
        raw_token
    )
    return json.loads(escaped_controls)


def load_translations(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)

    pairs = data.get("translations") if isinstance(data, dict) else None
    if not isinstance(pairs, list):
        raise ValueError(
            'В Russian_Strings.json не найден массив "translations".'
        )

    result = {}
    for index, pair in enumerate(pairs, start=1):
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"Некорректная пара переводов №{index}.")
        original, translated = pair
        if not isinstance(original, str) or not isinstance(translated, str):
            raise ValueError(f"Пара №{index} должна содержать две строки.")
        result[original] = translated

    return result


def main() -> int:
    if not DUMP_FILE.is_file():
        raise FileNotFoundError(f"Не найден файл: {DUMP_FILE}")
    if not TRANSLATIONS_FILE.is_file():
        raise FileNotFoundError(f"Не найден файл: {TRANSLATIONS_FILE}")

    dump = DUMP_FILE.read_text(encoding="utf-8")
    translations = load_translations(TRANSLATIONS_FILE)

    matches = list(PATTERN.finditer(dump))
    if len(matches) != EXPECTED_FIELDS:
        raise ValueError(
            f"Ожидалось {EXPECTED_FIELDS} строковых полей, "
            f"найдено {len(matches)}. Файл не изменён."
        )

    if len(matches) % 4 != 0:
        raise ValueError("Количество полей не делится на 4. Файл не изменён.")

    replacements = []
    translated_count = 0
    missing_count = 0
    unchanged_other_languages = 0

    for index, match in enumerate(matches):
        raw_token = match.group(2)
        original_text = decode_string(raw_token)

        # В каждой записи четыре языка; заменяем только язык [0] (английский).
        if index % 4 != 0:
            unchanged_other_languages += 1
            continue

        translated_text = translations.get(original_text)
        if translated_text is None or translated_text == original_text:
            if original_text and original_text not in translations:
                missing_count += 1
            continue

        new_token = json.dumps(translated_text, ensure_ascii=False)
        replacements.append((match.start(2), match.end(2), new_token))
        translated_count += 1

    # Замены выполняются с конца, чтобы позиции исходного текста не смещались.
    result = dump
    for start, end, new_token in reversed(replacements):
        result = result[:start] + new_token + result[end:]

    # Контрольная проверка: количество полей и все неанглийские поля прежние.
    output_matches = list(PATTERN.finditer(result))
    if len(output_matches) != EXPECTED_FIELDS:
        raise ValueError(
            "После обработки изменилось количество полей. "
            "Выходной файл не записан."
        )

    for index, (before, after) in enumerate(zip(matches, output_matches)):
        if index % 4 != 0 and before.group(2) != after.group(2):
            raise ValueError(
                f"Обнаружено изменение неанглийского поля №{index + 1}. "
                "Выходной файл не записан."
            )
        decode_string(after.group(2))

    # Записываем только после успешного прохождения всех проверок.
    OUTPUT_FILE.write_text(result, encoding="utf-8", newline="")

    print("Готово.")
    print(f"Всего записей: {len(matches) // 4}")
    print(f"Всего строковых полей: {len(matches)}")
    print(f"Заменено английских строк: {translated_count}")
    print(f"Строк без перевода в словаре: {missing_count}")
    print(f"Неанглийских полей оставлено без изменений: {unchanged_other_languages}")
    print(f"Создан файл: {OUTPUT_FILE.resolve()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ОШИБКА: {error}", file=sys.stderr)
        raise SystemExit(1)
