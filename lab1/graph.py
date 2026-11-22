import matplotlib.pyplot as plt
import numpy as np


array_size = np.array([
    10000   ,
509500  ,
1009000 ,
1508500 ,
2008000 ,
2507500 ,
3007000 ,
3506500 ,
4006000 ,
4505500 ,
5005000 ,
5504500 ,
6004000 ,
6503500 ,
7003000 ,
7502500 ,
8002000 ,
8501500 ,
9001000 ,
9500500 ,
10000000
])

time = np.array([
    12.120   ,
625.510  ,
1234.920 ,
2121.120 ,
2655.380 ,
3241.890 ,
3742.260 ,
4387.570 ,
5359.500 ,
5963.670 ,
6846.880 ,
7702.630 ,
8097.480 ,
9430.010 ,
9904.160 ,
10600.000,
11361.130,
12508.270,
12770.270,
13278.730,
13957.810
])

operations = np.array([
    20009   ,
1019013 ,
2018014 ,
3017015 ,
4016015 ,
5015015 ,
6014015 ,
7013015 ,
8012016 ,
9011016 ,
10010016,
11009016,
12008015,
13007016,
14006016,
15005015,
16004016,
17003016,
18002016,
19001016,
20000017
])

# Создаем фигуру с двумя подграфиками
fig, ax1 = plt.subplots(figsize=(12, 6))

# Первый график - время выполнения (левая ось Y)
color1 = 'tab:blue'
ax1.set_xlabel('Количество элементов массива', fontsize=12)
ax1.set_ylabel('Среднее время выполнения (мкс)', color=color1, fontsize=12)
line1 = ax1.plot(array_size, time, color=color1, marker='o', 
                 linewidth=2, markersize=4, label='Время выполнения')
ax1.tick_params(axis='y', labelcolor=color1)
ax1.grid(True, alpha=0.3)

# Вторая ось Y - количество операций
ax2 = ax1.twinx()  # Создаем вторую ось, разделяющую ось X [[1]]
color2 = 'tab:red'
ax2.set_ylabel('Количество операций', color=color2, fontsize=12)
line2 = ax2.plot(array_size, operations, color=color2, marker='s', 
                 linewidth=2, markersize=4, label='Количество операций')
ax2.tick_params(axis='y', labelcolor=color2)

# Добавляем заголовок
plt.title('Зависимость времени выполнения и количества операций\nот размера массива', 
          fontsize=14, pad=20)

# Добавляем легенду для обеих осей
lines = line1 + line2
labels = [l.get_label() for l in lines]
plt.legend(lines, labels, loc='upper left')

# Форматируем ось X (миллионы элементов)
ax1.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))

plt.tight_layout()
plt.savefig("figure/figure1.png")
plt.close(fig)
# ============================================
# Отдельный график: время выполнения от размера массива
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(array_size, time, 'o-', linewidth=2, markersize=5, color='blue')
plt.xlabel('Количество элементов массива', fontsize=12)
plt.ylabel('Среднее время выполнения (мкс)', fontsize=12)
plt.title('Зависимость времени выполнения от размера массива', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.gca().xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))
plt.tight_layout()
plt.savefig("figure/figure2.png")
plt.close(fig)
# ============================================
# Отдельный график: количество операций от размера массива
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(array_size, operations, 's-', linewidth=2, markersize=5, color='red')
plt.xlabel('Количество элементов массива', fontsize=12)
plt.ylabel('Количество операций', fontsize=12)
plt.title('Зависимость количества операций от размера массива', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.gca().xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))
plt.tight_layout()
plt.savefig("figure/figure3.png")
plt.close(fig)
# ============================================
# График: время выполнения от количества операций
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(operations, time, '^-', linewidth=2, markersize=5, color='green')
plt.xlabel('Количество операций', fontsize=12)
plt.ylabel('Среднее время выполнения (мкс)', fontsize=12)
plt.title('Зависимость времени выполнения от количества операций', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("figure/figure4.png")
plt.close(fig)