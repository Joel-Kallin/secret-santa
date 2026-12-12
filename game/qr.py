"""QR codes as SVG with the standard library only.

Enough of the standard for a join link: byte mode, error correction level L,
versions 1 to 5 (up to 106 bytes), which all use a single Reed-Solomon block.
"""

from __future__ import annotations

import re

DATA_CODEWORDS = {1: 19, 2: 34, 3: 55, 4: 80, 5: 108}
ERROR_CODEWORDS = {1: 7, 2: 10, 3: 15, 4: 20, 5: 26}
HEADER_BYTES = 2  # 4 bits of mode and 8 bits of length, rounded up with the terminator
LEVEL_L_FORMAT_BITS = 0b01
MASKS = [
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
]

Matrix = list[list[bool]]


def max_bytes() -> int:
    return max(DATA_CODEWORDS.values()) - HEADER_BYTES


def matrix(text: str) -> Matrix:
    payload = text.encode("utf-8")
    fitting = [v for v in sorted(DATA_CODEWORDS) if len(payload) <= DATA_CODEWORDS[v] - HEADER_BYTES]
    if not fitting:
        raise ValueError(f"Too long for a QR code here: {len(payload)} bytes, at most {max_bytes()}.")
    version = fitting[0]
    codewords = _codewords(payload, version)
    candidates = [_build(codewords, version, mask) for mask in range(len(MASKS))]
    return min(candidates, key=_penalty)


def svg(text: str, quiet_zone: int = 4) -> str:
    modules = matrix(text)
    side = len(modules) + 2 * quiet_zone
    squares = "".join(
        f"M{x + quiet_zone} {y + quiet_zone}h1v1h-1z"
        for y, row in enumerate(modules)
        for x, is_dark in enumerate(row)
        if is_dark
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {side} {side}" shape-rendering="crispEdges">'
        f'<rect width="{side}" height="{side}" fill="#fff"/><path d="{squares}" fill="#000"/></svg>'
    )


# --- data and error correction ---------------------------------------------


def _codewords(payload: bytes, version: int) -> list[int]:
    capacity_bits = DATA_CODEWORDS[version] * 8
    bits = [0, 1, 0, 0]  # byte mode
    bits += _bits_of(len(payload), 8)
    for byte in payload:
        bits += _bits_of(byte, 8)
    bits += [0] * min(4, capacity_bits - len(bits))  # terminator
    bits += [0] * (-len(bits) % 8)
    data = [int("".join(map(str, bits[i : i + 8])), 2) for i in range(0, len(bits), 8)]
    padding = [0xEC, 0x11]
    while len(data) < DATA_CODEWORDS[version]:
        data.append(padding[(len(data) - len(bits) // 8) % 2])
    return data + _reed_solomon_remainder(data, _reed_solomon_divisor(ERROR_CODEWORDS[version]))


def _bits_of(value: int, width: int) -> list[int]:
    return [(value >> shift) & 1 for shift in range(width - 1, -1, -1)]


def _gf_multiply(x: int, y: int) -> int:
    product = 0
    for shift in range(7, -1, -1):
        product = (product << 1) ^ ((product >> 7) * 0x11D)
        product ^= ((y >> shift) & 1) * x
    return product


def _reed_solomon_divisor(degree: int) -> list[int]:
    divisor = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            divisor[j] = _gf_multiply(divisor[j], root)
            if j + 1 < degree:
                divisor[j] ^= divisor[j + 1]
        root = _gf_multiply(root, 2)
    return divisor


def _reed_solomon_remainder(data: list[int], divisor: list[int]) -> list[int]:
    remainder = [0] * len(divisor)
    for byte in data:
        factor = byte ^ remainder.pop(0)
        remainder.append(0)
        for i, coefficient in enumerate(divisor):
            remainder[i] ^= _gf_multiply(coefficient, factor)
    return remainder


# --- drawing ----------------------------------------------------------------


def _build(codewords: list[int], version: int, mask: int) -> Matrix:
    size = 17 + 4 * version
    modules = [[False] * size for _ in range(size)]
    is_function = [[False] * size for _ in range(size)]

    def set_function(x: int, y: int, is_dark: bool) -> None:
        if 0 <= x < size and 0 <= y < size:
            modules[y][x] = is_dark
            is_function[y][x] = True

    for i in range(size):  # timing patterns
        set_function(6, i, i % 2 == 0)
        set_function(i, 6, i % 2 == 0)
    for centre_x, centre_y in ((3, 3), (size - 4, 3), (3, size - 4)):  # finders with their separators
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                ring = max(abs(dx), abs(dy))
                set_function(centre_x + dx, centre_y + dy, ring not in (2, 4))
    if version >= 2:  # one alignment pattern; the other candidate spots are under finders
        centre = size - 7
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                set_function(centre + dx, centre + dy, max(abs(dx), abs(dy)) != 1)
    _draw_format_bits(set_function, size, mask)  # reserves the format area before the data goes in

    bits = [bit for codeword in codewords for bit in _bits_of(codeword, 8)]
    next_bit = 0
    right = size - 1
    while right >= 1:  # zigzag, two columns at a time, from the bottom right
        if right == 6:
            right = 5
        for vertical in range(size):
            for j in range(2):
                x = right - j
                goes_upward = ((right + 1) & 2) == 0
                y = size - 1 - vertical if goes_upward else vertical
                if not is_function[y][x]:
                    if next_bit < len(bits):
                        modules[y][x] = bool(bits[next_bit])
                    next_bit += 1
        right -= 2

    for y in range(size):
        for x in range(size):
            if not is_function[y][x] and MASKS[mask](x, y):
                modules[y][x] = not modules[y][x]
    return modules


def _draw_format_bits(set_function, size: int, mask: int) -> None:
    data = (LEVEL_L_FORMAT_BITS << 3) | mask
    remainder = data
    for _ in range(10):
        remainder = (remainder << 1) ^ ((remainder >> 9) * 0x537)
    bits = ((data << 10) | remainder) ^ 0x5412

    def bit(i: int) -> bool:
        return (bits >> i) & 1 == 1

    for i in range(6):
        set_function(8, i, bit(i))
    set_function(8, 7, bit(6))
    set_function(8, 8, bit(7))
    set_function(7, 8, bit(8))
    for i in range(9, 15):
        set_function(14 - i, 8, bit(i))
    for i in range(8):
        set_function(size - 1 - i, 8, bit(i))
    for i in range(8, 15):
        set_function(8, size - 15 + i, bit(i))
    set_function(8, size - 8, True)  # the always-dark module


def _penalty(modules: Matrix) -> int:
    """The standard's four penalties; the mask with the lowest total scans best."""
    size = len(modules)
    rows = ["".join("1" if cell else "0" for cell in row) for row in modules]
    columns = ["".join("1" if modules[y][x] else "0" for y in range(size)) for x in range(size)]
    lines = rows + columns

    long_runs = sum(len(run) - 2 for line in lines for run in re.findall(r"0{5,}|1{5,}", line))
    solid_blocks = 3 * sum(
        modules[y][x] == modules[y][x + 1] == modules[y + 1][x] == modules[y + 1][x + 1]
        for y in range(size - 1)
        for x in range(size - 1)
    )
    finder_lookalikes = 40 * sum(
        len(re.findall(r"(?=10111010000|00001011101)", line)) for line in lines
    )
    dark = sum(row.count("1") for row in rows)
    imbalance = 10 * (abs(dark * 20 - size * size * 10) // (size * size))
    return long_runs + solid_blocks + finder_lookalikes + imbalance
