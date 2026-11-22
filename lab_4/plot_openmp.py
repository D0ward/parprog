#!/usr/bin/env python3
"""Графики для пункта 8 лабораторной № 4 по CSV из search_bench.c."""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
from statistics import median


MODE_ORDER = (
    "static", "static,64", "static,4096",
    "dynamic,64", "dynamic,4096", "guided,64", "guided,4096", "auto",
)
LINE_STYLES = (
    ("#1e4e8c", "o", "-"),
    ("#3475b7", "v", "--"),
    ("#147b8a", "^", "-."),
    ("#b33e31", "s", "--"),
    ("#a9610b", "D", "-."),
    ("#087449", "P", "--"),
    ("#5c7d23", "X", "-."),
    ("#674b83", "*", ":"),
)


def read_measurements(path):
    samples = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        required = {"mode", "threads", "repeat", "time_us"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("В CSV нужны столбцы mode,threads,repeat,time_us.")

        for row in reader:
            try:
                if None in row:
                    raise ValueError
                mode = row["mode"].strip()
                threads = int(row["threads"])
                repeat = int(row["repeat"])
                time_us = float(row["time_us"])
                if not mode or threads < 1 or repeat < 1:
                    raise ValueError
                if not math.isfinite(time_us) or time_us <= 0:
                    raise ValueError
                if mode == "serial" and threads != 1:
                    raise ValueError
            except (AttributeError, TypeError, ValueError):
                raise ValueError(f"Некорректные данные в строке {reader.line_num}.") from None

            group = samples[mode, threads]
            if repeat in group:
                raise ValueError(f"Повтор замера в строке {reader.line_num}.")
            group[repeat] = time_us

    if ("serial", 1) not in samples:
        raise ValueError("В CSV отсутствуют замеры последовательного поиска (serial).")

    serial_repeats = set(samples["serial", 1])
    for (mode, threads), group in samples.items():
        if group.keys() != serial_repeats:
            raise ValueError(f"Неполный набор повторов: {mode}, потоков {threads}.")

    if len(samples) == 1:
        raise ValueError("В CSV отсутствуют замеры параллельного поиска.")

    return {key: median(group.values()) for key, group in samples.items()}


def write_summary(path, baseline, medians, modes, thread_counts):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["mode", "threads", "median_us", "speedup", "efficiency_pct"])
        writer.writerow(["serial", 1, f"{baseline:.3f}", "1.000000", "100.000000"])
        for mode in modes:
            for threads in thread_counts:
                time_us = medians.get((mode, threads))
                if time_us is None:
                    continue
                speedup = baseline / time_us
                efficiency = 100 * speedup / threads
                writer.writerow([mode, threads, f"{time_us:.3f}",
                                 f"{speedup:.6f}", f"{efficiency:.6f}"])


def plot_results(plt, out_dir, baseline, medians, modes, thread_counts):
    metrics = (
        ("time.png", "Медианное время поиска", "Время, мс", baseline / 1000,
         "Последовательный поиск", lambda time_us, p: time_us / 1000),
        ("speedup.png", "Ускорение параллельного поиска", "Ускорение, раз", 1,
         "Уровень последовательного поиска", lambda time_us, p: baseline / time_us),
        ("efficiency.png", "Эффективность использования потоков", "Эффективность, %",
         100, "100 %", lambda time_us, p: 100 * baseline / (time_us * p)),
    )
    for filename, title, ylabel, reference, reference_label, value in metrics:
        figure, axes = plt.subplots(figsize=(9, 5.4), layout="constrained")
        for index, mode in enumerate(modes):
            color, marker, line = LINE_STYLES[index % len(LINE_STYLES)]
            values = [
                value(medians[mode, p], p) if (mode, p) in medians else math.nan
                for p in thread_counts
            ]
            axes.plot(thread_counts, values, label=mode.replace(",", ", "),
                      color=color, marker=marker, linestyle=line, linewidth=1.6,
                      markersize=5, markerfacecolor="white")

        axes.axhline(reference, color="#697481", linestyle="--", linewidth=1,
                     label=reference_label)
        axes.set(title=title, xlabel="Число потоков", ylabel=ylabel)
        step = max(1, math.ceil(len(thread_counts) / 16))
        ticks = sorted(set(thread_counts[::step]) | {thread_counts[-1]})
        axes.set_xticks(ticks)
        axes.set_ylim(bottom=0)
        axes.grid(alpha=0.25)
        axes.set_axisbelow(True)
        axes.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16),
                    ncols=3, frameon=False, fontsize=9)
        figure.savefig(out_dir / filename, dpi=300)
        plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", nargs="?", default="my_measurements.csv", type=Path,
                        help="CSV с замерами (по умолчанию my_measurements.csv)")
    parser.add_argument("-o", "--output-dir", default=Path("graphs"), type=Path,
                        help="папка с результатами (по умолчанию graphs)")
    args = parser.parse_args()

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        parser.exit(1, "Установи Matplotlib: python3 -m pip install matplotlib\n")

    try:
        medians = read_measurements(args.csv_file)
        baseline = medians.pop(("serial", 1))
        found_modes = {mode for mode, _ in medians}
        modes = [mode for mode in MODE_ORDER if mode in found_modes]
        modes.extend(sorted(found_modes.difference(MODE_ORDER)))
        thread_counts = sorted({threads for _, threads in medians})

        args.output_dir.mkdir(parents=True, exist_ok=True)
        summary = args.output_dir / "summary.csv"
        if args.csv_file.resolve() == summary.resolve():
            raise ValueError("Выбери другую выходную папку, чтобы сохранить исходный CSV.")
        plot_results(plt, args.output_dir, baseline, medians, modes, thread_counts)
        write_summary(summary, baseline, medians, modes, thread_counts)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Ошибка: {error}\n")

    print(f"Медиана последовательного поиска: {baseline:.3f} мкс")
    print(f"Графики и сводная таблица: {args.output_dir.resolve()}")


if __name__ == "__main__":
    main()
