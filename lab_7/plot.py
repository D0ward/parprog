"""Build Lab 7 plots from actual CSV measurements (Python 3 + matplotlib)."""
import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt


def rows(path):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def summary(path):
    data = rows(path)
    if len(data) != 1:
        raise ValueError(f"{path}: expected exactly one summary row")
    row = data[0]
    return dict(
        start=int(row["start"]), end=int(row["end"]),
        mpi_processes=int(row["mpi_processes"]),
        total_threads=int(row["total_threads"]),
        seconds=float(row["seconds"]), prime_count=int(row["prime_count"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seq", default="sequential_summary.csv")
    parser.add_argument("--parallel", default="parallel_summary.csv")
    parser.add_argument("--ranks", default="parallel_ranks.csv")
    parser.add_argument("--out", default="graphs", help="output directory")
    parser.add_argument("--show", action="store_true", help="display plots")
    args = parser.parse_args()

    seq, par = summary(args.seq), summary(args.parallel)
    rank_data = sorted(rows(args.ranks), key=lambda r: int(r["rank"]))
    for key in ("start", "end", "prime_count"):
        if seq[key] != par[key]:
            raise ValueError(f"Sequential and parallel results differ: {key}")
    if seq["mpi_processes"] != 1 or seq["total_threads"] != 1:
        raise ValueError("Baseline must be sequential")
    if seq["seconds"] <= 0 or par["seconds"] <= 0:
        raise ValueError("Timings must be positive")
    if [int(r["rank"]) for r in rank_data] != list(range(par["mpi_processes"])):
        raise ValueError("Rank CSV does not match parallel MPI process count")
    if sum(int(r["threads"]) for r in rank_data) != par["total_threads"]:
        raise ValueError("Rank CSV does not match total thread count")
    if sum(int(r["prime_count"]) for r in rank_data) != par["prime_count"]:
        raise ValueError("Rank CSV does not match total prime count")
    next_start = par["start"]
    for r in rank_data:
        if int(r["start"]) != next_start or int(r["end"]) < next_start - 1:
            raise ValueError("Rank CSV has inconsistent intervals")
        next_start = int(r["end"]) + 1
    if next_start != par["end"] + 1:
        raise ValueError("Rank intervals must cover the entire range")

    speedup = seq["seconds"] / par["seconds"]
    efficiency = 100 * speedup / par["total_threads"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                         "axes.spines.right": False})

    # 1. Required MPI workload distribution chart.
    labels = [f'Rank {r["rank"]}\n{r["threads"]} пот.' for r in rank_data]
    times = [float(r["seconds"]) for r in rank_data]
    fig, ax = plt.subplots(figsize=(max(7, min(20, len(labels) * 0.8)), 5))
    bars = ax.bar(labels, times, color="#4477AA")
    ax.axhline(sum(times) / len(times), color="#BB5522", linestyle="--",
               label="Среднее время")
    ax.set(title="Распределение вычислительной нагрузки MPI",
           xlabel="Процесс MPI", ylabel="Время вычислений, с")
    ax.bar_label(bars, fmt="%.3g", padding=3, fontsize=9)
    ax.set_ylim(0, max(times) * 1.2 if max(times) > 0 else 1)
    if len(labels) > 12:
        ax.tick_params(axis="x", labelrotation=45)
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out / "mpi_load.png", dpi=200)

    # 2. Sequential vs hybrid execution time.
    fig2, ax = plt.subplots(figsize=(7, 5))
    values = [seq["seconds"], par["seconds"]]
    bars = ax.bar(["Последовательный", "MPI + OpenMP"], values,
                  color=["#999999", "#228833"])
    ax.bar_label(bars, fmt="%.3g с", padding=4)
    ax.set(title="Сравнение времени выполнения", ylabel="Время, с")
    ax.set_ylim(0, max(values) * 1.2)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)
    fig2.tight_layout()
    fig2.savefig(out / "execution_time.png", dpi=200)

    # 3. Speedup and efficiency (different units, separate axes).
    fig3, axes = plt.subplots(1, 2, figsize=(9, 4.5))
    for ax, value, target, title, unit in [
        (axes[0], speedup, par["total_threads"], "Ускорение", "раз"),
        (axes[1], efficiency, 100, "Эффективность", "%"),
    ]:
        bars = ax.bar(["MPI + OpenMP"], [value], color="#4477AA", width=0.5)
        ax.bar_label(bars, labels=[f"{value:.2f} {unit}"], padding=4)
        ax.axhline(target, color="#BB5522", linestyle="--", label="Идеал")
        ax.set(title=title, ylabel=unit, ylim=(0, max(value, target) * 1.2))
        ax.legend(loc="upper right")
        ax.grid(axis="y", alpha=0.25)
        ax.set_axisbelow(True)
    fig3.tight_layout()
    fig3.savefig(out / "speedup_efficiency.png", dpi=200)

    with (out / "experiment.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["start", "end", "mpi_processes", "total_threads",
                         "sequential_s", "parallel_s", "speedup",
                         "efficiency_percent", "prime_count"])
        writer.writerow([par["start"], par["end"], par["mpi_processes"],
                         par["total_threads"], seq["seconds"], par["seconds"],
                         speedup, efficiency, par["prime_count"]])

    print(f"T_seq = {seq['seconds']:.6f} s")
    print(f"T_par = {par['seconds']:.6f} s")
    print(f"Speedup = {speedup:.4f}")
    print(f"Efficiency = {efficiency:.2f}%")
    print(f"Results saved to {out.resolve()}")
    if args.show:
        plt.show()
    else:
        plt.close("all")


if __name__ == "__main__":
    main()
