/*
 * Compare schedule(dynamic, 1) with schedule(runtime).
 *
 * Build:
 *   gcc -std=c11 -O2 -Wall -Wextra -fopenmp dynamic_runtime_demo.c -o demo
 * Run, keeping the same binary:
 *   OMP_SCHEDULE=monotonic:dynamic,1 ./demo 4 11
 *   OMP_SCHEDULE=monotonic:static ./demo 4 11
 *   OMP_SCHEDULE=monotonic:static,1 ./demo 4 11
 *
 * Arguments: requested threads (default 4), timed repetitions (default 11).
 * The first quarter of iterations costs 1000 times more than the rest.
 * Every mode calculates the same unsigned-integer XOR checksum.
 */
#include <errno.h>
#include <inttypes.h>
#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

enum { COUNT = 16384, HEAVY_STEPS = 30000, LIGHT_STEPS = 30 };

struct result {
    double seconds;
    uint64_t checksum;
};

static int parse_positive(const char *text, int maximum)
{
    char *end;
    errno = 0;
    const long value = strtol(text, &end, 10);
    if (errno || end == text || *end != '\0' || value < 1 || value > maximum) {
        fprintf(stderr, "Expected integer in [1, %d]: %s\n", maximum, text);
        exit(EXIT_FAILURE);
    }
    return (int)value;
}

static int iterations_for(int i)
{
    return i < COUNT / 4 ? HEAVY_STEPS : LIGHT_STEPS;
}

static uint64_t work(int i)
{
    uint64_t x = (uint64_t)i + 1;
    const int steps = iterations_for(i);
    for (int j = 0; j < steps; ++j) {
        x ^= x >> 13;
        x *= UINT64_C(0x9e3779b97f4a7c15);
        x ^= x >> 17;
    }
    return x;
}

static struct result run_dynamic(int p, uint64_t *loads, int *actual)
{
    uint64_t checksum = 0;
    const double begin = omp_get_wtime();

    #pragma omp parallel num_threads(p) default(none)             shared(loads, actual) reduction(^:checksum)
    {
        uint64_t local_steps = 0;
        #pragma omp single
        *actual = omp_get_num_threads();

        #pragma omp for schedule(monotonic:dynamic, 1) nowait
        for (int i = 0; i < COUNT; ++i) {
            checksum ^= work(i);
            local_steps += (uint64_t)iterations_for(i);
        }
        loads[omp_get_thread_num()] = local_steps;
    }

    return (struct result){omp_get_wtime() - begin, checksum};
}

static struct result run_runtime(int p, uint64_t *loads, int *actual)
{
    uint64_t checksum = 0;
    const double begin = omp_get_wtime();

    #pragma omp parallel num_threads(p) default(none)             shared(loads, actual) reduction(^:checksum)
    {
        uint64_t local_steps = 0;
        #pragma omp single
        *actual = omp_get_num_threads();

        #pragma omp for schedule(runtime) nowait
        for (int i = 0; i < COUNT; ++i) {
            checksum ^= work(i);
            local_steps += (uint64_t)iterations_for(i);
        }
        loads[omp_get_thread_num()] = local_steps;
    }

    return (struct result){omp_get_wtime() - begin, checksum};
}

static int compare_times(const void *left, const void *right)
{
    const double a = *(const double *)left;
    const double b = *(const double *)right;
    return (a > b) - (a < b);
}

static double median(double *times, int count)
{
    qsort(times, (size_t)count, sizeof *times, compare_times);
    const int middle = count / 2;
    return count % 2 ? times[middle] : (times[middle - 1] + times[middle]) / 2;
}

int main(int argc, char **argv)
{
    if (argc > 3) {
        fprintf(stderr, "Usage: %s [threads] [repeats]\n", argv[0]);
        return EXIT_FAILURE;
    }
    const int p = argc > 1 ? parse_positive(argv[1], 1024) : 4;
    const int repeats = argc > 2 ? parse_positive(argv[2], 1001) : 11;
    double *dynamic_times = malloc((size_t)repeats * sizeof *dynamic_times);
    double *runtime_times = malloc((size_t)repeats * sizeof *runtime_times);
    uint64_t *dynamic_loads = calloc((size_t)p, sizeof *dynamic_loads);
    uint64_t *runtime_loads = calloc((size_t)p, sizeof *runtime_loads);
    if (!dynamic_times || !runtime_times || !dynamic_loads || !runtime_loads) {
        fprintf(stderr, "Memory allocation failed\n");
        free(dynamic_times);
        free(runtime_times);
        free(dynamic_loads);
        free(runtime_loads);
        return EXIT_FAILURE;
    }

    omp_set_dynamic(0);
    omp_sched_t kind;
    int chunk;
    omp_get_schedule(&kind, &chunk);
    const unsigned monotonic = (unsigned)omp_sched_monotonic;
    const unsigned raw = (unsigned)kind;
    const char *name = "implementation-defined";
    switch (raw & ~monotonic) {
    case omp_sched_static: name = "static"; break;
    case omp_sched_dynamic: name = "dynamic"; break;
    case omp_sched_guided: name = "guided"; break;
    case omp_sched_auto: name = "auto"; break;
    }
    printf("Runtime schedule: %s%s; chunk=%d\n",
           raw & monotonic ? "monotonic:" : "", name, chunk);
    printf("Iterations=%d; heavy=%d; heavy_steps=%d; light_steps=%d\n",
           COUNT, COUNT / 4, HEAVY_STEPS, LIGHT_STEPS);

    uint64_t expected = 0;
    for (int i = 0; i < COUNT; ++i)
        expected ^= work(i);

    int dynamic_actual = 0;
    int runtime_actual = 0;
    /* r = -1 warms up both implementations. Rotate order between repeats. */
    for (int r = -1; r < repeats; ++r) {
        struct result d, t;
        if (r % 2 == 0) {
            d = run_dynamic(p, dynamic_loads, &dynamic_actual);
            t = run_runtime(p, runtime_loads, &runtime_actual);
        } else {
            t = run_runtime(p, runtime_loads, &runtime_actual);
            d = run_dynamic(p, dynamic_loads, &dynamic_actual);
        }
        if (dynamic_actual != p || runtime_actual != p ||
                d.checksum != expected || t.checksum != expected) {
            fprintf(stderr, "Team-size or checksum verification failed\n");
            free(dynamic_times);
            free(runtime_times);
            free(dynamic_loads);
            free(runtime_loads);
            return EXIT_FAILURE;
        }
        if (r >= 0) {
            dynamic_times[r] = d.seconds;
            runtime_times[r] = t.seconds;
        }
    }

    const double dynamic_median = median(dynamic_times, repeats);
    const double runtime_median = median(runtime_times, repeats);
    printf("Threads=%d; timed_repeats=%d; checksum=%" PRIu64 "\n",
           p, repeats, expected);
    printf("dynamic,1 median: %.3f ms\n", dynamic_median * 1000);
    printf("runtime   median: %.3f ms\n", runtime_median * 1000);
    printf("runtime/dynamic time ratio: %.3f\n", runtime_median / dynamic_median);
    puts("Work units per thread, last repetition (inner-loop iterations):");
    puts("thread dynamic runtime");
    for (int i = 0; i < p; ++i)
        printf("%d %" PRIu64 " %" PRIu64 "\n",
               i, dynamic_loads[i], runtime_loads[i]);

    free(dynamic_times);
    free(runtime_times);
    free(dynamic_loads);
    free(runtime_loads);
    return EXIT_SUCCESS;
}
