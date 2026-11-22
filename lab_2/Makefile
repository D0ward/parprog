CC = gcc
CFLAGS = -O2 -Wall -Wextra -std=c11
OMPFLAGS = -fopenmp
.PHONY: all run clean
all: build/lab2_parall
build:
	mkdir -p build
build/lab2_parall: lab2_parall.c | build
	$(CC) $(CFLAGS) $(OMPFLAGS) $< -o $@
run: all
	./build/lab2_parall > results.csv
	python3 graph_parall.py
clean:
	rm -rf build results.csv figure