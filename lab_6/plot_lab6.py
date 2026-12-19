#!/usr/bin/env python3
"""Build a benchmark comparison from MPI measurements and OpenMP report data."""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


PLOTS = (
    ("time", "Время решения", "Время, с", "mean_total_s"),
    ("speedup", "Ускорение", "Ускорение", "speedup"),
    ("efficiency", "Эффективность", "Эффективность, %", "efficiency_pct"),
)


def read_rows(path, columns):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(columns).issubset(reader.fieldnames or []):
            raise ValueError(f"{path}: нужны столбцы {', '.join(columns)}.")
        has_rows = False
        for row in reader:
            try:
                values = [convert(row[column]) for column, convert in columns.items()]
                if any(value <= 0 or not math.isfinite(value) for value in values):
                    raise ValueError
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"{path}:{reader.line_num}: некорректный замер.") from None
            yield values
            has_rows = True
        if not has_rows:
            raise ValueError(f"{path}: в файле нет замеров.")


def result(implementation, n, workers, runs, seconds, baseline):
    speedup = baseline / seconds
    return {
        "implementation": implementation,
        "n": n,
        "workers": workers,
        "runs": runs,
        "mean_total_s": seconds,
        "baseline_s": baseline,
        "speedup": speedup,
        "efficiency_pct": 100 * speedup / workers,
    }


def summarize_mpi(paths):
    samples = defaultdict(list)
    columns = {"n": int, "workers": int, "total_s": float}
    for path in paths:
        for n, workers, seconds in read_rows(path, columns):
            samples[n, workers].append(seconds)

    results = defaultdict(list)
    means = {key: mean(times) for key, times in samples.items()}
    for (n, workers), seconds in sorted(means.items()):
        baseline = means.get((n, 1))
        if baseline is None:
            raise ValueError(f"MPI, N={n}: отсутствует базовый замер workers=1.")
        results[n].append(result("MPI", n, workers, len(samples[n, workers]), seconds, baseline))
    return results


def read_openmp(path):
    results = defaultdict(list)
    baselines = {}
    seen = set()
    columns = {"n": int, "workers": int, "mean_total_s": float,
               "seq_total_s": float, "runs": int}
    for n, workers, seconds, baseline, runs in sorted(read_rows(path, columns)):
        if (n, workers) in seen or baselines.setdefault(n, baseline) != baseline:
            raise ValueError(f"{path}: повтор точки или разные последовательные базы для N={n}.")
        seen.add((n, workers))
        results[n].append(result("OpenMP", n, workers, runs, seconds, baseline))
    return results


def write_summary(path, datasets):
    columns = ["implementation", "n", "workers", "runs", "mean_total_s", "baseline_s",
               "speedup", "efficiency_pct"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for dataset in datasets:
            for rows in dataset.values():
                writer.writerows(rows)


def save_plots(output, datasets):
    for n in datasets[0]:
        all_workers = sorted({row["workers"] for dataset in datasets
                              for row in dataset[n]})
        for filename, title, ylabel, metric in PLOTS:
            fig, ax = plt.subplots(figsize=(7.4, 4.5), constrained_layout=True)
            for dataset, marker in zip(datasets, ("o", "s")):
                rows = dataset[n]
                ax.plot([row["workers"] for row in rows],
                        [row[metric] for row in rows],
                        marker=marker, label=rows[0]["implementation"])
            ax.set(
                title=f"{title} при N = {n}",
                xlabel="Число процессов MPI / потоков OpenMP",
                ylabel=ylabel,
                xticks=all_workers,
            )
            ax.grid(alpha=0.3)
            ax.legend()
            fig.savefig(output / f"{filename}_N{n}.png", dpi=180)
            plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Графики времени, ускорения и эффективности.")
    parser.add_argument("mpi_csv", nargs="+", type=Path, help="CSV-файлы с замерами MPI")
    parser.add_argument("--openmp", type=Path, help="CSV со средними временами OpenMP из ЛР №3")
    parser.add_argument("--out", type=Path, default=Path("plots"), help="Папка для результатов")
    args = parser.parse_args()

    try:
        mpi = summarize_mpi(args.mpi_csv)
        datasets = [mpi]
        if args.openmp is not None:
            openmp = read_openmp(args.openmp)
            missing = sorted(mpi.keys() - openmp.keys())
            if missing:
                sizes = ", ".join(map(str, missing))
                raise ValueError(f"В CSV OpenMP отсутствуют замеры для N: {sizes}.")
            datasets.append({n: openmp[n] for n in mpi})
        args.out.mkdir(parents=True, exist_ok=True)
        write_summary(args.out / "summary.csv", datasets)
        save_plots(args.out, datasets)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
