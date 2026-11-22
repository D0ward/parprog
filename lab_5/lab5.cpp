// Linux: mpicxx -O2 -std=c++17 lab5.cpp -o lab5
// Проверка: mpiexec -n 4 ./lab5 --check
// Замер: mpiexec -n 4 ./lab5 [размер_массива [число_повторов]]

#include <mpi.h>

#include <algorithm>
#include <charconv>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <limits>
#include <locale>
#include <new>
#include <string_view>
#include <vector>

namespace
{
    constexpr int default_count = 10'000'000;
    constexpr int default_repeats = 100;
    constexpr unsigned random_seed = 920215;

    bool parse_positive(const char *argument, int &value)
    {
        const char *end = argument + std::strlen(argument);
        const auto result = std::from_chars(argument, end, value);
        return result.ec == std::errc{} && result.ptr == end && value > 0;
    }
} // namespace

int main(int argc, char **argv)
{
    MPI_Init(&argc, &argv);

    int rank = 0;
    int processes = 0;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &processes);

    const bool check = argc == 2 && std::string_view(argv[1]) == "--check";
    int count = check ? 10 : default_count;
    int repeats = check ? 1 : default_repeats;
    if (!check && (argc > 3 || (argc >= 2 && !parse_positive(argv[1], count)) || (argc == 3 && !parse_positive(argv[2], repeats))))
    {
        if (rank == 0)
        {
            std::cerr << "Usage: lab5 [--check | [array_size [repeats]]]\n";
        }
        MPI_Finalize();
        return EXIT_FAILURE;
    }

    std::vector<int> array;
    try
    {
        array.resize(count);
    }
    catch (const std::bad_alloc &)
    {
        std::cerr << "Rank " << rank << ": cannot allocate the array\n";
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        return EXIT_FAILURE;
    }

    // Приведение к long long защищает произведение от переполнения.
    const int begin = static_cast<long long>(rank) * count / processes;
    const int end = (static_cast<long long>(rank) + 1) * count / processes;
    constexpr int lowest = std::numeric_limits<int>::lowest();
    double total_seconds = 0.0;
    int global_max = lowest;
    int valid = 1;

    if (rank == 0)
    {
        std::srand(random_seed);
    }

    for (int repeat = 0; repeat < repeats; ++repeat)
    {
        int expected = lowest;
        if (rank == 0)
        {
            for (int &element : array)
            {
                element = std::rand();
                expected = std::max(expected, element);
            }
        }

        // Подготовка массива и барьер находятся за пределами замера.
        MPI_Barrier(MPI_COMM_WORLD);
        const double start_time = (rank == 0) ? MPI_Wtime() : 0.0;

        MPI_Bcast(array.data(), count, MPI_INT, 0, MPI_COMM_WORLD);

        // При processes > count некоторые процессы получают пустой диапазон.
        int local_max = lowest;
        for (int i = begin; i < end; ++i)
        {
            local_max = std::max(local_max, array[i]);
        }

        MPI_Reduce(&local_max, &global_max, 1, MPI_INT, MPI_MAX, 0, MPI_COMM_WORLD);

        if (rank == 0)
        {
            total_seconds += MPI_Wtime() - start_time;
            if (global_max != expected)
            {
                std::cerr << "Iteration " << repeat + 1 << ": expected "
                          << expected << ", got " << global_max << '\n';
                valid = 0;
            }
        }
        MPI_Bcast(&valid, 1, MPI_INT, 0, MPI_COMM_WORLD);
        if (!valid)
        {
            break;
        }
    }

    if (rank == 0 && valid)
    {
        if (check)
        {
            std::cout << "OK. Processes: " << processes << ", array size: " << count
                      << ", maximum: " << global_max << '\n';
        }
        else
        {
            std::cout.imbue(std::locale::classic());
            std::cout << "processes,count,repeats,time_us\n"
                      << processes << ',' << count << ',' << repeats << ','
                      << std::fixed << std::setprecision(6)
                      << total_seconds * 1'000'000.0 / repeats << '\n';
        }
    }

    MPI_Finalize();
    return valid ? EXIT_SUCCESS : EXIT_FAILURE;
}
