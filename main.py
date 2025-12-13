import sys
import struct
from typing import List, Dict, Tuple, Optional
class UVMAssembler:
    # Коды операций
    OPCODES = {
        'load': 83,  # Загрузка константы
        'read': 70,  # Чтение из памяти
        'write': 3,  # Запись в память
        'sub': 27,  # Вычитание
    }
    # Форматы инструкций (биты для каждого поля)
    INSTRUCTION_FORMATS = {
        83: {'A': 7, 'B': 7, 'C': 9},  # load
        70: {'A': 7, 'B': 7, 'C': 27},  # read
        3: {'A': 7, 'B': 7, 'C': 16, 'D': 7},  # write
        27: {'A': 7, 'B': 7, 'C': 7, 'D': 7},  # sub
    }
    # Имена полей для отображения
    FIELD_NAMES = {
        83: ['A', 'B', 'C'],
        70: ['A', 'B', 'C'],
        3: ['A', 'B', 'C', 'D'],
        27: ['A', 'B', 'C', 'D'],
    }
    def __init__(self):
        self.instructions: List[Dict] = []
        self.binary_data = bytearray()

    def parse_line(self, line: str, line_num: int) -> Optional[Dict]:
        line = line.strip()

        # Пропускаем пустые строки и комментарии
        if not line or line.startswith('#'):
            return None

        # Разделяем на токены
        tokens = line.split()
        if not tokens:
            return None

        mnemonic = tokens[0].lower()
        if mnemonic not in self.OPCODES:
            raise ValueError(f"Строка {line_num}: неизвестная мнемоника '{mnemonic}'")

        opcode = self.OPCODES[mnemonic]
        format_fields = self.INSTRUCTION_FORMATS[opcode]
        operands = tokens[1:]

        # Проверка количества операндов
        expected_operands = len(format_fields) - 1  # минус поле A
        if len(operands) != expected_operands:
            raise ValueError(
                f"Строка {line_num}: инструкция {mnemonic} требует {expected_operands} "
                f"операндов, получено {len(operands)}"
            )

        # Создаем структуру инструкции
        instruction = {
            'opcode': opcode,
            'mnemonic': mnemonic,
            'fields': {'A': opcode},
            'line': line_num
        }

        # Парсим операнды
        if opcode == 83:  # load B C
            instruction['fields']['B'] = self.parse_number(operands[0], line_num, 0, 127)
            instruction['fields']['C'] = self.parse_number(operands[1], line_num, 0, 511)

        elif opcode == 70:  # read B C
            instruction['fields']['B'] = self.parse_number(operands[0], line_num, 0, 127)
            instruction['fields']['C'] = self.parse_number(operands[1], line_num, 0, 134217727)

        elif opcode == 3:  # write B C D
            instruction['fields']['B'] = self.parse_number(operands[0], line_num, 0, 127)
            instruction['fields']['C'] = self.parse_number(operands[1], line_num, 0, 65535)
            instruction['fields']['D'] = self.parse_number(operands[2], line_num, 0, 127)

        elif opcode == 27:  # sub B C D
            instruction['fields']['B'] = self.parse_number(operands[0], line_num, 0, 127)
            instruction['fields']['C'] = self.parse_number(operands[1], line_num, 0, 127)
            instruction['fields']['D'] = self.parse_number(operands[2], line_num, 0, 127)

        return instruction

    def parse_number(self, text: str, line_num: int, min_val: int, max_val: int) -> int:
        """Парсинг числа с проверкой диапазона"""
        try:
            # Поддержка десятичных и шестнадцатеричных чисел
            if text.startswith('0x'):
                value = int(text, 16)
            else:
                value = int(text)

            if value < min_val or value > max_val:
                raise ValueError(
                    f"Строка {line_num}: значение {text} вне диапазона "
                    f"[{min_val}, {max_val}]"
                )

            return value

        except ValueError as e:
            raise ValueError(f"Строка {line_num}: неверное число '{text}'")

    def encode_instruction(self, instruction: Dict) -> bytes:
        """Кодирование инструкции в 6 байт"""
        opcode = instruction['opcode']
        fields = instruction['fields']
        format_fields = self.INSTRUCTION_FORMATS[opcode]

        # Начинаем с 0
        encoded = 0
        current_bit = 0

        # Кодируем поля
        field_order = ['A', 'B', 'C', 'D']

        for field in field_order:
            if field in format_fields:
                field_value = fields[field]
                field_bits = format_fields[field]

                # Проверка, что значение помещается в поле
                if field_value >= (1 << field_bits):
                    raise ValueError(
                        f"Значение {field_value} не помещается в {field_bits} бит для поля {field}"
                    )

                # Добавляем значение в закодированное число
                encoded |= (field_value << current_bit)
                current_bit += field_bits

        # Преобразуем в 6 байт (little-endian)
        return encoded.to_bytes(6, byteorder='little')

    def assemble(self, source_code: str) -> Tuple[List[Dict], bytes]:
        """Ассемблирование исходного кода"""
        self.instructions.clear()
        self.binary_data = bytearray()

        lines = source_code.split('\n')

        for line_num, line in enumerate(lines, 1):
            try:
                instruction = self.parse_line(line, line_num)
                if instruction:
                    self.instructions.append(instruction)

            except ValueError as e:
                raise AssemblerError(f"Ошибка ассемблирования: {e}")

        # Кодируем все инструкции
        for instruction in self.instructions:
            encoded = self.encode_instruction(instruction)
            self.binary_data.extend(encoded)

        return self.instructions, bytes(self.binary_data)

    def format_instruction_for_display(self, instruction: Dict) -> str:
        """Форматирование инструкции для отображения в тестовом режиме"""
        opcode = instruction['opcode']
        fields = instruction['fields']
        field_names = self.FIELD_NAMES[opcode]

        # Создаем строку формата "A=X, B=Y, C=Z"
        parts = []
        for field in field_names:
            parts.append(f"{field}={fields[field]}")

        return ", ".join(parts)
    # тест
    def run_tests(self) -> bool:
        test_cases = [
            {
                'name': 'Загрузка константы (A=83, B=45, C=136)',
                'assembly': 'load 45 136',
                'expected_bytes': [0xD3, 0x16, 0x22, 0x00, 0x00, 0x00],
                'expected_fields': 'A=83, B=45, C=136'
            },
            {
                'name': 'Чтение из памяти (A=70, B=2, C=614)',
                'assembly': 'read 2 614',
                'expected_bytes': [0x46, 0x81, 0x99, 0x00, 0x00, 0x00],
                'expected_fields': 'A=70, B=2, C=614'
            },
            {
                'name': 'Запись в память (A=3, B=49, C=940, D=109)',
                'assembly': 'write 49 940 109',
                'expected_bytes': [0x83, 0x18, 0xEB, 0x40, 0x1B, 0x00],
                'expected_fields': 'A=3, B=49, C=940, D=109'
            },
            {
                'name': 'Вычитание (A=27, B=86, C=50, D=31)',
                'assembly': 'sub 86 50 31',
                'expected_bytes': [0x1B, 0xAB, 0xEC, 0x03, 0x00, 0x00],
                'expected_fields': 'A=27, B=86, C=50, D=31'
            }
        ]

        print("=" * 70)
        print("ТЕСТИРОВАНИЕ АССЕМБЛЕРА УВМ")
        print("Тестовые примеры из спецификации")
        print("=" * 70)

        all_passed = True

        for test in test_cases:
            print(f"\nТест: {test['name']}")
            print(f"Ассемблерная строка: {test['assembly']}")
            print("-" * 50)

            try:
                # Ассемблируем тестовую строку
                instructions, binary = self.assemble(test['assembly'])

                if len(instructions) != 1:
                    print(f"ОШИБКА: Ожидалась 1 инструкция, получено {len(instructions)}")
                    all_passed = False
                    continue

                # Проверяем промежуточное представление
                intermediate = self.format_instruction_for_display(instructions[0])
                print(f"Промежуточное представление: {intermediate}")

                if intermediate == test['expected_fields']:
                    print("✓ Промежуточное представление корректно")
                else:
                    print(f"✗ Ошибка промежуточного представления:")
                    print(f"  Ожидалось: {test['expected_fields']}")
                    print(f"  Получено:  {intermediate}")
                    all_passed = False

                # Проверяем бинарное представление
                actual_bytes = list(binary[:6])

                print(f"Байты (шестнадцатеричные): {[f'0x{b:02X}' for b in actual_bytes]}")

                if actual_bytes == test['expected_bytes']:
                    print("✓ Бинарное представление корректно")
                else:
                    print(f"✗ Ошибка бинарного представления:")
                    print(f"  Ожидалось: {[f'0x{b:02X}' for b in test['expected_bytes']]}")
                    print(f"  Получено:  {[f'0x{b:02X}' for b in actual_bytes]}")
                    all_passed = False

            except Exception as e:
                print(f"✗ Исключение при выполнении теста: {e}")
                all_passed = False

        print("\n" + "=" * 70)
        if all_passed:
            print("РЕЗУЛЬТАТ: ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!")
        else:
            print("РЕЗУЛЬТАТ: НЕКОТОРЫЕ ТЕСТЫ НЕ ПРОЙДЕНЫ!")

        return all_passed


