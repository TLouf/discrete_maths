import re
import sys


def repl(m, missing):
    n = int(m.group(1))
    if n >= missing:
        return f"::Q{n - 1:02d}"
    return m.group(0)


# not optimal but who cares
def fill_gap(text):
    patt = r"^::Q(\d+)"
    numbers = list(map(int, re.findall(patt, text, flags=re.MULTILINE)))

    missing = None
    for n, t in zip(numbers, range(1, len(numbers))):
        if n != t:
            missing = t
            break

    if missing is None:
        return text

    new_text = re.sub(patt, repl, text, flags=re.MULTILINE)
    return fill_gap(new_text)


def main(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    new_text = fill_gap(text)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_text)


if __name__ == "__main__":
    file_stem = sys.argv[1]
    path = f"quizes/{file_stem}.gift"
    main(path)
