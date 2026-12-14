#!/usr/bin/env python3

import argparse
import sys


def load_candidates(path):
    candidates = []

    with open(path, "r") as file:
        for line in file:
            items = tuple(map(int, line.strip().split(",")))

            if items:
                candidates.append(items)

    return candidates


def build_candidate_index(candidates):
    index = {}

    for candidate in candidates:
        first_item = candidate[0]
        index.setdefault(first_item, []).append(candidate)

    return index


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--k", type=int, required=True)
    parser.add_argument("--candidates", default=None)

    args = parser.parse_args()

    candidate_index = None

    if args.k >= 2:
        if not args.candidates:
            raise ValueError("Candidate file is required for k >= 2")

        candidates = load_candidates(args.candidates)
        candidate_index = build_candidate_index(candidates)

    for line in sys.stdin:
        try:
            transaction = set(map(int, line.strip().split()))
        except ValueError:
            continue

        if not transaction:
            continue

        if args.k == 1:
            for item in transaction:
                print(f"{item}\t1")

        else:
            if len(transaction) < args.k:
                continue

            for first_item in transaction:

                for candidate in candidate_index.get(first_item, []):

                    if all(item in transaction for item in candidate[1:]):
                        key = ",".join(map(str, candidate))
                        print(f"{key}\t1")


if __name__ == "__main__":
    main()