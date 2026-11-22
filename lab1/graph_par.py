import matplotlib.pyplot as plt
import numpy as np

# Данные из таблицы 2
threads = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16])
execution_time = np.array([
    17640.935,
9166.194 ,
6116.430 ,
4865.211 ,
4601.818 ,
3844.672 ,
3985.288 ,
3231.337 ,
3679.460 ,
3944.265 ,
3438.677 ,
3608.259 ,
3623.005 ,
3427.973 ,
3446.167 ,
3335.969 ,
])

# ============================================
# График 1: Время выполнения от количества потоков
# ============================================
plt.figure(figsize=(10, 6))
plt.plot(threads, execution_time, 'o-', linewidth=2, markersize=8, color='blue')
plt.xlabel('Количество потоков', fontsize=12)
plt.ylabel('Среднее время выполнения (мкс)', fontsize=12)
plt.title('Зависимость времени выполнения от количества потоков', fontsize=14, pad=15)
plt.grid(True, alpha=0.3)
plt.xticks(threads)  # Показываем все значения потоков
plt.tight_layout()
plt.savefig("figure/figure5.png")

# ============================================
# График 2: Ускорение (speedup) от количества потоков
# ============================================
speedup = execution_time[0] / execution_time  # Ускорение = T(1) / T(n)

plt.figure(figsize=(10, 6))
plt.plot(threads, speedup, 's-', linewidth=2, markersize=8, color='green')
plt.plot(threads, threads, '--', linewidth=1, color='red', label='Идеальное ускорение')
plt.xlabel('Количество потоков', fontsize=12)
plt.ylabel('Ускорение', fontsize=12)
plt.title('Ускорение многопоточного приложения', fontsize=14, pad=15)
plt.legend()
plt.grid(True, alpha=0.3)
plt.xticks(threads)
plt.tight_layout()
plt.savefig("figure/figure6.png")

# ============================================
# График 3: Эффективность от количества потоков (с теоретической линией)
# ============================================
speedup = execution_time[0] / execution_time
efficiency = speedup / threads

plt.figure(figsize=(10, 6))
plt.plot(threads, efficiency, '^-', linewidth=2, markersize=8, color='orange', 
         label='Эффективность')
plt.plot(threads, np.ones_like(threads), '--', linewidth=1.5, color='red', 
         label='Теоретическая эффективность (идеал)')
plt.xlabel('Количество потоков', fontsize=12)
plt.ylabel('Эффективность', fontsize=12)
plt.title('Эффективность многопоточного приложения', fontsize=14, pad=15)
plt.legend()
plt.grid(True, alpha=0.3)
plt.xticks(threads)
plt.ylim(0, 1.1)
plt.tight_layout()
plt.savefig("figure/figure7.png")

# ============================================
# График 3_1: Эффективность от количества потоков (без теоретической линией)
# ============================================
speedup = execution_time[0] / execution_time
efficiency = speedup / threads

plt.figure(figsize=(10, 6))
plt.plot(threads, efficiency, '^-', linewidth=2, markersize=8, color='orange', 
         label='Эффективность')
plt.xlabel('Количество потоков', fontsize=12)
plt.ylabel('Эффективность', fontsize=12)
plt.title('Эффективность многопоточного приложения', fontsize=14, pad=15)
plt.legend()
plt.grid(True, alpha=0.3)
plt.xticks(threads)
plt.ylim(0, 1.1)
plt.tight_layout()
plt.savefig("figure/figure7_1.png")

# ============================================
# График 4: Комбинированный - время и ускорение
# ============================================
fig, ax1 = plt.subplots(figsize=(12, 6))

color1 = 'tab:blue'
ax1.set_xlabel('Количество потоков', fontsize=12)
ax1.set_ylabel('Время выполнения (мкс)', color=color1, fontsize=12)
line1 = ax1.plot(threads, execution_time, 'o-', color=color1, 
                 linewidth=2, markersize=6, label='Время выполнения')
ax1.tick_params(axis='y', labelcolor=color1)
ax1.grid(True, alpha=0.3)
ax1.set_xticks(threads)

ax2 = ax1.twinx()
color2 = 'tab:red'
ax2.set_ylabel('Ускорение', color=color2, fontsize=12)
line2 = ax2.plot(threads, speedup, 's-', color=color2, 
                 linewidth=2, markersize=6, label='Ускорение')
ax2.tick_params(axis='y', labelcolor=color2)

plt.title('Время выполнения и ускорение многопоточного приложения', fontsize=14, pad=15)
lines = line1 + line2
labels = [l.get_label() for l in lines]
plt.legend(lines, labels, loc='center right')
plt.tight_layout()
plt.savefig("figure/figure8.png")

# ============================================
# Вывод статистики
# ============================================
print("Статистика многопоточного приложения:")
print(f"{'Потоки':<10} {'Время (мкс)':<15} {'Ускорение':<12} {'Эффективность':<15}")
print("-" * 52)
for i, (t, time) in enumerate(zip(threads, execution_time)):
    print(f"{t:<10} {time:<15.3f} {speedup[i]:<12.3f} {efficiency[i]:<15.3f}")

min_time_idx = np.argmin(execution_time)
print(f"\nОптимальное количество потоков: {threads[min_time_idx]}")
print(f"Минимальное время выполнения: {execution_time[min_time_idx]:.3f} мкс")
print(f"Максимальное ускорение: {speedup[min_time_idx]:.3f}x")