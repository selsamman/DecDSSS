"""Refuse newer glibc symbol versions in either shipped ELF file."""
import re
import subprocess
import sys


def check(path):
    info = subprocess.check_output(["readelf", "--wide", "--version-info", path], text=True)
    names = set(re.findall(r"Name: GLIBC_(\S+)", info))
    if not names or any(not re.fullmatch(r"\d+(?:\.\d+)+", name) for name in names):
        raise ValueError(f"{path}: missing or unknown GLIBC requirements: {names}")
    highest = max(tuple(map(int, name.split("."))) for name in names)
    print(f"{path}: highest required GLIBC_{'.'.join(map(str, highest))}")
    if highest > (2, 34):
        raise ValueError(f"{path}: requires glibc newer than Lambda's 2.34")


if __name__ == "__main__":
    for binary in sys.argv[1:]:
        check(binary)
