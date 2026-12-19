#!/usr/bin/env python3
"""Сравнение времени генерации и рассылки полного массива в MPI.

Сборка и эксперимент с Open MPI:
    mpicxx -O2 -std=c++17 lab5_generation.cpp -o lab5_generation
    python -m pip install matplotlib
    python plot_generation.py --run ./lab5_generation --mpi-arg=--oversubscribe

По готовому CSV:
    python plot_generation.py --input generation_results.csv
"""

import argparse
import csv
import io
import math
from pathlib import Path
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


FIELDS = (
    "processes", "count", "repeats", "method", "generation_us",
    "collective_us", "total_us",
)
METRICS = FIELDS[4:]
METHODS = {
    "broadcast": "Один процесс + Broadcast",
    "allgather": "Все процессы + Allgather",
}


def read_results(stream):
    reader = csv.DictReader(stream)
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("CSV должен содержать заголовок из lab5_generation.")

    results = {}
    parameters = set()
    for row in reader:
        if all(row[field] == field for field in FIELDS):
            continue
        try:
            p, count, repeats = (int(row[field]) for field in FIELDS[:3])
            method = row["method"]
            values = tuple(float(row[field]) for field in METRICS)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Некорректная строка CSV: {reader.line_num}.") from error
        key = (p, method)
        if min(p, count, repeats) < 1 or method not in METHODS or key in results:
            raise ValueError(f"Некорректная или повторная конфигурация: {key}.")
        if any(not math.isfinite(value) or value < 0 for value in values):
            raise ValueError(f"Некорректное время: {key}.")
        parameters.add((count, repeats))
        results[key] = values

    if len(parameters) != 1:
        raise ValueError("Для сравнения нужны данные с одинаковым размером и числом повторов.")
    for p in {p for p, _ in results}:
        if any((p, method) not in results for method in METHODS):
            raise ValueError(f"Для {p} процессов нужны результаты обеих схем.")
    return parameters.pop(), results


def run_benchmark(args):
    executable = str(args.run.resolve(strict=True))
    results = {}
    for p in sorted(set(args.processes)):
        print(f"MPI: {p} процесс(ов)", file=sys.stderr, flush=True)
        completed = subprocess.run(
            [args.launcher, *args.mpi_arg, "-n", str(p), executable,
             str(args.count), str(args.repeats)],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
        params, measured = read_results(io.StringIO(completed.stdout))
        if params != (args.count, args.repeats) or set(measured) != {
            (p, method) for method in METHODS
        }:
            raise ValueError(f"Неожиданные параметры замера для {p} процессов.")
        results.update(measured)

    args.input.parent.mkdir(parents=True, exist_ok=True)
    with args.input.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        for (p, method), times in sorted(results.items()):
            writer.writerow((p, args.count, args.repeats, method, *times))
    return (args.count, args.repeats), results


def plot_results(parameters, results, output_dir):
    count, repeats = parameters
    process_counts = sorted({p for p, _ in results})
    output_dir.mkdir(parents=True, exist_ok=True)

    def plot_metric(ax, metric_index, title):
        for method, label in METHODS.items():
            ax.plot(
                process_counts,
                [results[(p, method)][metric_index] / 1000 for p in process_counts],
                marker="o",
                label=label,
            )
        ax.set(title=title, xlabel="Число процессов MPI", ylabel="Среднее время, мс")
        ax.set_xticks(process_counts)
        ax.set_ylim(bottom=0)
        ax.grid(alpha=0.3)
        ax.legend()

    subtitle = f"{count:,} элементов, {repeats} повторов".replace(",", " ")
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    plot_metric(ax, 2, f"Генерация и распределение полного массива\n{subtitle}")
    fig.savefig(output_dir / "generation_total.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(9, 8), constrained_layout=True)
    fig.suptitle(subtitle)
    plot_metric(axes[0], 0, "Генерация массива")
    plot_metric(axes[1], 1, "Коллективная операция с ожиданием")
    fig.savefig(output_dir / "generation_phases.png", dpi=180)
    plt.close(fig)


def positive_int(argument):
    value = int(argument)
    if value < 1:
        raise argparse.ArgumentTypeError("ожидается положительное число")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, metavar="EXE")
    parser.add_argument("--input", type=Path, default=Path("generation_results.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("generation_plots"))
    parser.add_argument("--launcher", default="mpiexec")
    parser.add_argument("--mpi-arg", action="append", default=[])
    parser.add_argument("--count", type=positive_int, default=10_000_000)
    parser.add_argument("--repeats", type=positive_int, default=100)
    parser.add_argument("--processes", type=positive_int, nargs="+", default=range(1, 17))
    args = parser.parse_args()
    try:
        if args.run is not None:
            parameters, results = run_benchmark(args)
        else:
            with args.input.open(encoding="utf-8-sig", newline="") as stream:
                parameters, results = read_results(stream)
        plot_results(parameters, results, args.output_dir)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
