CC=gcc
CFLAGS=-O2 -Wall -Wextra -std=c11 -fopenmp
all: bench
bench: bench.c
	$(CC) $(CFLAGS) $< -o $@
run: bench
	OMP_PROC_BIND=close OMP_PLACES=cores ./bench
clean:
	rm -f bench memory_barrier_results.csv
.PHONY: all run clean
