#include "gauss.hpp"
#include <exception>

// Number of NEW measurements for each point (previous measurements are separate).
constexpr int REPEATS = 10;
constexpr unsigned FIRST_SEED = 920220; // continues after the first five seeds
constexpr int SIZES[] = {500, 1000, 1500, 2000, 2500, 3000};

int main()
{
    try {
        std::printf("mode,N,threads,repeat,seed,forward_s,back_s,total_s,max_error,status");
        for (int N : SIZES) {
            double sum_forward = 0.0, sum_back = 0.0;
            for (int repeat = 0; repeat < REPEATS; ++repeat) {
                double forward, back;
                if (!measure(N, 1, FIRST_SEED + repeat, repeat + 1,
                             false, forward, back)) return 1;
                sum_forward += forward;
                sum_back += back;
            }
            std::fprintf(stderr, "N=%d: mean forward=%.6f, back=%.6f, total=%.6f s\n",
                N, sum_forward / REPEATS, sum_back / REPEATS,
                (sum_forward + sum_back) / REPEATS);
        }
    } catch (const std::exception& e) {
        std::fprintf(stderr, "%s\n", e.what()); return 1;
    }
}
