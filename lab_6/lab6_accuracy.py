#!/usr/bin/env python3
"""Measure the solution error of lab6_mpi and plot its dependence on N."""

import argparse
import csv
import io
import math
from pathlib import Path
import subprocess
from statistics import mean


DEFAULT_SIZES = (500, 1000, 1500, 2000, 2500, 3000)
SAMPLE_COLUMNS = ("n", "workers", "repeat", "seed", "max_error")
SUMMARY_COLUMNS = ("n", "workers", "runs", "min_error", "mean_error", "max_error")


def measure(executable, launcher, processes, n, repeats):
    cmd = [launcher, "-n", str(processes), str(executable), str(n), str(repeats)]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, check=True)
    reader = csv.DictReader(io.StringIO(result.stdout))
    if not set(SAMPLE_COLUMNS).issubset(reader.fieldnames or ()):
        raise ValueError(f"N={n}: программа не вывела ожидаемый заголовок CSV.")

    samples = []
    for expected_repeat, row in enumerate(reader, 1):
        try:
            values = [int(row[name]) for name in SAMPLE_COLUMNS[:-1]]
            error = float(row["max_error"])
        except (TypeError, ValueError):
            raise ValueError(f"N={n}: некорректная запись CSV на строке {reader.line_num}.") from None
        size, workers, repeat, seed = values
        if ((size, workers, repeat) != (n, processes, expected_repeat)
                or not math.isfinite(error) or error < 0):
            raise ValueError(f"N={n}: некорректные данные повтора {expected_repeat}.")
        samples.append((size, workers, repeat, seed, error))
    if len(samples) != repeats:
        raise ValueError(f"N={n}: ожидалось {repeats} повторов, получено {len(samples)}.")
    return samples


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def plot_errors(path, summary, processes, repeats):
    import matplotlib.pyplot as plt

    sizes = [row[0] for row in summary]
    low = [row[3] for row in summary]
    averages = [row[4] for row in summary]
    high = [row[5] for row in summary]

    fig, ax = plt.subplots(figsize=(8, 4.65), constrained_layout=True)
    ax.fill_between(sizes, low, high, color="#286c96", alpha=0.16, label="Диапазон по повторам")
    ax.plot(sizes, high, color="#154b75", marker="s", linewidth=2, label="Наибольшая ошибка")
    ax.plot(sizes, averages, color="#ba5a12", marker="o", linewidth=2, label="Средняя ошибка")
    ax.set(
        title=f"Погрешность метода Гаусса\nMPI-процессов: {processes}, повторов: {repeats}",
        xlabel="Размер системы N",
        ylabel="Макс. абсолютная ошибка по компонентам",
        xticks=sizes,
    )
    ax.set_ylim(bottom=0)
    ax.ticklabel_format(axis="y", style="sci", scilimits=(0, 0), useMathText=True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="upper left", frameon=False)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description="Серия MPI-замеров погрешности метода Гаусса.")
    parser.add_argument("--exe", type=Path, default=Path("lab6_mpi"), help="Путь к программе MPI")
    parser.add_argument("--launcher", default="mpiexec", help="Команда запуска MPI")
    parser.add_argument("--processes", type=int, default=1, help="Число MPI-процессов")
    parser.add_argument("--repeats", type=int, default=10, help="Число повторов для каждого N")
    parser.add_argument("--sizes", type=int, nargs="+", default=DEFAULT_SIZES, help="Размеры систем")
    parser.add_argument("--out", type=Path, default=Path("accuracy"), help="Папка для результатов")
    args = parser.parse_args()

    sizes = sorted(set(args.sizes))
    if args.processes < 1 or args.repeats < 1:
        parser.error("Число процессов и повторов должно быть положительным.")
    if any(n < 1 or n % args.processes for n in sizes):
        parser.error("Все размеры N должны быть положительными и делиться на число процессов.")

    try:
        # Check the plotting dependency before running the measurements.
        from matplotlib import use
        use("Agg")
    except ImportError:
        parser.exit(1, "Ошибка: установите matplotlib для используемого Python.\n")

    try:
        executable = args.exe.resolve(strict=True)
        args.out.mkdir(parents=True, exist_ok=True)
        all_samples = []
        summary = []
        for n in sizes:
            print(f"N={n}: {args.repeats} повторов, MPI-процессов: {args.processes}", flush=True)
            samples = measure(executable, args.launcher, args.processes, n, args.repeats)
            errors = [sample[-1] for sample in samples]
            all_samples.extend(samples)
            summary.append((n, args.processes, len(errors), min(errors), mean(errors), max(errors)))
        write_csv(args.out / "error_samples.csv", SAMPLE_COLUMNS, all_samples)
        write_csv(args.out / "error_summary.csv", SUMMARY_COLUMNS, summary)
        plot_errors(args.out / "error_vs_n.png", summary, args.processes, args.repeats)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Ошибка: {error}\n")

    print(f"Наибольшая ошибка по всем запускам: {max(row[-1] for row in summary):.6e}")
    print(f"Результаты сохранены в {args.out}")


if __name__ == "__main__":
    main()
