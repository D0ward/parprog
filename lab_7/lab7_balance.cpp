// Laboratory 7: prime search with MPI and OpenMP (C++17).
#include <mpi.h>
#include <omp.h>
#include <algorithm>
#include <climits>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

using Number = long long;

// Trial division: no sieve; the same function is used in both modes.
// d <= n / d is equivalent to d*d <= n without multiplication overflow.
bool is_prime(Number n) {
    if (n < 2) return false;
    for (Number d = 2; d <= n / d; ++d)
        if (n % d == 0) return false;
    return true;
}

Number parse_number(const char* s) {
    std::size_t pos = 0;
    Number n = std::stoll(s, &pos);
    if (s[pos] != '\0') throw std::invalid_argument("invalid number");
    return n;
}

std::ofstream open_file(const std::string& path) {
    std::ofstream f(path);
    if (!f) throw std::runtime_error("Cannot open " + path);
    f << std::setprecision(17);
    return f;
}

void save_summary(const std::string& prefix, Number start, Number end,
                  int processes, long long threads_total, double seconds,
                  const std::vector<Number>& primes) {
    auto csv = open_file(prefix + "_summary.csv");
    csv << "start,end,mpi_processes,total_threads,seconds,prime_count\n";
    csv << start << ',' << end << ',' << processes << ',' << threads_total
        << ',' << seconds << ',' << primes.size() << '\n';

    // Output all results, outside the timed computation.
    auto out = open_file(prefix + "_primes.txt");
    out << "Range: [" << start << ", " << end << "]\n"
        << "Prime count: " << primes.size() << "\n";
    for (Number n : primes) out << n << '\n';
    if (!csv || !out) throw std::runtime_error("Error writing results");

    std::cout << "Range: [" << start << ", " << end << "]\n"
              << "MPI processes: " << processes << "\n"
              << "Total threads: " << threads_total << "\n"
              << "Prime count: " << primes.size() << "\n"
              << "Elapsed: " << std::fixed << std::setprecision(6)
              << seconds << " s\n"
              << "Primes: " << prefix << "_primes.txt\n";
}

