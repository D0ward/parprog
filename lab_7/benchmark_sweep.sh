#!/usr/bin/env bash
# Лабораторная №7: серия измерений и автоматическое построение графиков.
# Использование:
#   bash benchmark_sweep.sh START END
#   bash benchmark_sweep.sh START END MPI_LIST OMP_THREADS [RUNS]
# MPI_LIST: например 1,2,4,8. По умолчанию 10 замеров на конфигурацию.
# Последовательный алгоритм выполняется один раз за цикл, а не для каждой конфигурации.
set -Eeuo pipefail
export LC_ALL=C

if [[ $# != 2 && $# != 4 && $# != 5 ]]; then
    echo "Usage: bash $0 START END [MPI_LIST OMP_THREADS [RUNS]]" >&2
    exit 1
fi

start=$1
end=$2
runs=${5:-10}
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python=${PYTHON:-python3}
mpiexec=${MPIEXEC:-mpirun}
compiler=${MPICXX:-mpic++}
binary=${LAB7_BIN:-"$script_dir/lab7"}

# Проверяем аргументы и при необходимости определяем топологию CPU.
if [[ ! $start =~ ^(0|[1-9][0-9]*)$ || ! $end =~ ^(0|[1-9][0-9]*)$ ||
      ! $runs =~ ^[1-9][0-9]*$ ]]; then
    echo "START and END must be nonnegative integers, RUNS must be positive." >&2
    exit 1
fi

if [[ $# == 2 ]]; then
    # Linux: учитываем логические CPU, доступные текущему процессу.
    config=$("$python" - <<'PY'
import os
from pathlib import Path

try:
    cpus = os.sched_getaffinity(0)
    cores = set()
    for cpu in cpus:
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        cores.add(((topology / "physical_package_id").read_text().strip(),
                   (topology / "core_id").read_text().strip()))
    c, p = len(cores), len(cpus)
    if not 0 < c <= p:
        raise ValueError("invalid CPU topology")
except (AttributeError, OSError, ValueError):
    raise SystemExit("Cannot detect CPU topology; specify MPI_LIST OMP_THREADS.")

# Условия методички: p > c -> c MPI-процессов и не более p/c потоков.
# p == c -> c/2 MPI-процессов и 2 потока (если доступно >= 2 ядер).
if p > c:
    processes, threads = c, p // c
elif c >= 2:
    processes, threads = c // 2, 2
else:
    raise SystemExit("At least two logical CPUs are needed for the hybrid experiment.")
counts = [1]
while counts[-1] * 2 < processes:
    counts.append(counts[-1] * 2)
if counts[-1] != processes:
    counts.append(processes)
print(",".join(map(str, counts)), threads)
PY
)
    read -r mpi_list threads <<< "$config"
else
    mpi_list=$3
    threads=$4
fi
if [[ ! $mpi_list =~ ^[1-9][0-9]*(,[1-9][0-9]*)*$ || ! $threads =~ ^[1-9][0-9]*$ ]]; then
    echo "MPI_LIST must be a comma-separated list of positive integers; OMP_THREADS must be positive." >&2
    exit 1
fi

"$python" - "$start" "$end" "$mpi_list" "$threads" <<'PY'
import sys
a, b = map(int, sys.argv[1:3])
counts = list(map(int, sys.argv[3].split(",")))
threads = int(sys.argv[4])
if len(set(counts)) != len(counts):
    raise SystemExit("MPI_LIST must not contain duplicate process counts")
if max(counts) > 2**31 - 1 or threads > 2**31 - 1:
    raise SystemExit("Invalid process/thread count")
if not 0 <= a <= b < 2**63 - 1 or b - a + 1 > 2**31 - 1:
    raise SystemExit("Invalid interval for lab7.cpp")
PY

IFS=, read -r -a processes <<< "$mpi_list"

# Проверяем зависимости заранее, чтобы не потерять многочасовой эксперимент.
command -v "$mpiexec" >/dev/null
"$python" -c 'import matplotlib'
[[ -f "$script_dir/plot.py" ]] || { echo "plot.py not found" >&2; exit 1; }
if [[ ! -x $binary || ( -z ${LAB7_BIN:-} && "$script_dir/lab7.cpp" -nt $binary ) ]]; then
    "$compiler" -O2 -std=c++17 -fopenmp "$script_dir/lab7.cpp" -o "$binary"
fi
binary=$(cd -- "$(dirname -- "$binary")" && printf '%s/%s\n' "$PWD" "$(basename -- "$binary")")

# Open MPI часто привязывает один rank к одному ядру. Отключаем такую
# привязку, чтобы разные OpenMP-потоки могли работать на разных CPU.
# MPI_FLAGS позволяет переопределить параметры запуска для своего MPI.
mpi_flags=()
if [[ -v MPI_FLAGS ]]; then
    read -r -a mpi_flags <<< "$MPI_FLAGS"
elif "$mpiexec" --version 2>&1 | grep -Ei 'Open MPI|OpenRTE|PRRTE' >/dev/null; then
    mpi_flags=(--bind-to none)
fi

# Новый каталог для всех конфигураций одного эксперимента.
result_dir=$(mktemp -d "$script_dir/benchmark_sweep.XXXXXX")
scratch="$result_dir/current"
mkdir "$scratch"
trap 'echo "Experiment failed at line $LINENO. See $result_dir/run.log" >&2' ERR

summary_header='run,start,end,mpi_processes,total_threads,seconds,prime_count'
rank_header='run,rank,start,end,threads,seconds,prime_count'
printf '%s\n' "$summary_header" > "$result_dir/sequential_runs.csv"
for p in "${processes[@]}"; do
    mkdir "$result_dir/mpi_$p"
    printf '%s\n' "$summary_header" > "$result_dir/mpi_$p/parallel_runs.csv"
    printf '%s\n' "$rank_header" > "$result_dir/mpi_$p/rank_runs.csv"
done

echo "Range: [$start, $end]"
echo "MPI configurations: $mpi_list"
echo "OpenMP threads per MPI process: $threads"
echo "Repetitions: $runs sequential, $runs for each MPI configuration"
echo "Total launches: $((runs * (1 + ${#processes[@]})))"
echo "Results: $result_dir"

append_csv() {
    local number=$1 source=$2 destination=$3
    tail -n +2 "$source" | sed "s/^/$number,/" >> "$destination"
}

run_seq() {
    local i=$1
    echo "=== Run $i: sequential ===" >> "$result_dir/run.log"
    "$binary" seq "$start" "$end" "$scratch/sequential" >> "$result_dir/run.log" 2>&1
    if [[ ! -f "$result_dir/primes.txt" ]]; then
        cp "$scratch/sequential_primes.txt" "$result_dir/primes.txt"
    else
        cmp "$scratch/sequential_primes.txt" "$result_dir/primes.txt" >/dev/null
    fi
    append_csv "$i" "$scratch/sequential_summary.csv" "$result_dir/sequential_runs.csv"
    printf '  Sequential: %.6f s\n' "$(awk -F, 'NR==2 {print $5}' "$scratch/sequential_summary.csv")"
}

run_parallel() {
    local i=$1 p=$2
    local dir="$result_dir/mpi_$p"
    echo "=== Run $i: MPI=$p OMP=$threads ===" >> "$result_dir/run.log"
    "$mpiexec" "${mpi_flags[@]}" -np "$p" "$binary" mpi "$start" "$end" "$threads" "$scratch/parallel" >> "$result_dir/run.log" 2>&1
    # Проверяем результаты и фактическое число процессов/потоков.
    if ! cmp -s "$result_dir/primes.txt" "$scratch/parallel_primes.txt"; then
        echo "ERROR: prime lists differ (run $i, MPI=$p)" >&2
        return 1
    fi
    awk -F, -v p="$p" -v t="$threads" \
        'NR>1 {if ($4 != t) bad=1; n++} END {exit (bad || n != p)}' \
        "$scratch/parallel_ranks.csv" || {
        echo "ERROR: unexpected MPI/OpenMP configuration (run $i, MPI=$p)" >&2
        return 1
    }
    append_csv "$i" "$scratch/parallel_summary.csv" "$dir/parallel_runs.csv"
    append_csv "$i" "$scratch/parallel_ranks.csv" "$dir/rank_runs.csv"
    printf '  MPI=%s, OMP=%s: %.6f s\n' "$p" "$threads" \
        "$(awk -F, 'NR==2 {print $5}' "$scratch/parallel_summary.csv")"
}

for ((i=1; i<=runs; i++)); do
    echo "=== Cycle $i/$runs ==="
    # Десять последовательных запусков В СУММЕ, независимо от числа конфигураций.
    # Меняем порядок запусков между циклами.
    if (( i % 2 == 1 )); then
        run_seq "$i"
        for p in "${processes[@]}"; do run_parallel "$i" "$p"; done
    else
        for ((k=${#processes[@]}-1; k>=0; k--)); do
            run_parallel "$i" "${processes[k]}"
        done
        run_seq "$i"
    fi
done

# Получаем средние, статистику для каждого rank и сводную таблицу.
"$python" - "$result_dir" "$runs" "$threads" "$mpi_list" <<'PY'
import csv
import math
import statistics
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(sys.argv[1])
runs, threads = map(int, sys.argv[2:4])
configs = sorted(map(int, sys.argv[4].split(",")))
expected_runs = list(range(1, runs + 1))
stats = []

def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))

def write(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def average(group, label, p, rank=""):
    if sorted(int(r["run"]) for r in group) != expected_runs:
        raise ValueError(f"{label}: wrong number of runs")
    first = {k: v for k, v in group[0].items() if k not in ("run", "seconds")}
    for row in group:
        if {k: v for k, v in row.items() if k not in ("run", "seconds")} != first:
            raise ValueError(f"{label}: inconsistent metadata")
    values = [float(r["seconds"]) for r in group]
    if any(not math.isfinite(t) or t < 0 for t in values):
        raise ValueError(f"{label}: invalid timing")
    mean = statistics.fmean(values)
    stddev = statistics.stdev(values) if len(values) > 1 else 0.0
    stats.append(dict(algorithm=label, mpi_processes=p, rank=rank,
                      runs=runs, mean_s=mean, stddev_s=stddev,
                      min_s=min(values), max_s=max(values)))
    return {k: (mean if k == "seconds" else v)
            for k, v in group[0].items() if k != "run"}, stddev

seq, seq_stddev = average(read(root / "sequential_runs.csv"), "sequential", 1)
if (int(seq["mpi_processes"]), int(seq["total_threads"])) != (1, 1):
    raise ValueError("Unexpected sequential configuration")
t_seq = seq["seconds"]
if t_seq <= 0:
    raise ValueError("Sequential time must be positive")
write(root / "sequential_summary.csv", [seq])

comparison = []
for p in configs:
    d = root / f"mpi_{p}"
    par, stddev = average(read(d / "parallel_runs.csv"), "parallel", p)
    if (int(par["mpi_processes"]), int(par["total_threads"])) != (p, p * threads):
        raise ValueError(f"MPI={p}: wrong configuration")
    if any(seq[k] != par[k] for k in ("start", "end", "prime_count")):
        raise ValueError(f"MPI={p}: inconsistent interval or prime count")

    groups = {rank: [] for rank in range(p)}
    for row in read(d / "rank_runs.csv"):
        groups[int(row["rank"])].append(row)
    rank_means = []
    for rank in range(p):
        row, _ = average(groups[rank], "rank", p, rank)
        if int(row["threads"]) != threads:
            raise ValueError(f"MPI={p} rank={rank}: wrong thread count")
        rank_means.append(row)

    write(d / "parallel_summary.csv", [par])
    write(d / "parallel_ranks.csv", rank_means)
    t_par = par["seconds"]
    if t_par <= 0:
        raise ValueError(f"MPI={p}: mean time must be positive")
    speedup = t_seq / t_par
    efficiency = 100 * speedup / (p * threads)
    comparison.append(dict(start=seq["start"], end=seq["end"], runs=runs,
                           mpi_processes=p, omp_threads=threads,
                           total_threads=p*threads, sequential_s=t_seq,
                           sequential_stddev_s=seq_stddev, parallel_s=t_par,
                           parallel_stddev_s=stddev, speedup=speedup,
                           efficiency_percent=efficiency,
                           prime_count=seq["prime_count"]))
    print(f"MPI={p:3d} OMP={threads}: T={t_par:.6f}s S={speedup:.3f} E={efficiency:.2f}%")

write(root / "comparison.csv", comparison)
write(root / "timing_statistics.csv", stats)

# Сводные графики по всем конфигурациям.
graphs = root / "graphs"
graphs.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                     "axes.spines.right": False})
x = configs
title_suffix = f"({threads} пот. OpenMP на процесс, {runs} замеров)"

def plot_metric(name, ylabel, title, values, ideal=None, baseline=None,
                errors=None):
    fig, ax = plt.subplots(figsize=(8, 5))
    if errors is None:
        ax.plot(x, values, "o-", color="#4477AA", label="MPI + OpenMP")
    else:
        ax.errorbar(x, values, yerr=errors, fmt="o-", capsize=4,
                    color="#4477AA", label="MPI + OpenMP")
    if ideal is not None:
        ax.plot(x, ideal, "--", color="#888888", label="Идеальное значение")
    if baseline is not None:
        ax.axhline(baseline, color="#BB5522", linestyle="--",
                   label="Последовательный алгоритм")
    ax.set(title=f"{title}\n{title_suffix}", xlabel="Число процессов MPI",
           ylabel=ylabel, xticks=x)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(graphs / name, dpi=200)
    plt.close(fig)

plot_metric("time_vs_mpi.png", "Время, с", "Время выполнения",
            [r["parallel_s"] for r in comparison], baseline=t_seq,
            errors=[r["parallel_stddev_s"] for r in comparison])
plot_metric("speedup_vs_mpi.png", "Ускорение, раз", "Ускорение",
            [r["speedup"] for r in comparison], ideal=[p*threads for p in x])
plot_metric("efficiency_vs_mpi.png", "Эффективность, %", "Эффективность",
            [r["efficiency_percent"] for r in comparison], ideal=[100]*len(x))

if min(r["parallel_s"] for r in comparison) < 30:
    print("WARNING: at least one mean parallel time is below 30 s.")
    print("Adjust the interval if a 30 s minimum is required for all configurations.")
PY

# Для каждой конфигурации строим отдельную диаграмму нагрузки процессов,
# графики сравнения с одним и тем же последовательным алгоритмом.
export MPLBACKEND=Agg
for p in "${processes[@]}"; do
    dir="$result_dir/mpi_$p"
    "$python" "$script_dir/plot.py" \
        --seq "$result_dir/sequential_summary.csv" \
        --parallel "$dir/parallel_summary.csv" \
        --ranks "$dir/parallel_ranks.csv" \
        --out "$dir/graphs"
done

echo "All measurements and graphs completed: $result_dir"
