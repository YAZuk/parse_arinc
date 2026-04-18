#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Простой скрипт для разбивки больших файлов ARINC 424
"""

import os
import sys


def split_large_arinc_file(input_path, chunk_size_mb=10, output_dir=None):
    """
    Разбивает большой файл ARINC 424 на части
    """
    # Проверка файла
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Файл не найден: {input_path}")

    # Размеры
    chunk_size = chunk_size_mb * 1024 * 1024
    file_size = os.path.getsize(input_path)

    # Создаем директорию для выходных файлов
    if output_dir is None:
        output_dir = os.path.dirname(input_path) or '.'

    os.makedirs(output_dir, exist_ok=True)

    # Имя файла и расширение
    filename = os.path.basename(input_path)
    name, ext = os.path.splitext(filename)

    # Читаем и разбиваем
    part_num = 1
    current_size = 0
    output_files = []

    with open(input_path, 'rb') as infile:
        # Создаем первую часть
        out_filename = os.path.join(output_dir, f"{name}_part{part_num:03d}{ext}")
        outfile = open(out_filename, 'wb')
        output_files.append(out_filename)

        print(f"Создаю {out_filename}...")

        # Буфер для текущей строки
        line_buffer = bytearray()

        while True:
            # Читаем по байту для точного определения концов строк
            byte = infile.read(1)
            if not byte:
                break

            line_buffer.append(byte[0])

            # Проверяем конец строки (Windows: \r\n)
            if len(line_buffer) >= 2 and line_buffer[-2:] == b'\r\n':
                line = bytes(line_buffer)

                # Если добавление строки превысит лимит, начинаем новую часть
                if current_size + len(line) > chunk_size and current_size > 0:
                    outfile.close()
                    print(f"  Размер: {current_size / (1024 * 1024):.2f} МБ")

                    part_num += 1
                    current_size = 0
                    out_filename = os.path.join(output_dir, f"{name}_part{part_num:03d}{ext}")
                    outfile = open(out_filename, 'wb')
                    output_files.append(out_filename)
                    print(f"Создаю {out_filename}...")

                # Записываем строку
                outfile.write(line)
                current_size += len(line)
                line_buffer = bytearray()

        # Записываем последнюю строку, если она без \r\n
        if line_buffer:
            outfile.write(bytes(line_buffer))
            current_size += len(line_buffer)

        outfile.close()
        print(f"  Размер: {current_size / (1024 * 1024):.2f} МБ")

    # Проверка
    print(f"\nСоздано {len(output_files)} частей:")
    total_lines = 0

    # Считаем строки в исходном файле
    with open(input_path, 'rb') as f:
        original_lines = f.read().count(b'\r\n')

    # Считаем строки в частях
    for part_file in output_files:
        with open(part_file, 'rb') as f:
            lines = f.read().count(b'\r\n')
            size = os.path.getsize(part_file)
            total_lines += lines
            print(f"  {os.path.basename(part_file)}: {lines} строк, {size / (1024 * 1024):.2f} МБ")

    print(f"\nИтого: {original_lines} строк в оригинале, {total_lines} строк в частях")

    if original_lines == total_lines:
        print("✓ Все строки сохранены!")
    else:
        print(f"⚠ Потеряно строк: {original_lines - total_lines}")

    return output_files


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Использование:")
        print("  python split_arinc.py <файл> [размер_части_в_МБ] [папка_выхода]")
        print("\nПримеры:")
        print("  python split_arinc.py aeronav_data.txt")
        print("  python split_arinc.py aeronav_data.txt 20 ./parts")
        sys.exit(1)

    input_file = sys.argv[1]
    chunk_size = 10  # по умолчанию 10 МБ
    output_dir = None

    if len(sys.argv) > 2:
        try:
            chunk_size = int(sys.argv[2])
        except:
            print(f"Некорректный размер части, использую {chunk_size} МБ")

    if len(sys.argv) > 3:
        output_dir = sys.argv[3]

    try:
        parts = split_large_arinc_file(input_file, chunk_size, output_dir)
        print(f"\nФайлы сохранены в: {output_dir or os.path.dirname(input_file) or '.'}")
    except Exception as e:
        print(f"Ошибка: {e}")