int main(int argc, char** argv) {
    const std::string mode = argc > 1 ? argv[1] : "";
    Number start = 0, end = 0;
    const bool cyclic = mode == "cyclic";
    Number chunk_size = 4096;
    int requested_threads = 1;
    std::string prefix;
    try {
        if ((mode == "seq" && (argc == 4 || argc == 5)) ||
            (mode == "mpi" && (argc == 5 || argc == 6)) ||
            (cyclic && argc == 7)) {
            start = parse_number(argv[2]);
            end = parse_number(argv[3]);
            // MPI_Gatherv uses int counts and displacements.
            if (start < 0 || end < start || end - start >= INT_MAX ||
                end == LLONG_MAX)
                throw std::invalid_argument("invalid range (max INT_MAX numbers)");
            if (mode == "mpi" || cyclic) {
                Number t = parse_number(argv[4]);
                if (t < 1 || t > INT_MAX)
                    throw std::invalid_argument("invalid thread count");
                requested_threads = static_cast<int>(t);
                prefix = argc >= 6 ? argv[5] : "parallel";
                if (cyclic) {
                    chunk_size = parse_number(argv[6]);
                    if (chunk_size < 1 || chunk_size > INT_MAX)
                        throw std::invalid_argument("invalid chunk size");
                }
            } else {
                prefix = argc == 5 ? argv[4] : "sequential";
            }
        } else {
            throw std::invalid_argument("invalid arguments");
        }
    } catch (const std::exception& e) {
        std::cerr << e.what() << "\n"
                  << "Usage: ./lab7 seq START END [PREFIX]\n"
                  << "   or: mpirun -np P ./lab7 mpi START END T [PREFIX]\n"
                  << "   or: mpirun -np P ./lab7 cyclic START END T PREFIX CHUNK\n";
        return 1;
    }

    // True sequential reference, without MPI and without OpenMP parallel regions.
    if (mode == "seq") {
        try {
            std::vector<Number> primes;
            double t0 = omp_get_wtime();
            for (Number n = start; n <= end; ++n)
                if (is_prime(n)) primes.push_back(n);
            double elapsed = omp_get_wtime() - t0;
            save_summary(prefix, start, end, 1, 1, elapsed, primes);
            return 0;
        } catch (const std::exception& e) {
            std::cerr << e.what() << '\n';
            return 1;
        }
    }

    // Only the main thread calls MPI; OpenMP threads perform local computations.
    int provided = 0;
    MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
    int rank = 0, size = 0;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);
    if (provided < MPI_THREAD_FUNNELED) {
        if (rank == 0) std::cerr << "MPI_THREAD_FUNNELED not available\n";
        MPI_Abort(MPI_COMM_WORLD, 1);
    }

    omp_set_dynamic(0);
    omp_set_num_threads(requested_threads);

    // Synchronize start; total time includes Scatter and result collection.
    MPI_Barrier(MPI_COMM_WORLD);
    double total_start = MPI_Wtime();

    const Number count = end - start + 1;
    const Number chunks = (count + chunk_size - 1) / chunk_size;
    const auto owned_chunks = [chunks, size](int r) -> Number {
        if (r >= chunks) return 0;
        return 1 + (chunks - 1 - r) / size;
    };

    // In cyclic mode, bounds are the first and last candidate of a rank.
    // The rank owns disjoint chunks between these bounds.
    std::vector<Number> bounds;
    Number block[2] = {};
    if (rank == 0) {
        bounds.resize(2ULL * size);
        const Number q = count / size, r = count % size;
        Number offset = start;
        for (int i = 0; i < size; ++i) {
            if (cyclic) {
                const Number owned = owned_chunks(i);
                if (owned == 0) {
                    bounds[2ULL * i] = start;
                    bounds[2ULL * i + 1] = start - 1;
                } else {
                    const Number last_chunk = i + (owned - 1) * size;
                    bounds[2ULL * i] = start + i * chunk_size;
                    bounds[2ULL * i + 1] =
                        start + std::min(count, (last_chunk + 1) * chunk_size) - 1;
                }
            } else {
                const Number length = q + (i < r ? 1 : 0);
                bounds[2ULL * i] = offset;
                bounds[2ULL * i + 1] = offset + length - 1;
                offset += length;
            }
        }
    }
    MPI_Scatter(bounds.data(), 2, MPI_LONG_LONG_INT, block, 2,
                MPI_LONG_LONG_INT, 0, MPI_COMM_WORLD);
    const Number rank_chunks = owned_chunks(rank);

    std::vector<Number> local_primes;
    int actual_threads = 0;
    double local_start = MPI_Wtime();

    #pragma omp parallel shared(local_primes, actual_threads, block)
    {
        std::vector<Number> thread_primes;
        #pragma omp single
        actual_threads = omp_get_num_threads();

        if (cyclic) {
            // Rank r owns chunks r, r+P, r+2P, ...
            // Divide its chunk indices statically across the OpenMP threads.
            #pragma omp for schedule(static) nowait
            for (Number j = 0; j < rank_chunks; ++j) {
                const Number first = (rank + j * size) * chunk_size;
                const Number stop = std::min(count, first + chunk_size);
                for (Number offset = first; offset < stop; ++offset) {
                    const Number n = start + offset;
                    if (is_prime(n)) thread_primes.push_back(n);
                }
            }
        } else {
            #pragma omp for schedule(static) nowait
            for (Number n = block[0]; n <= block[1]; ++n) {
                if (is_prime(n)) thread_primes.push_back(n);
            }
        }
        // A single synchronized merge per thread; no data race on vector.
        #pragma omp critical
        local_primes.insert(local_primes.end(),
                            thread_primes.begin(), thread_primes.end());
    }
    std::sort(local_primes.begin(), local_primes.end());
    double local_elapsed = MPI_Wtime() - local_start;

    // First collect sizes, then all prime numbers with MPI_Gatherv.
    int local_count = static_cast<int>(local_primes.size());
    std::vector<int> counts(rank == 0 ? size : 0);
    std::vector<int> displs(rank == 0 ? size : 0);
    std::vector<int> threads(rank == 0 ? size : 0);
    std::vector<double> times(rank == 0 ? size : 0);
    MPI_Gather(&local_count, 1, MPI_INT, counts.data(), 1,
               MPI_INT, 0, MPI_COMM_WORLD);
    MPI_Gather(&actual_threads, 1, MPI_INT, threads.data(), 1,
               MPI_INT, 0, MPI_COMM_WORLD);
    MPI_Gather(&local_elapsed, 1, MPI_DOUBLE, times.data(), 1,
               MPI_DOUBLE, 0, MPI_COMM_WORLD);

    std::vector<Number> all_primes;
    if (rank == 0) {
        int offset = 0;
        for (int i = 0; i < size; ++i) {
            displs[i] = offset;
            offset += counts[i];
        }
        all_primes.resize(offset);
    }
    MPI_Gatherv(local_primes.data(), local_count, MPI_LONG_LONG_INT,
                all_primes.data(), counts.data(), displs.data(),
                MPI_LONG_LONG_INT, 0, MPI_COMM_WORLD);
    // Contiguous blocks already arrive in globally sorted order.
    // Charge global reordering in the cyclic variant to its total time.
    if (rank == 0 && cyclic && size > 1)
        std::sort(all_primes.begin(), all_primes.end());

    // Wait until the work and collective result collection finish everywhere.
    MPI_Barrier(MPI_COMM_WORLD);
    double elapsed = MPI_Wtime() - total_start;
    double total_elapsed = 0;
    MPI_Reduce(&elapsed, &total_elapsed, 1, MPI_DOUBLE, MPI_MAX, 0,
               MPI_COMM_WORLD);

    int result = 0;
    if (rank == 0) {
        try {
            const long long total_threads =
                std::accumulate(threads.begin(), threads.end(), 0LL);
            save_summary(prefix, start, end, size, total_threads,
                         total_elapsed, all_primes);

            auto csv = open_file(prefix + "_ranks.csv");
            csv << "rank,start,end,threads,seconds,prime_count\n";
            for (int i = 0; i < size; ++i) {
                csv << i << ',' << bounds[2ULL * i] << ','
                    << bounds[2ULL * i + 1] << ',' << threads[i] << ','
                    << times[i] << ',' << counts[i] << '\n';
                std::cout << "Rank " << i << ": [" << bounds[2ULL * i]
                          << ", " << bounds[2ULL * i + 1] << "], "
                          << threads[i] << " threads, " << times[i]
                          << " s, " << counts[i] << " primes\n";
                if (threads[i] != requested_threads)
                    std::cerr << "Warning: rank " << i
                              << " did not get the requested thread count\n";
            }
            if (!csv) throw std::runtime_error("Error writing rank statistics");
        } catch (const std::exception& e) {
            std::cerr << e.what() << '\n';
            result = 1;
        }
    }
    MPI_Bcast(&result, 1, MPI_INT, 0, MPI_COMM_WORLD);
    MPI_Finalize();
    return result;
}
