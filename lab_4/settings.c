#include <omp.h>
#include <stdio.h>

int main(void)
{
    const char *version = "неизвестная";
    switch (_OPENMP) {
    case 200505: version = "2.5"; break;
    case 200805: version = "3.0"; break;
    case 201107: version = "3.1"; break;
    case 201307: version = "4.0"; break;
    case 201511: version = "4.5"; break;
    case 201811: version = "5.0"; break;
    case 202011: version = "5.1"; break;
    case 202111: version = "5.2"; break;
    case 202411: version = "6.0"; break;
    }

    omp_sched_t kind;
    int chunk;
    omp_get_schedule(&kind, &chunk);
    const unsigned flag = (unsigned)omp_sched_monotonic;
    const unsigned raw = (unsigned)kind;
    const char *name = "implementation-defined";
    switch (raw & ~flag) {
    case omp_sched_static:  name = "static"; break;
    case omp_sched_dynamic: name = "dynamic"; break;
    case omp_sched_guided:  name = "guided"; break;
    case omp_sched_auto:    name = "auto"; break;
    }

    printf("_OPENMP = %d; OpenMP %s; %04d-%02d\n",
           _OPENMP, version, _OPENMP / 100, _OPENMP % 100);
    printf("omp_get_num_procs() = %d\n", omp_get_num_procs());
    printf("omp_get_max_threads() = %d\n", omp_get_max_threads());
    printf("omp_get_dynamic() = %d\n", omp_get_dynamic());
    printf("omp_get_wtick() = %.3g s\n", omp_get_wtick());
    printf("omp_get_nested() = %d\n", omp_get_nested());
    printf("omp_get_max_active_levels() = %d\n",
           omp_get_max_active_levels());
    printf("omp_get_schedule() = %s%s, chunk=%d\n",
           (raw & flag) ? "monotonic:" : "", name, chunk);
    return 0;
}