class AssemblerError(Exception):
    """Класс исключений для ошибок ассемблирования"""
    pass


def main():
    if len(sys.argv) < 3:
        print("\nАргументы:")
        print("входной_файл-файл с исходным кодом на ассемблере")
        print("выходной_файл- файл для записи бинарного результата")
        print("--test - режим тестирования")
        print("\nКак использовать:")
        print("  python assembler.py program.asm program.bin")
        print("  python assembler.py program.asm program.bin --test")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]
    test_mode = len(sys.argv) > 3 and sys.argv[3] == '--test'

    assembler = UVMAssembler()

    # Режим тестирования
    if test_mode:
        print("\nЗапуск в режиме тестирования...")
        assembler.run_tests()
        return

    # Обычный режим ассемблирования
    try:
        # Чтение исходного файла
        with open(input_file, 'r', encoding='utf-8') as f:
            source_code = f.read()

        print(f"Ассемблирование файла: {input_file}")

        # Ассемблирование
        instructions, binary_data = assembler.assemble(source_code)

        # Запись результата
        with open(output_file, 'wb') as f:
            f.write(binary_data)

        print(f"Успешно ассемблировано инструкций: {len(instructions)}")
        print(f"Размер выходного файла: {len(binary_data)} байт")
        print(f"Результат записан в: {output_file}")

        # Вывод промежуточного представления
        print("\n" + "=" * 60)
        print("ПРОМЕЖУТОЧНОЕ ПРЕДСТАВЛЕНИЕ ПРОГРАММЫ")
        print("=" * 60)

        for i, instr in enumerate(instructions):
            formatted = assembler.format_instruction_for_display(instr)
            print(f"Инструкция {i:3d} (строка {instr['line']:3d}): {formatted}")

    except FileNotFoundError:
        print(f"Файл не найден: {input_file}")
        sys.exit(1)
    except AssemblerError as e:
        print(f"ошибкка ассемблер: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"eroro: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()