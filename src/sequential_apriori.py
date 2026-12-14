import argparse
import time
import json
import os
import psutil
from collections import defaultdict
from itertools import combinations


def load_transactions(file_path):
    transactions = []

    with open(file_path, "r") as file:
        for line in file:
            items = set(map(int, line.strip().split()))
            if items:
                transactions.append(items)

    return transactions


def generate_candidates(previous_frequent, k):
    candidates = set()
    previous_frequent = set(previous_frequent)

    previous_list = sorted(previous_frequent)

    for i in range(len(previous_list)):
        for j in range(i + 1, len(previous_list)):
            left = previous_list[i]
            right = previous_list[j]

            candidate = tuple(sorted(set(left) | set(right)))

            if len(candidate) != k:
                continue

            # Apriori pruning
            subsets = combinations(candidate, k - 1)

            if all(tuple(subset) in previous_frequent for subset in subsets):
                candidates.add(candidate)

    return candidates


def count_candidates(transactions, candidates):
    counts = defaultdict(int)

    # Index candidates by their first item
    candidate_index = defaultdict(list)

    for candidate in candidates:
        candidate_index[candidate[0]].append(candidate)

    for transaction in transactions:
        for item in transaction:
            for candidate in candidate_index.get(item, []):
                if set(candidate).issubset(transaction):
                    counts[candidate] += 1

    return counts


def apriori(transactions, min_support):
    transaction_count = len(transactions)
    min_count = int(min_support * transaction_count)
    if min_support * transaction_count > min_count:
        min_count += 1

    # L1
    item_counts = defaultdict(int)

    for transaction in transactions:
        for item in transaction:
            item_counts[(item,)] += 1

    frequent_itemsets = {
        itemset: count
        for itemset, count in item_counts.items()
        if count >= min_count
    }

    all_frequent = dict(frequent_itemsets)
    current_frequent = set(frequent_itemsets.keys())

    k = 2

    while current_frequent:
        candidates = generate_candidates(current_frequent, k)

        if not candidates:
            break

        counts = count_candidates(transactions, candidates)

        current_frequent = {
            candidate
            for candidate, count in counts.items()
            if count >= min_count
        }

        for candidate in current_frequent:
            all_frequent[candidate] = counts[candidate]

        print(
            f"k={k}: candidates={len(candidates)}, "
            f"frequent={len(current_frequent)}"
        )

        k += 1

    return all_frequent


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", default="data/kosarak.dat")
    parser.add_argument("--minsup", type=float, default=0.005)

    args = parser.parse_args()

    print("Loading dataset...")
    transactions = load_transactions(args.input)

    print(f"Transactions loaded: {len(transactions):,}")
    print(f"Minimum support: {args.minsup}")

    process = psutil.Process(os.getpid())

    start_memory = process.memory_info().rss / (1024 ** 2)
    start_time = time.perf_counter()

    results = apriori(transactions, args.minsup)

    elapsed = time.perf_counter() - start_time
    end_memory = process.memory_info().rss / (1024 ** 2)

    output = {
        "algorithm": "Sequential Apriori",
        "min_support": args.minsup,
        "transactions": len(transactions),
        "frequent_itemsets_count": len(results),
        "execution_time_seconds": elapsed,
        "memory_before_mb": start_memory,
        "memory_after_mb": end_memory,
        "frequent_itemsets": [
            {
                "items": list(itemset),
                "count": count,
                "support": count / len(transactions)
            }
            for itemset, count in sorted(results.items())
        ]
    }

    os.makedirs("results", exist_ok=True)

    output_path = f"results/sequential_minsup_{args.minsup}.json"

    with open(output_path, "w") as file:
        json.dump(output, file, indent=2)

    print("\n===== RESULTS =====")
    print(f"Frequent itemsets: {len(results):,}")
    print(f"Execution time: {elapsed:.2f} seconds")
    print(f"Memory before: {start_memory:.2f} MB")
    print(f"Memory after: {end_memory:.2f} MB")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()