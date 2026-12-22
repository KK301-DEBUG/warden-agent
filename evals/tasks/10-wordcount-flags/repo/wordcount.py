import argparse
import sys


def count_words(text):
    counts = {}
    for word in text.split():
        counts[word] = counts.get(word, 0) + 1
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description="Count words in a file")
    parser.add_argument("file")
    args = parser.parse_args(argv)
    with open(args.file, encoding="utf-8") as f:
        counts = count_words(f.read())
    for word, n in counts.items():
        print(f"{word} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
