#!/usr/bin/env bash
# Usage: bash benchmark_balance.sh [START END MPI_LIST THREADS RUNS CHUNK]
set -euo pipefail

if (( $# > 6 )); then
    echo "Usage: $0 [START END MPI_LIST THREADS RUNS CHUNK]" >&2
    exit 2
fi
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
"${PYTHON:-python3}" - "${1:-2}" "${2:-50000000}" "${3:-1,2,4,8}" \
    "${4:-2}" "${5:-10}" "${6:-4096}" <<'PY'
import csv
import math
import os
import shlex
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

start, end, mpi_list, threads, runs, chunk = sys.argv[1:]
a, b, t, repeat, block = map(int, (start, end, threads, runs, chunk))
process_counts = sorted(map(int, mpi_list.split(",")))
if not (0 <= a <= b < 2**63 - 1 and b - a + 1 <= 2**31 - 1):
    raise SystemExit("Invalid search range")
if (not 1 <= t < 2**31 or repeat < 1 or not 1 <= block < 2**31
        or any(p < 1 or p >= 2**31 for p in process_counts)
        or len(process_counts) != len(set(process_counts))):
    raise SystemExit("Specify positive counts and unique MPI configurations")

launcher = os.environ.get("MPIEXEC", "mpirun")
version = subprocess.run([launcher, "--version"], capture_output=True, text=True)
if "MPI_FLAGS" in os.environ:
    mpi_flags = shlex.split(os.environ["MPI_FLAGS"])
elif any(s in version.stdout + version.stderr for s in ("Open MPI", "OpenRTE", "PRRTE")):
    mpi_flags = ["--bind-to", "none"]
else:
    mpi_flags = []

out = Path(tempfile.mkdtemp(prefix="balance_", dir=Path.cwd()))
print(f"Results: {out}", flush=True)
print(f"Range [{a}, {b}]; MPI={process_counts}; OpenMP={t}; "
      f"chunk={block}; repeats={repeat}", flush=True)
program = out / "lab7_balance"
with (out / "run.log").open("w", encoding="utf-8") as log:
    def execute(args):
        log.write(shlex.join(map(str, args)) + "\n")
        log.flush()
        subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, check=True)

    execute([os.environ.get("MPICXX", "mpic++"), "-O2", "-std=c++17",
             "-fopenmp", "lab7_balance.cpp", "-o", str(program)])

    def read(path):
        with path.open(newline="") as file:
            return list(csv.DictReader(file))

    def append(path, rows):
        with path.open("a", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            if file.tell() == 0:
                writer.writeheader()
            writer.writerows(rows)

    seq_times = []
    times = {(mode, p): [] for p in process_counts for mode in ("mpi", "cyclic")}
    rank_times = {key: [[] for _ in range(key[1])] for key in times}

    with tempfile.TemporaryDirectory(prefix="scratch_", dir=out) as tmp:
        tmp = Path(tmp)
        reference = out / "primes.txt"

        def run(mode, p, iteration):
            prefix = tmp / mode
            if mode == "seq":
                execute([str(program), mode, start, end, str(prefix)])
            else:
                cmd = [launcher, *mpi_flags, "-np", str(p), str(program),
                       mode, start, end, threads, str(prefix)]
                if mode == "cyclic":
                    cmd.append(chunk)
                execute(cmd)

            primes = Path(str(prefix) + "_primes.txt")
            if mode == "seq" and iteration == 1:
                primes.replace(reference)
            elif subprocess.run(["cmp", "-s", str(reference), str(primes)]).returncode:
                raise RuntimeError(f"Different prime lists: {mode}, P={p}, run={iteration}")

            summary, = read(Path(str(prefix) + "_summary.csv"))
            seconds = float(summary["seconds"])
            expected_threads = 1 if mode == "seq" else p * t
            if ((int(summary["start"]), int(summary["end"])) != (a, b)
                    or int(summary["mpi_processes"]) != p
                    or int(summary["total_threads"]) != expected_threads
                    or not math.isfinite(seconds) or seconds <= 0):
                raise RuntimeError(f"Invalid summary: {mode}, P={p}, run={iteration}")
            if mode == "seq":
                seq_times.append(seconds)
            else:
                ranks = sorted(read(Path(str(prefix) + "_ranks.csv")),
                               key=lambda row: int(row["rank"]))
                if [int(row["rank"]) for row in ranks] != list(range(p)):
                    raise RuntimeError(f"Unexpected MPI ranks: {mode}, P={p}")
                for rank, row in enumerate(ranks):
                    value = float(row["seconds"])
                    if int(row["threads"]) != t or not math.isfinite(value) or value < 0:
                        raise RuntimeError(f"Unexpected rank data: {mode}, P={p}, rank={rank}")
                    rank_times[mode, p][rank].append(value)
                append(out / "rank_runs.csv",
                       [dict(run=iteration, mode=mode, mpi_processes=p, **row)
                        for row in ranks])
                times[mode, p].append(seconds)

            append(out / "runs.csv", [dict(run=iteration, mode=mode, **summary)])
            print(f"Run {iteration:2d}/{repeat}: {mode:6s} MPI={p:2d}  {seconds:9.4f} s",
                  flush=True)

        configurations = [(mode, p) for p in process_counts for mode in ("mpi", "cyclic")]
        for iteration in range(1, repeat + 1):
            if iteration % 2:
                run("seq", 1, iteration)
                order = configurations
            else:
                order = reversed(configurations)
            for mode, p in order:
                run(mode, p, iteration)
            if iteration % 2 == 0:
                run("seq", 1, iteration)

seq = statistics.fmean(seq_times)
comparison = []
local_means = {key: [statistics.fmean(values) for values in ranks]
               for key, ranks in rank_times.items()}
rank_rows = []

for p in process_counts:
    old = statistics.fmean(times["mpi", p])
    new = statistics.fmean(times["cyclic", p])
    speed_old, speed_new = seq / old, seq / new
    eff_old, eff_new = 100 * speed_old / (p*t), 100 * speed_new / (p*t)
    balance_old, balance_new = [
        100 * statistics.fmean(local_means[mode, p]) / max(local_means[mode, p])
        for mode in ("mpi", "cyclic")
    ]
    row = dict(start=a, end=b, mpi_processes=p, omp_threads=t, runs=repeat,
               chunk_size=block, sequential_s=seq, block_s=old, cyclic_s=new,
               time_reduction_percent=100 * (old-new) / old,
               speedup_block=speed_old, speedup_cyclic=speed_new,
               efficiency_block_percent=eff_old, efficiency_cyclic_percent=eff_new,
               efficiency_gain_pp=eff_new-eff_old,
               balance_block_percent=balance_old, balance_cyclic_percent=balance_new)
    comparison.append(row)
    for mode in ("mpi", "cyclic"):
        for rank, values in enumerate(rank_times[mode, p]):
            rank_rows.append(dict(mpi_processes=p, mode=mode, rank=rank, runs=repeat,
                                  mean_s=statistics.fmean(values),
                                  stdev_s=statistics.stdev(values) if repeat > 1 else 0))
    print(f"MPI={p}: {old:.4f} → {new:.4f} s, "
          f"time reduction {row['time_reduction_percent']:+.2f}%, "
          f"efficiency {eff_old:.2f} → {eff_new:.2f}%, "
          f"balance {balance_old:.2f} → {balance_new:.2f}%", flush=True)

append(out / "comparison.csv", comparison)
append(out / "rank_summary.csv", rank_rows)

for p in process_counts:
    fig, ax = plt.subplots(figsize=(max(7, min(18, p * 0.65)), 4.5))
    ranks = range(p)
    ax.bar([r - .2 for r in ranks], local_means["mpi", p], .4, label="Блочное")
    ax.bar([r + .2 for r in ranks], local_means["cyclic", p], .4,
           label="Блочно-циклическое")
    if p <= 24:
        ax.set_xticks(list(ranks))
    ax.set(title=f"Распределение нагрузки: {p} процессов MPI",
           xlabel="Ранг MPI", ylabel="Среднее локальное время, с")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / f"load_mpi_{p}.png", dpi=180)
    plt.close(fig)

metrics = [
    ("Время, с", "block_s", "cyclic_s"),
    ("Ускорение, раз", "speedup_block", "speedup_cyclic"),
    ("Эффективность, %", "efficiency_block_percent", "efficiency_cyclic_percent"),
]
fig, axes = plt.subplots(1, 3, figsize=(12, 4))
for ax, (title, old, new) in zip(axes, metrics):
    ax.plot(process_counts, [r[old] for r in comparison], "o-", label="Блочное")
    ax.plot(process_counts, [r[new] for r in comparison], "s-", label="Блочно-циклическое")
    ax.set(xlabel="Число процессов MPI", ylabel=title, xticks=process_counts)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=.25)
axes[0].legend()
fig.tight_layout()
fig.savefig(out / "comparison.png", dpi=180)
plt.close(fig)

print(f"Finished. Results: {out}")
PY
