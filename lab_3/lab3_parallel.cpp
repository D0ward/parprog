#include "gauss.hpp"
#include <exception>

// Number of NEW measurements for each point (previous measurements are separate).
constexpr int REPEATS = 10;
constexpr unsigned FIRST_SEED = 920220; // continues after the first five seeds
constexpr int SIZES[] = {500, 1000, 1500, 2000, 2500, 3000};

constexpr int MAX_THREADS = 16;

int main()
{
    try {
        omp_set_dynamic(0);
        std::printf("mode,N,threads,repeat,seed,forward_s,back_s,total_s,max_error,status");
        for (int N : SIZES) {
            for (int threads = 1; threads <= MAX_THREADS; ++threads) {
                omp_set_num_threads(threads);
                int actual = 0;
                #pragma omp parallel shared(actual)
                {
                    #pragma omp single
                    actual = omp_get_num_threads();
                }
                if (actual != threads) throw std::runtime_error("Team size mismatch");
                double sum_forward = 0.0, sum_back = 0.0;
                for (int repeat = 0; repeat < REPEATS; ++repeat) {
                    double forward, back;
                    if (!measure(N, threads, FIRST_SEED + repeat, repeat + 1,
                                 true, forward, back)) return 1;
                    sum_forward += forward;
                    sum_back += back;
                }
                std::fprintf(stderr, "N=%d P=%d: mean forward=%.6f, back=%.6f, total=%.6f s\n",
                    N, threads, sum_forward / REPEATS, sum_back / REPEATS,
                    (sum_forward + sum_back) / REPEATS);
            }
        }
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what()); return 1;
    }
}
