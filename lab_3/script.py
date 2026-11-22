#!/usr/bin/env python3
"""Plot lab 3 measurements. Dependencies: matplotlib (pip install matplotlib)."""
import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path


def read(path, mode):
    groups = defaultdict(list)
    seen = set()
    with path.open(encoding='utf-8-sig', newline='') as f:
        for line, row in enumerate(csv.DictReader(f), 2):
            try:
                n, p = int(row['N']), int(row['threads'])
                key = (n, p, int(row['repeat']))
                times = [float(row[k]) for k in ('forward_s', 'back_s', 'total_s')]
                error = float(row['max_error'])
                if row['mode'] != mode or row['status'] != 'OK':
                    raise ValueError('wrong mode or failed solution')
                if n < 1 or p < 1 or (mode == 'seq' and p != 1):
                    raise ValueError('invalid size or thread count')
                if key in seen:
                    raise ValueError('duplicate measurement')
                if not all(math.isfinite(t) and t > 0 for t in times):
                    raise ValueError('invalid timing')
                if not math.isfinite(error) or error >= 1e-6:
                    raise ValueError('solution error exceeds tolerance')
                if not math.isclose(times[0]+times[1], times[2], rel_tol=1e-7, abs_tol=1e-9):
                    raise ValueError('inconsistent total time')
                seen.add(key)
                groups[n, p].append(times)
            except (KeyError, ValueError) as e:
                raise ValueError(f'{path}:{line}: {e}') from e
    if not groups:
        raise ValueError(f'{path}: no measurements')
    result = {}
    for key, samples in groups.items():
        cols = list(zip(*samples))
        result[key] = dict(count=len(samples),
            mean=[statistics.mean(v) for v in cols],
            sd=[statistics.stdev(v) if len(v)>1 else 0 for v in cols])
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--seq', type=Path, default=Path('sequential.csv'))
    ap.add_argument('--par', type=Path, default=Path('parallel.csv'))
    ap.add_argument('--out', type=Path, default=Path('graphs'))
    args = ap.parse_args()
    seq, par = read(args.seq, 'seq'), read(args.par, 'par')
    par = {key: value for key, value in par.items() if key[0] == 3000}
    if not par:
        raise ValueError('В parallel.csv отсутствуют измерения для N=3000')
    if (3000, 1) not in seq:
        raise ValueError('В sequential.csv отсутствует последовательная база для N=3000')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.grid': True, 'grid.alpha': .25})
    args.out.mkdir(parents=True, exist_ok=True)

    def save(fig, name):
        fig.tight_layout()
        fig.savefig(args.out/(name+'.png'), dpi=200)
        fig.savefig(args.out/(name+'.pdf'))
        plt.close(fig)

    sizes = sorted(n for n, p in seq)
    fig, ax = plt.subplots(figsize=(9,5))
    for i, label in enumerate(('Прямой ход', 'Обратный ход')):
        ax.errorbar(sizes, [seq[n,1]['mean'][i] for n in sizes],
                    yerr=[seq[n,1]['sd'][i] for n in sizes],
                    fmt='o-', capsize=3, label=label + ': среднее ± σ')
    ax.set(title='Последовательный алгоритм',
           xlabel='Размер системы N', ylabel='Время, с', xticks=sizes)
    ax.legend(); save(fig, 'sequential_size')

    summary = []
    for n in sorted(set(n for n,p in par)):
        ps = sorted(p for nn,p in par if nn==n)
        base = seq[n,1]['mean']; t0 = base[2]; alpha = base[1]/t0
        means = [par[n,p]['mean'] for p in ps]
        totals = [v[2] for v in means]
        speed = [t0/t for t in totals]
        amdahl = [1/(alpha+(1-alpha)/p) for p in ps]
        fig, ax = plt.subplots(figsize=(9,5))
        ax.errorbar(ps, totals, yerr=[par[n,p]['sd'][2] for p in ps],
                    fmt='o-', capsize=3, label='Эксперимент: среднее ± σ')
        ax.plot(ps,[base[1]+base[0]/p for p in ps],'--',label='Модель Амдаля')
        ax.plot(ps,[t0/p for p in ps],':',label='Идеал Tseq/P')
        ax.set(title=f'N = {n}',xlabel='Число потоков P',ylabel='Время решения, с',xticks=ps)
        ax.legend();save(fig,f'time_N{n}')
        for label,vals,theory,ideal,name in [
            ('Ускорение S(P)',speed,amdahl,ps,'speedup'),
            ('Эффективность, %',[100*s/p for s,p in zip(speed,ps)],
             [100*s/p for s,p in zip(amdahl,ps)],[100]*len(ps),'efficiency')]:
            fig,ax=plt.subplots(figsize=(9,5))
            ax.plot(ps,vals,'o-',label='Эксперимент')
            ax.plot(ps,theory,'--',label='Модель Амдаля')
            ax.plot(ps,ideal,':',label='Идеальное распараллеливание')
            ax.set(title=f'N = {n}',xlabel='Число потоков P',ylabel=label,xticks=ps)
            ax.legend();save(fig,f'{name}_N{n}')
        for p,t,s,a in zip(ps,totals,speed,amdahl):
            d=par[n,p]
            summary.append([n,p,d['count'],*d['mean'],d['sd'][2],s,100*s/p,a,alpha])
    with (args.out/'summary.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f)
        w.writerow(['N','threads','repeats','forward_mean_s','back_mean_s','total_mean_s','total_sd_s','speedup','efficiency_pct','amdahl_speedup','alpha'])
        w.writerows(summary)
    print(f'Готово: {args.out.resolve()}')
    print('σ — выборочное стандартное отклонение, не доверительный интервал.')
    print('Ускорение нормировано на последовательную версию того же размера N.')

if __name__ == '__main__':
    main()
