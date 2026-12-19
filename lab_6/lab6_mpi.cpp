#include <mpi.h>

#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <limits>
#include <system_error>
#include <vector>

constexpr unsigned first_seed = 920220;
constexpr double tolerance = 1e-6;

void prepare_data(std::vector<double>& A, std::vector<double>& b,
                  std::vector<double>& x_ref, int n, unsigned seed)
{
    std::srand(seed);
    for (int i = 0; i < n; ++i) {
        double* row = A.data() + static_cast<std::size_t>(i) * n;
        double off_sum = 0.0;
        for (int j = 0; j < n; ++j) {
            if (i != j) {
                row[j] = (std::rand() % 100) / 10.0;
                off_sum += std::abs(row[j]);
            }
        }
        row[i] = off_sum + 1.0 + (std::rand() % 100) / 10.0;
    }

    for (double& value : x_ref) {
        value = (std::rand() % 100) / 10.0;
    }
    for (int i = 0; i < n; ++i) {
        const double* row = A.data() + static_cast<std::size_t>(i) * n;
        double sum = 0.0;
        for (int j = 0; j < n; ++j) {
            sum += row[j] * x_ref[j];
        }
        b[i] = sum;
    }
}

void forward_elimination(std::vector<double>& A, std::vector<double>& b,
                         std::vector<double>& pivot, int n, int rank, int rows)
{
    const int first_row = rank * rows;
    for (int k = 0; k < n; ++k) {
        const int owner = k / rows;
        double pivot_b = 0.0;
        if (rank == owner) {
            const int local_k = k - first_row;
            const double* row = A.data() + static_cast<std::size_t>(local_k) * n;
            std::copy_n(row, n, pivot.begin());
            pivot_b = b[local_k];
        }

        // The owner broadcasts the pivot row and its right-hand side.
        MPI_Bcast(pivot.data(), n, MPI_DOUBLE, owner, MPI_COMM_WORLD);
        MPI_Bcast(&pivot_b, 1, MPI_DOUBLE, owner, MPI_COMM_WORLD);

        for (int i = std::max(0, k + 1 - first_row); i < rows; ++i) {
            double* row = A.data() + static_cast<std::size_t>(i) * n;
            const double factor = row[k] / pivot[k];
            for (int j = k; j < n; ++j) {
                row[j] -= factor * pivot[j];
            }
            b[i] -= factor * pivot_b;
        }
    }
}

void back_substitution(const std::vector<double>& A, const std::vector<double>& b,
                       std::vector<double>& x, int n)
{
    for (int i = n - 1; i >= 0; --i) {
        const double* row = A.data() + static_cast<std::size_t>(i) * n;
        double sum = b[i];
        for (int j = i + 1; j < n; ++j) {
            sum -= row[j] * x[j];
        }
        x[i] = sum / row[i];
    }
}

double max_error(const std::vector<double>& x, const std::vector<double>& x_ref)
{
    double error = 0.0;
    for (std::size_t i = 0; i < x.size(); ++i) {
        if (!std::isfinite(x[i])) {
            return std::numeric_limits<double>::infinity();
        }
        error = std::max(error, std::abs(x[i] - x_ref[i]));
    }
    return error;
}

bool parse_positive(const char* arg, int& value)
{
    const char* end = arg + std::strlen(arg);
    const auto parsed = std::from_chars(arg, end, value);
    return parsed.ec == std::errc{} && parsed.ptr == end && value > 0;
}

int benchmark(int argc, char** argv, int rank, int workers)
{
    int n = 3000;
    int repeats = 10;
    if (argc > 3 || (argc > 1 && !parse_positive(argv[1], n)) ||
        (argc > 2 && !parse_positive(argv[2], repeats))) {
        if (rank == 0) {
            std::fprintf(stderr, "Usage: %s [N=3000] [repeats=10]\n", argv[0]);
        }
        return 1;
    }
    if (n % workers != 0) {
        if (rank == 0) {
            std::fprintf(stderr, "N (%d) must be divisible by process count (%d).\n",
                         n, workers);
        }
        return 1;
    }

    const int rows = n / workers;
    if (rows > std::numeric_limits<int>::max() / n ||
        static_cast<std::size_t>(n) > std::vector<double>().max_size() / n) {
        if (rank == 0) {
            std::fprintf(stderr, "Matrix size exceeds the supported count or storage limit.\n");
        }
        return 1;
    }
    const int local_count = rows * n;

    std::vector<double> A, b, x, x_ref;
    if (rank == 0) {
        A.resize(static_cast<std::size_t>(n) * n);
        b.resize(n);
        x.resize(n);
        x_ref.resize(n);
        std::puts("n,workers,repeat,seed,forward_s,back_s,total_s,max_error");
    }
    std::vector<double> local_A(local_count), local_b(rows), pivot(n);

    for (int run = 0; run < repeats; ++run) {
        const unsigned seed = first_seed + static_cast<unsigned>(run);
        if (rank == 0) {
            prepare_data(A, b, x_ref, n, seed);
        }

        MPI_Scatter(A.data(), local_count, MPI_DOUBLE, local_A.data(), local_count,
                    MPI_DOUBLE, 0, MPI_COMM_WORLD);
        MPI_Scatter(b.data(), rows, MPI_DOUBLE, local_b.data(), rows,
                    MPI_DOUBLE, 0, MPI_COMM_WORLD);

        MPI_Barrier(MPI_COMM_WORLD);
        const double forward_start = MPI_Wtime();
        forward_elimination(local_A, local_b, pivot, n, rank, rows);
        const double local_time = MPI_Wtime() - forward_start;
        double forward_time = 0.0;
        MPI_Reduce(&local_time, &forward_time, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);

        MPI_Gather(local_A.data(), local_count, MPI_DOUBLE, A.data(), local_count,
                   MPI_DOUBLE, 0, MPI_COMM_WORLD);
        MPI_Gather(local_b.data(), rows, MPI_DOUBLE, b.data(), rows,
                   MPI_DOUBLE, 0, MPI_COMM_WORLD);

        int valid = 1;
        if (rank == 0) {
            const double back_start = MPI_Wtime();
            back_substitution(A, b, x, n);
            const double back_time = MPI_Wtime() - back_start;
            const double error = max_error(x, x_ref);
            valid = error < tolerance;
            if (valid) {
                std::printf("%d,%d,%d,%u,%.12g,%.12g,%.12g,%.12g\n", n, workers, run + 1, seed,
                            forward_time, back_time, forward_time + back_time, error);
                std::fflush(stdout);
            } else {
                std::fprintf(stderr, "Solution check failed on run %d: error %.6g.\n",
                             run + 1, error);
            }
        }
        MPI_Bcast(&valid, 1, MPI_INT, 0, MPI_COMM_WORLD);
        if (!valid) {
            return 2;
        }
    }
    return 0;
}

int main(int argc, char** argv)
{
    MPI_Init(&argc, &argv);
    int rank = 0;
    int workers = 0;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &workers);

    try {
        const int result = benchmark(argc, argv, rank, workers);
        MPI_Finalize();
        return result;
    } catch (const std::exception& error) {
        std::fprintf(stderr, "Rank %d: %s\n", rank, error.what());
        MPI_Abort(MPI_COMM_WORLD, 3);
        return 3;
    }
}
