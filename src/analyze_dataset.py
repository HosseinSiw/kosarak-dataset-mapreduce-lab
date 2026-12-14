
from pathlib import Path
from collections import Counter

DATASET_PATH = Path("data/kosarak.dat")

def analyze_dataset():
    transaction_count = 0
    total_items = 0
    unique_items = set()

    min_transaction_length = float("inf")
    max_transaction_length = 0

    transactions_with_duplicates = 0

    item_frequency = Counter()

    with DATASET_PATH.open("r") as file:
        for line in file:
            items = line.split()

            if not items:
                continue

            transaction_count += 1

            # Convert item IDs to integers
            items = list(map(int, items))

            total_items += len(items)
            unique_items.update(items)

            min_transaction_length = min(
                min_transaction_length, len(items)
            )

            max_transaction_length = max(
                max_transaction_length, len(items)
            )

            if len(items) != len(set(items)):
                transactions_with_duplicates += 1

            # Count each item once per transaction
            item_frequency.update(set(items))

    avg_items = total_items / transaction_count

    print("===== Dataset Statistics =====")
    print(f"Transactions: {transaction_count:,}")
    print(f"Unique Items: {len(unique_items):,}")
    print(f"Average Items: {avg_items:.2f}")
    print(f"Minimum Transaction Length: {min_transaction_length}")
    print(f"Maximum Transaction Length: {max_transaction_length}")
    print(f"Transactions with duplicate items: {transactions_with_duplicates}")

    print("\n===== Top 10 Frequent Items =====")

    for item, count in item_frequency.most_common(10):
        print(f"Item {item}: {count:,} transactions --> Support: {count / transaction_count:.2f}")

if __name__ == "__main__":
    analyze_dataset()