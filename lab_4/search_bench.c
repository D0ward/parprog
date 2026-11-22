#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

enum { SIZE = 10000000, TARGET = 16, REPEATS = 31, MAX_THREADS = 9 };

struct schedule {
    const char *label;
    omp_sched_t kind;
    int chunk;
};

static const struct schedule modes[] = {
    {"static", omp_sched_static, 0},
    {"static,64", omp_sched_static, 64},
    {"static,4096", omp_sched_static, 4096},
    {"dynamic,64", omp_sched_dynamic, 64},
    {"dynamic,4096", omp_sched_dynamic, 4096},
    {"guided,64", omp_sched_guided, 64},
    {"guided,4096", omp_sched_guided, 4096},
    {"auto", omp_sched_auto, 0}
};

enum { MODE_COUNT = sizeof modes / sizeof modes[0] };

static int serial_search(const int *array, int size, int target)
{
    for (int i = 0; i < size; ++i) {
        if (array[i] == target)
            return i;
    }
    return -1;
}

static int parallel_search(const int *array, int size, int target, int p)
{
    int index = size;

    #pragma omp parallel for default(none) shared(array, size, target) \
            num_threads(p) schedule(runtime) reduction(min:index)
    for (int i = 0; i < size; ++i) {
        if (array[i] == target && i < index)
            index = i;
    }

    return index == size ? -1 : index;
}

static void check_index(int actual, int expected)
{
    if (actual != expected) {
        fprintf(stderr, "Wrong index: %d, expected %d\n", actual, expected);
        exit(EXIT_FAILURE);
    }
}

static int team_size(int requested)
{
    int actual = 0;

    #pragma omp parallel num_threads(requested) default(none) shared(actual)
    {
        #pragma omp single
        actual = omp_get_num_threads();
    }
    return actual;
}

int main(void)
{
    omp_set_dynamic(0);
    const int duplicates[] = {0, TARGET, 3, TARGET, 7, TARGET};
    for (int m = 0; m < MODE_COUNT; ++m) {
        omp_set_schedule(modes[m].kind, modes[m].chunk);
        check_index(parallel_search(duplicates, 6, TARGET, 3), 1);
        check_index(parallel_search(duplicates, 6, -10, 3), -1);
    }

    int *array = malloc((size_t)SIZE * sizeof *array);
    if (!array) {
        perror("malloc");
        return EXIT_FAILURE;
    }
    srand(920214);
    for (int i = 0; i < SIZE - 1; ++i) {
        const int value = rand();
        array[i] = value == TARGET ? 0 : value;
    }
    array[SIZE - 1] = TARGET;

    puts("mode,threads,repeat,time_us");
    check_index(serial_search(array, SIZE, TARGET), SIZE - 1);
    for (int r = 0; r < REPEATS; ++r) {
        const double begin = omp_get_wtime();
        const int found = serial_search(array, SIZE, TARGET);
        const double elapsed = omp_get_wtime() - begin;
        check_index(found, SIZE - 1);
        printf("serial,1,%d,%.3f\n", r + 1, elapsed * 1e6);
    }

    const int available = omp_get_num_procs();
    const int max_threads = available < MAX_THREADS ? available : MAX_THREADS;
    for (int p = 1; p <= max_threads; ++p) {
        if (team_size(p) != p) {
            fprintf(stderr, "Requested team of %d unavailable\n", p);
            free(array);
            return EXIT_FAILURE;
        }
        for (int r = -1; r < REPEATS; ++r) {
            for (int j = 0; j < MODE_COUNT; ++j) {
                const int m = (j + p + r) % MODE_COUNT;
                const struct schedule mode = modes[m];
                omp_set_schedule(mode.kind, mode.chunk);
                const double begin = omp_get_wtime();
                const int found = parallel_search(array, SIZE, TARGET, p);
                const double elapsed = omp_get_wtime() - begin;
                check_index(found, SIZE - 1);
                if (r >= 0) {
                    printf("\"%s\",%d,%d,%.3f\n",
                           mode.label, p, r + 1, elapsed * 1e6);
                }
            }
        }
    }
    free(array);
    return EXIT_SUCCESS;
}
