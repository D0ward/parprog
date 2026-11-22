#pragma once
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <vector>
#include <chrono>
#include <omp.h>
#include <limits>
#include <stdexcept>

inline void generate_matrix(std::vector<double>& A, int N)
{
    for (int i = 0; i < N; i++)
    {
        double off_sum = 0.0;
        for (int j = 0; j < N; j++)
        {
            if (i != j)
            {
                double v = (double)(rand() % 100) / 10.0;
                A[i * N + j] = v;
                off_sum += fabs(v);
            }
        }
        A[i * N + i] = off_sum + 1.0 + (double)(rand() % 100) / 10.0;
    }
}

inline void generate_rhs(const std::vector<double>& A, std::vector<double>& b, std::vector<double>& x_ref, int N)
{
    for (int i = 0; i < N; i++) { x_ref[i] = (double)(rand() % 100) / 10.0; }

    for (int i = 0; i < N; i++)
    {
        double s = 0.0;
        for (int j = 0; j < N; j++) { s += A[i * N + j] * x_ref[j]; }
        b[i] = s;
    }
}

inline void forward_elimination(std::vector<double>& A, std::vector<double>& b, int N)
{
    for (int k = 0; k < N; k++)
    {
        double pivot = A[k * N + k];
        for (int i = k + 1; i < N; i++)
        {
            double factor = A[i * N + k] / pivot;
            for (int j = k; j < N; j++)
            {
                A[i * N + j] -= factor * A[k * N + j];
            }
            b[i] -= factor * b[k];
        }
    }
}

inline void forward_elimination_parallel(std::vector<double>& A, std::vector<double>& b, int N)
{
    // A single team is reused for all dependent elimination steps.
    #pragma omp parallel default(none) shared(A, b, N)
    {
        for (int k = 0; k < N; ++k)
        {
            const double pivot = A[k * N + k];
            #pragma omp for schedule(static)
            for (int i = k + 1; i < N; ++i)
            {
                const double factor = A[i * N + k] / pivot;
                for (int j = k; j < N; ++j)
                    A[i * N + j] -= factor * A[k * N + j];
                b[i] -= factor * b[k];
            }
            // The implicit barrier is mandatory before step k + 1.
        }
    }
}

inline void back_substitution(const std::vector<double>& A, const std::vector<double>& b, std::vector<double>& x, int N)
{
    for (int i = N - 1; i >= 0; i--)
    {
        double s = b[i];
        for (int j = i + 1; j < N; j++) { s -= A[i * N + j] * x[j]; }
        x[i] = s / A[i * N + i];
    }
}

inline bool check_solution(const std::vector<double>& x, const std::vector<double>& x_ref, int N, double& max_err)
{
    const double tolerance = 1e-6;

    max_err = 0.0;
    for (int i = 0; i < N; i++)
    {
        double err = fabs(x[i] - x_ref[i]);
        if (!std::isfinite(err)) { max_err = std::numeric_limits<double>::infinity(); return false; }
        if (err > max_err) { max_err = err; }
    }

    return (max_err < tolerance);
}

inline void solve_and_time(std::vector<double>& A, std::vector<double>& b, std::vector<double>& x, int N, bool parallel, double& t_forward, double& t_back)
{
    auto t0 = omp_get_wtime();
    
    if (parallel) { forward_elimination_parallel(A, b, N); }
    else          { forward_elimination(A, b, N);          }

    auto t1 = omp_get_wtime();

    back_substitution(A, b, x, N);
    
    auto t2 = omp_get_wtime();

    t_forward =t1 - t0;
    t_back    = t2 - t1;
}


// Generate fresh data for every repetition; initialization and checking are not timed.
inline bool measure(int N, int threads, unsigned seed, int repeat,
                    bool parallel, double& forward, double& back)
{
    std::srand(seed);
    std::vector<double> A(static_cast<size_t>(N) * N), b(N), x(N), ref(N);
    generate_matrix(A, N);
    generate_rhs(A, b, ref, N);
    solve_and_time(A, b, x, N, parallel, forward, back);
    double error;
    const bool ok = check_solution(x, ref, N, error);
    std::printf("%s,%d,%d,%d,%u,%.12g,%.12g,%.12g,%.12g,%s\n",
        parallel ? "par" : "seq", N, threads, repeat, seed,
        forward, back, forward + back, error, ok ? "OK" : "FAILED");
    std::fflush(stdout);
    return ok;
}
