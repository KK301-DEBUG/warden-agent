import argparse
import sys


def count_words(text):
    counts = {}
    for word in text.split():
        counts[word] = counts.get(word, 0) + 1
    return counts


def positive_int(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or higher")
    return n


def main(argv=None):
    parser = argparse.ArgumentParser(description="Count words in a file")
    parser.add_argument("file")
    parser.add_argument("--ignore-case", action="store_true", help="count 'The' and 'the' together")
    parser.add_argument("--top", type=positive_int, metavar="N", help="show only the first N lines")
    args = parser.parse_args(argv)
    with open(args.file, encoding="utf-8") as f:
        text = f.read()
    counts = count_words(text.lower() if args.ignore_case else text)
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    for word, n in ordered[:args.top]:
        print(f"{word} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
