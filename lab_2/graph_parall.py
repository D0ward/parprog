import csv
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np

with open('results.csv', newline='') as f:
    rows = list(csv.DictReader(f))
p = np.array([int(r['threads']) for r in rows])
t = np.array([float(r['search_us']) for r in rows])
overhead = np.array([float(r['empty_parallel_us']) for r in rows])
speedup = t[0] / t
efficiency = speedup / p
Path('figure').mkdir(exist_ok=True)

def save(name, title, ylabel, series):
    plt.figure(figsize=(9, 5.5))
    for y, label, style in series:
        plt.plot(p, y, style, label=label)
    plt.title(title)
    plt.xlabel('Количество потоков')
    plt.ylabel(ylabel)
    plt.xticks(p)
    plt.grid(alpha=.3)
    if len(series) > 1: plt.legend()
    plt.tight_layout()
    plt.savefig('figure/' + name + '.png', dpi=180)
    plt.close()

save('time', 'Время параллельного поиска', 'мкс', [(t, 'Измерение', 'o-')])
save('speedup', 'Ускорение поиска', 'S(P)', [(speedup, 'Измерение', 'o-'), (p, 'Идеальный ориентир', '--')])
save('efficiency', 'Эффективность поиска', 'E(P)', [(efficiency, 'Измерение', 'o-'), (np.ones_like(p), 'Идеальный ориентир', '--')])
save('overhead', 'Пустая параллельная область с редукцией', 'мкс', [(overhead, 'Контрольный эксперимент', 'o-')])
save('time_and_overhead', 'Поиск и накладные расходы', 'мкс', [(t, 'Поиск', 'o-'), (overhead, 'Пустая область', 's-')])
