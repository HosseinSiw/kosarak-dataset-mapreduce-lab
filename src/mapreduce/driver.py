#!/usr/bin/env python3

import argparse
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import time

from pathlib import Path
from itertools import combinations


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MAPPER = PROJECT_ROOT / "src/mapreduce/mapper.py"
REDUCER = PROJECT_ROOT / "src/mapreduce/reducer.py"


def find_streaming_jar():
    hadoop_home = Path.home() / "hadoop/hadoop-3.5.0"

    jars = list(
        (hadoop_home / "share/hadoop/tools/lib").glob(
            "hadoop-streaming-*.jar"
        )
    )

    if not jars:
        raise FileNotFoundError("Hadoop Streaming JAR not found")

    return jars[0]


def generate_candidates(previous_frequent, k):
    previous_frequent = set(previous_frequent)
    previous_list = sorted(previous_frequent)

    candidates = set()

    for i in range(len(previous_list)):
        for j in range(i + 1, len(previous_list)):

            left = previous_list[i]
            right = previous_list[j]

            # Join step
            if left[:k - 2] != right[:k - 2]:
                continue

            candidate = tuple(sorted(set(left) | set(right)))

            if len(candidate) != k:
                continue

            # Prune step
            subsets = combinations(candidate, k - 1)

            if all(tuple(subset) in previous_frequent for subset in subsets):
                candidates.add(candidate)

    return candidates


def read_job_output(output_dir):
    counts = {}

    for part_file in sorted(output_dir.glob("part-*")):
        with open(part_file, "r") as file:
            for line in file:
                line = line.strip()

                if not line:
                    continue

                key, value = line.rsplit("\t", 1)

                itemset = tuple(map(int, key.split(",")))
                counts[itemset] = int(value)

    return counts


def run_hadoop_job(
    input_path,
    output_path,
    k,
    reducers,
    candidates_path=None
):
    streaming_jar = find_streaming_jar()

    if output_path.exists():
        shutil.rmtree(output_path)

    # files_to_ship = [MAPPER, REDUCER]

    # if candidates_path:
    #     files_to_ship.append(candidates_path)

    # files_argument = ",".join(
    #     str(path.resolve()) for path in files_to_ship
    # )
    files_to_ship = [
        f"{MAPPER.resolve()}#mapper.py",
        f"{REDUCER.resolve()}#reducer.py",
    ]

    # if candidates_path:
    #     files_to_ship.append(
    #         f"{candidates_path.resolve()}#candidates.txt"
    #     )
    candidate_filename = f"candidates_{k}.txt"

    if candidates_path:
        files_to_ship.append(
            f"{candidates_path.resolve()}#{candidate_filename}"
        )
        
    files_argument = ",".join(files_to_ship)

    mapper_command = (
        f"{shlex.quote(sys.executable)} mapper.py --k {k}"
    )

    if candidates_path:
        mapper_command += f" --candidates {candidate_filename}"

    reducer_command = f"{shlex.quote(sys.executable)} reducer.py"

    command = [
        "hadoop",
        "jar",
        str(streaming_jar),

        "-Dmapreduce.framework.name=local",

        # Force multiple input splits for our single input file.
        # "-Dmapreduce.input.fileinputformat.split.maxsize=4194304",
        "-Dmapreduce.input.fileinputformat.split.maxsize=4194304",
        "-Dmapreduce.input.fileinputformat.split.minsize=1",

        "-files",
        files_argument,

        "-input",
        str(input_path.resolve()),

        "-output",
        str(output_path.resolve()),

        "-mapper",
        mapper_command,

        "-combiner",
        reducer_command,

        "-reducer",
        reducer_command,

        "-numReduceTasks",
        str(reducers)
    ]

    print(f"\nRunning Hadoop Job: k={k}, reducers={reducers}")

    subprocess.run(command, check=True)


def apriori(input_path, minsup, reducers, run_dir):
    # Count transactions without loading the complete dataset into memory.
    if input_path.is_file():
        input_files = [input_path]
    else:
        input_files = sorted(
            p for p in input_path.iterdir() if p.is_file()
        )

    transaction_count = sum(
        sum(1 for _ in open(file, "r"))
        for file in input_files
    )
    min_count = math.ceil(minsup * transaction_count - 1e-12)

    print(f"Transactions: {transaction_count:,}")
    print(f"Minimum support: {minsup}")
    print(f"Minimum count: {min_count}")

    candidates_dir = run_dir / "candidates"
    candidates_dir.mkdir(parents=True, exist_ok=True)

    all_frequent = {}
    previous_frequent = set()

    k = 1
    total_start = time.perf_counter()

    while True:
        candidates_path = None

        # Generate candidates for k >= 2.
        if k >= 2:
            candidates = generate_candidates(previous_frequent, k)

            print(f"\nGenerated candidates for k={k}: {len(candidates):,}")

            if not candidates:
                break

            candidates_path = candidates_dir / f"candidates_{k}.txt"

            with open(candidates_path, "w") as file:
                for candidate in sorted(candidates):
                    file.write(",".join(map(str, candidate)) + "\n")

        output_path = run_dir / f"iteration_{k}"

        run_hadoop_job(
            input_path=input_path,
            output_path=output_path,
            k=k,
            reducers=reducers,
            candidates_path=candidates_path
        )

        counts = read_job_output(output_path)

        current_frequent = {
            itemset: count
            for itemset, count in counts.items()
            if count >= min_count
        }

        print(
            f"k={k}: "
            f"frequent itemsets={len(current_frequent):,}"
        )

        if not current_frequent:
            break

        all_frequent.update(current_frequent)

        previous_frequent = set(current_frequent.keys())
        k += 1

    elapsed = time.perf_counter() - total_start

    return {
        "algorithm": "Hadoop Streaming Apriori",
        "min_support": minsup,
        "minimum_count": min_count,
        "transactions": transaction_count,
        "reducers": reducers,
        "frequent_itemsets_count": len(all_frequent),
        "execution_time_seconds": elapsed,
        "frequent_itemsets": [
            {
                "items": list(itemset),
                "count": count,
                "support": count / transaction_count
            }
            for itemset, count in sorted(all_frequent.items())
        ]
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        default="data/kosarak_parts"
    )

    parser.add_argument(
        "--minsup",
        type=float,
        default=0.005
    )

    parser.add_argument(
        "--reducers",
        type=int,
        default=2
    )

    args = parser.parse_args()

    input_path = Path(args.input).resolve()

    run_name = f"minsup_{args.minsup}_reducers_{args.reducers}"
    run_dir = PROJECT_ROOT / "results/mapreduce" / run_name

    if run_dir.exists():
        shutil.rmtree(run_dir)

    run_dir.mkdir(parents=True)

    result = apriori(
        input_path=input_path,
        minsup=args.minsup,
        reducers=args.reducers,
        run_dir=run_dir
    )

    output_file = run_dir / "summary.json"

    with open(output_file, "w") as file:
        json.dump(result, file, indent=2)

    print("\n========== FINAL RESULTS ==========")
    print(f"Frequent itemsets: {result['frequent_itemsets_count']:,}")
    print(f"Execution time: {result['execution_time_seconds']:.2f} seconds")
    print(f"Output: {output_file}")


if __name__ == "__main__":
    main()