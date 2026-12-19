#!/usr/bin/env bash
# Лабораторная №7: серия измерений и автоматическое построение графиков.
# Использование:
#   bash benchmark.sh START END
#   bash benchmark.sh START END MPI_PROCESSES OMP_THREADS [RUNS]
# По умолчанию RUNS=10 для каждого алгоритма и каждого MPI-процесса.
set -Eeuo pipefail
export LC_ALL=C

if [[ $# != 2 && $# != 4 && $# != 5 ]]; then
    echo "Usage: bash $0 START END [MPI_PROCESSES OMP_THREADS [RUNS]]" >&2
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
    raise SystemExit("Cannot detect CPU topology; specify MPI_PROCESSES OMP_THREADS.")

# Условия методички: p > c -> c MPI-процессов и не более p/c потоков.
# p == c -> c/2 MPI-процессов и 2 потока (если доступно >= 2 ядер).
if p > c:
    processes, threads = c, p // c
elif c >= 2:
    processes, threads = c // 2, 2
else:
    raise SystemExit("At least two logical CPUs are needed for the hybrid experiment.")
print(processes, threads)
PY
)
    read -r processes threads <<< "$config"
else
    processes=$3
    threads=$4
fi
if [[ ! $processes =~ ^[1-9][0-9]*$ || ! $threads =~ ^[1-9][0-9]*$ ]]; then
    echo "MPI_PROCESSES and OMP_THREADS must be positive integers." >&2
    exit 1
fi

"$python" - "$start" "$end" <<'PY'
import sys
a, b = map(int, sys.argv[1:])
if not 0 <= a <= b < 2**63 - 1 or b - a + 1 > 2**31 - 1:
    raise SystemExit("Invalid interval for lab7.cpp")
PY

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

# Каждый эксперимент получает новую папку; прошлые результаты не стираются.
result_dir=$(mktemp -d "$script_dir/benchmark.XXXXXX")
scratch="$result_dir/current"
mkdir "$scratch"
trap 'echo "Experiment stopped at line $LINENO. Existing results: $result_dir" >&2' ERR

printf 'run,start,end,mpi_processes,total_threads,seconds,prime_count\n' > "$result_dir/sequential_runs.csv"
printf 'run,start,end,mpi_processes,total_threads,seconds,prime_count\n' > "$result_dir/parallel_runs.csv"
printf 'run,rank,start,end,threads,seconds,prime_count\n' > "$result_dir/rank_runs.csv"

echo "Range: [$start, $end]"
echo "MPI processes: $processes; OpenMP threads per process: $threads"
echo "Runs per algorithm: $runs (total: $((2 * runs)))"
echo "Measurements per MPI rank: $runs (collected in the same parallel runs)"
echo "Results: $result_dir"

# Сохраняем каждое измерение с номером запуска.
append_csv() {
    local number=$1 source=$2 destination=$3
    tail -n +2 "$source" | sed "s/^/$number,/" >> "$destination"
}

for ((i=1; i<=runs; i++)); do
    echo "=== Run $i/$runs ==="

    # Чередование порядка снижает влияние прогрева и изменения частоты CPU.
    if (( i % 2 == 1 )); then
        "$binary" seq "$start" "$end" "$scratch/sequential" >> "$result_dir/run.log" 2>&1
        "$mpiexec" "${mpi_flags[@]}" -np "$processes" "$binary" mpi "$start" "$end" "$threads" "$scratch/parallel" >> "$result_dir/run.log" 2>&1
    else
        "$mpiexec" "${mpi_flags[@]}" -np "$processes" "$binary" mpi "$start" "$end" "$threads" "$scratch/parallel" >> "$result_dir/run.log" 2>&1
        "$binary" seq "$start" "$end" "$scratch/sequential" >> "$result_dir/run.log" 2>&1
    fi

    # Сравниваем не только количество, но и сами найденные простые числа.
    if ! cmp -s "$scratch/sequential_primes.txt" "$scratch/parallel_primes.txt"; then
        echo "ERROR: prime lists differ in run $i" >&2
        exit 1
    fi
    if (( i == 1 )); then
        cp "$scratch/sequential_primes.txt" "$result_dir/primes.txt"
    elif ! cmp -s "$scratch/sequential_primes.txt" "$result_dir/primes.txt"; then
        echo "ERROR: prime list changed in run $i" >&2
        exit 1
    fi

    # Убедимся, что все MPI-процессы получили заданное число потоков.
    awk -F, -v p="$processes" -v t="$threads" \
        'NR>1 {if ($4 != t) bad=1; n++} END {exit (bad || n != p)}' \
        "$scratch/parallel_ranks.csv" || {
        echo "ERROR: actual MPI/OpenMP configuration differs in run $i" >&2
        exit 1
    }

    append_csv "$i" "$scratch/sequential_summary.csv" "$result_dir/sequential_runs.csv"
    append_csv "$i" "$scratch/parallel_summary.csv" "$result_dir/parallel_runs.csv"
    append_csv "$i" "$scratch/parallel_ranks.csv" "$result_dir/rank_runs.csv"
    seq_time=$(awk -F, 'NR==2 {print $5}' "$scratch/sequential_summary.csv")
    par_time=$(awk -F, 'NR==2 {print $5}' "$scratch/parallel_summary.csv")
    printf 'Sequential: %.6f s | Parallel: %.6f s\n' "$seq_time" "$par_time"
done

# Усредняем значения времени, сохраняя формат CSV для plot.py.
"$python" - "$result_dir" "$runs" "$processes" "$threads" <<'PY'
import csv
import math
import statistics
import sys
from pathlib import Path

root = Path(sys.argv[1])
runs, processes, threads = map(int, sys.argv[2:])

def read(name):
    with (root / name).open(newline="") as f:
        return list(csv.DictReader(f))

def write(name, rows):
    with (root / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

expected_runs = list(range(1, runs + 1))
stats = []

def average(group, label):
    if sorted(int(r["run"]) for r in group) != expected_runs:
        raise ValueError(f"{label}: incomplete or duplicate measurements")
    first = {k: v for k, v in group[0].items() if k not in ("run", "seconds")}
    for row in group:
        if {k: v for k, v in row.items() if k not in ("run", "seconds")} != first:
            raise ValueError(f"{label}: inconsistent experiment parameters")
    times = [float(r["seconds"]) for r in group]
    if any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError(f"{label}: invalid timing")
    mean = statistics.fmean(times)
    stats.append({
        "algorithm_or_rank": label, "runs": len(times), "mean_s": mean,
        "stddev_s": statistics.stdev(times) if len(times) > 1 else 0.0,
        "min_s": min(times), "max_s": max(times)
    })
    return {k: (mean if k == "seconds" else v)
            for k, v in group[0].items() if k != "run"}

seq = average(read("sequential_runs.csv"), "sequential")
par = average(read("parallel_runs.csv"), "parallel")

if any(seq[k] != par[k] for k in ("start", "end", "prime_count")):
    raise ValueError("Sequential and parallel results are different")
if (int(seq["mpi_processes"]), int(seq["total_threads"])) != (1, 1):
    raise ValueError("Unexpected sequential configuration")
if (int(par["mpi_processes"]), int(par["total_threads"])) != (processes, processes * threads):
    raise ValueError("Unexpected parallel configuration")

rank_rows = read("rank_runs.csv")
if {int(r["rank"]) for r in rank_rows} != set(range(processes)):
    raise ValueError("Unexpected MPI ranks")
groups = {rank: [] for rank in range(processes)}
for row in rank_rows:
    groups[int(row["rank"])].append(row)
rank_means = [average(groups[rank], f"rank_{rank}") for rank in range(processes)]

write("sequential_summary.csv", [seq])
write("parallel_summary.csv", [par])
write("parallel_ranks.csv", rank_means)
write("timing_statistics.csv", stats)

t_seq = float(seq["seconds"])
t_par = float(par["seconds"])
if t_seq <= 0 or t_par <= 0:
    raise ValueError("Choose a larger interval: mean timing must be positive")
print(f"Mean sequential: {t_seq:.6f} s")
print(f"Mean parallel:   {t_par:.6f} s")
print(f"Speedup:         {t_seq / t_par:.4f}")
print(f"Efficiency:      {100 * t_seq / t_par / (processes * threads):.2f}%")
if t_par < 30:
    print("WARNING: Mean parallel runtime is below 30 s; choose a larger interval for the lab.")
PY

# Передаём средние времена ранее написанному скрипту графиков.
"$python" "$script_dir/plot.py" \
    --seq "$result_dir/sequential_summary.csv" \
    --parallel "$result_dir/parallel_summary.csv" \
    --ranks "$result_dir/parallel_ranks.csv" \
    --out "$result_dir/graphs"

echo "Done. Results: $result_dir"
