Лабораторная работа № 4. Технология OpenMP. Особенности настройки
Парфенов А.С., Б24-515

settings.c            — вывод настроек OpenMP, пункты 1–6
lock_sum.c            — сумма квадратов с явной блокировкой, пункт 7
search_bench.c        — сравнение расписаний для поиска из ЛР № 2, пункт 8
measurements.csv      — отдельные замеры в микросекундах
summary.csv           — медианы, ускорение и эффективность по этим замерам
benchmark_environment.txt — параметры libgomp при измерениях
settings_*.txt и lock_sum.txt — результаты контрольных запусков

Сборка и проверка (GCC 14.2.0, Linux):
  gcc -std=c11 -O2 -Wall -Wextra -fopenmp settings.c -o settings
  gcc -std=c11 -O2 -Wall -Wextra -fopenmp lock_sum.c -o lock_sum
  gcc -std=c11 -O2 -Wall -Wextra -fopenmp search_bench.c -o search_bench
  ./settings
  OMP_DYNAMIC=true OMP_NUM_THREADS=4 OMP_MAX_ACTIVE_LEVELS=3 \
    OMP_SCHEDULE=monotonic:guided,64 ./settings
  OMP_NUM_THREADS=4 ./lock_sum

Запуск на стенде с девятью доступными логическими процессорами:
  OMP_WAIT_POLICY=PASSIVE OMP_PROC_BIND=close \
    OMP_PLACES='{0},{1},{2},{3},{4},{5},{6},{7},{8}' \
    OMP_DISPLAY_ENV=VERBOSE ./search_bench > new_measurements.csv

На другом стенде номера в OMP_PLACES можно заменить на доступные процессу
или опустить OMP_PLACES и OMP_PROC_BIND. Программа использует до девяти потоков.
Входной массив создаётся программой. Режимы с запятой заключены в кавычки CSV.
S(p) = median(serial) / median(mode, p). E(p) = 100 × S(p) / p.
