#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///

from itertools import takewhile
import fileinput

def main():
    for line in fileinput.input():
        if not line.startswith('--'):
            parts = line.split(' ')[1:]
            part_gen = (
                part
                for part in takewhile(
                    lambda p: p not in ('-', '|') and not p.startswith('('),
                    parts
                )
            )

            company = " ".join(part_gen)
            print(company)


if __name__ == '__main__':
    main()
