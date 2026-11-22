#include <inttypes.h>
#include <omp.h>
#include <stdint.h>
#include <stdio.h>

int main(void)
{
    const int64_t n = 1000000;
    uint64_t total = 0;
    omp_lock_t lock;
    omp_init_lock(&lock);

    #pragma omp parallel default(none) shared(n, total, lock)
    {
        uint64_t local = 0;

        #pragma omp for nowait schedule(static)
        for (int64_t i = 1; i <= n; ++i) {
            local += (uint64_t)i * (uint64_t)i;
        }

        omp_set_lock(&lock);
        total += local;
        omp_unset_lock(&lock);
    }

    omp_destroy_lock(&lock);
    const uint64_t expected = (uint64_t)n * (n + 1) * (2 * n + 1) / 6;
    printf("sum=%" PRIu64 "; expected=%" PRIu64 "\n", total, expected);
    return total == expected ? 0 : 1;
}
