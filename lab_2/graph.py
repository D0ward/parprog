import matplotlib.pyplot as plt
import numpy as np


array_size = np.array([
100000  ,
595000  ,
1090000 ,
1585000 ,
2080000 ,
2575000 ,
3070000 ,
3565000 ,
4060000 ,
4555000 ,
5050000 ,
5545000 ,
6040000 ,
6535000 ,
7030000 ,
7525000 ,
8020000 ,
8515000 ,
9010000 ,
9505000 ,
10000000
])

time = np.array([
50.720  ,
264.440 ,
482.380 ,
705.990 ,
923.890 ,
1146.800,
1368.300,
1584.390,
1831.430,
2042.490,
2245.590,
2474.090,
2686.730,
2925.520,
3125.880,
3359.870,
3580.220,
3796.540,
4012.470,
4248.660,
4436.020
])

time_min = np.array([
0.740,
1.210,
1.160,
1.200,
1.270,
1.230,
1.200,
1.450,
1.160,
1.300,
1.360,
1.310,
1.230,
1.250,
1.160,
1.410,
1.320,
1.400,
1.430,
1.270,
1.310
])

time_max = np.array([
46.490  ,
290.220 ,
502.190 ,
719.590 ,
958.680 ,
1154.440,
1374.310,
1589.040,
1813.920,
2026.970,
2252.440,
2476.420,
2709.550,
3029.470,
3188.240,
3336.180,
3572.480,
3806.860,
4005.330,
4259.720,
4413.660
])

# Создаем фигуру с двумя подграфиками
fig, ax1 = plt.subplots(figsize=(12, 6))

# ============================================
# Отдельный график: время выполнения от размера массива
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(array_size, time, 'o-', linewidth=2, markersize=5, color='blue')
plt.xlabel('Количество элементов массива', fontsize=12)
plt.ylabel('Среднее время выполнения (мкс)', fontsize=12)
plt.title('Зависимость времени выполнения от размера массива в среднем случае', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.gca().xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))
plt.tight_layout()
plt.savefig("figure/figure_1.png")
plt.close(fig)
# ============================================
# Отдельный график: время выполнения от размера массива
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(array_size, time_min, 'o-', linewidth=2, markersize=5, color='blue')
plt.xlabel('Количество элементов массива', fontsize=12)
plt.ylabel('Среднее время выполнения (мкс)', fontsize=12)
plt.title('Зависимость времени выполнения от размера массива в лучшем случае', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.gca().xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))
plt.tight_layout()
plt.savefig("figure/figure_2.png")
plt.close(fig)
# ============================================
# Отдельный график: время выполнения от размера массива
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(array_size, time_max, 'o-', linewidth=2, markersize=5, color='blue')
plt.xlabel('Количество элементов массива', fontsize=12)
plt.ylabel('Среднее время выполнения (мкс)', fontsize=12)
plt.title('Зависимость времени выполнения от размера массива в худшем случае', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.gca().xaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'{x/1e6:.1f}M'))
plt.tight_layout()
plt.savefig("figure/figure_3.png")
plt.close(fig)