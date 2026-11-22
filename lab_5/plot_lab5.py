#!/usr/bin/env python3
"""Строит три графика сравнения MPI и OpenMP по данным лабораторных №5 и №1.

Linux (Open MPI):
    mpicxx -O2 -std=c++17 lab5.cpp -o lab5
    python3 -m pip install matplotlib
    python3 plot_lab5.py --run ./lab5 --launcher mpiexec --mpi-arg=--oversubscribe

MPICH: python3 plot_lab5.py --run ./lab5
По готовому CSV: python3 plot_lab5.py --input mpi_results.csv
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


ARRAY_SIZE = 10_000_000
REPEATS = 100
PROCESS_COUNTS = tuple(range(1, 17))
CSV_FIELDS = ("processes", "count", "repeats", "time_us")

# Средние времена из таблицы 2 лабораторной №1, мкс.
OPENMP_TIMES = (
    17640.935, 9166.194, 6116.430, 4865.211,
    4601.818, 3844.672, 3985.288, 3231.337,
    3679.460, 3944.265, 3438.677, 3608.259,
    3623.005, 3427.973, 3446.167, 3335.969,
)


def read_rows(stream):
    reader = csv.DictReader(stream)
    if not reader.fieldnames or not set(CSV_FIELDS).issubset(reader.fieldnames):
        raise ValueError("Ожидаются поля processes,count,repeats,time_us.")

    times = {}
    for row in reader:
        # Допускаются повторяющиеся заголовки при объединении отдельных замеров.
        if all(row[field] == field for field in CSV_FIELDS):
            continue
        try:
            processes, count, repeats = (int(row[field]) for field in CSV_FIELDS[:3])
            time_us = float(row["time_us"])
        except (TypeError, ValueError) as error:
            raise ValueError(f"Строка {reader.line_num}: некорректные данные.") from error

        if count != ARRAY_SIZE or repeats != REPEATS:
            raise ValueError(
                f"Строка {reader.line_num}: сравнение требует "
                f"{ARRAY_SIZE} элементов и {REPEATS} повторов."
            )
        if processes not in PROCESS_COUNTS or processes in times:
            raise ValueError(f"Некорректное или повторное число процессов: {processes}.")
        if not math.isfinite(time_us) or time_us <= 0:
            raise ValueError(f"Некорректное время для {processes} процессов.")
        times[processes] = time_us
    return times


def run_benchmark(executable, launcher, launcher_args, output_csv):
    executable = executable.resolve(strict=True)
    times = {}
    for processes in PROCESS_COUNTS:
        print(f"MPI: {processes} процесс(ов) из {len(PROCESS_COUNTS)}", file=sys.stderr)
        result = subprocess.run(
            [
                launcher, *launcher_args, "-n", str(processes), str(executable),
                str(ARRAY_SIZE), str(REPEATS),
            ],
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
        measured = read_rows(io.StringIO(result.stdout))
        if measured.keys() != {processes}:
            raise ValueError(f"Ожидался один результат для {processes} процессов.")
        times.update(measured)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(CSV_FIELDS)
        for processes, time_us in sorted(times.items()):
            writer.writerow((processes, ARRAY_SIZE, REPEATS, f"{time_us:.6f}"))
    return times


def save_plot(output, title, ylabel, mpi_values, openmp_values):
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    mpi_counts = sorted(mpi_values)
    ax.plot(mpi_counts, [mpi_values[p] for p in mpi_counts], "o-", label="MPI")
    ax.plot(PROCESS_COUNTS, openmp_values, "s--", label="OpenMP (ЛР №1)")
    ax.set(
        title=title,
        xlabel="Число процессов MPI / потоков OpenMP",
        ylabel=ylabel,
        xticks=PROCESS_COUNTS,
        ylim=(0, None),
    )
    ax.grid(alpha=0.3)
    ax.legend()
    fig.savefig(output, dpi=200)
    plt.close(fig)


def plot_results(times, output_dir):
    if 1 not in times:
        raise ValueError("Для расчёта ускорения необходим замер MPI с одним процессом.")

    output_dir.mkdir(parents=True, exist_ok=True)

    # Ускорение каждой технологии считается от её собственного T(1).
    mpi_speedup = {p: times[1] / time for p, time in times.items()}
    openmp_speedup = [OPENMP_TIMES[0] / time for time in OPENMP_TIMES]

    save_plot(
        output_dir / "time.png", "Время поиска максимума", "Среднее время, мкс",
        times, OPENMP_TIMES,
    )
    save_plot(
        output_dir / "speedup.png", "Ускорение", "Ускорение T(1) / T(p)",
        mpi_speedup, openmp_speedup,
    )
    save_plot(
        output_dir / "efficiency.png", "Эффективность", "Эффективность, %",
        {p: 100 * speedup / p for p, speedup in mpi_speedup.items()},
        [100 * speedup / p for p, speedup in zip(PROCESS_COUNTS, openmp_speedup)],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, metavar="EXE", help="запустить замеры")
    parser.add_argument(
        "--input", type=Path, default=Path("mpi_results.csv"),
        help="путь к CSV (при --run сюда будут записаны результаты)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("lab5_plots"), help="папка для графиков"
    )
    parser.add_argument("--launcher", default="mpiexec", help="команда запуска MPI")
    parser.add_argument(
        "--mpi-arg", action="append", default=[], help="дополнительный аргумент MPI"
    )
    args = parser.parse_args()

    try:
        if args.run is None:
            with args.input.open(encoding="utf-8-sig", newline="") as stream:
                times = read_rows(stream)
        else:
            times = run_benchmark(args.run, args.launcher, args.mpi_arg, args.input)
        plot_results(times, args.output_dir)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
