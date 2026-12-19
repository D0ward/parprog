#include <mpi.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <locale>
#include <new>
#include <vector>

namespace {
constexpr int default_count = 10'000'000;
constexpr int default_repeats = 100;

enum class Method { broadcast, allgather };

bool parse_positive(const char* argument, int& value)
{
    const char* end = argument + std::strlen(argument);
    const auto result = std::from_chars(argument, end, value);
    return result.ec == std::errc{} && result.ptr == end && value > 0;
}

// Значение зависит только от глобального индекса и номера повтора.
std::uint32_t element_at(std::uint32_t index, std::uint32_t seed)
{
    std::uint32_t value = index + seed * 0x9e3779b9u;
    value = (value ^ (value >> 16)) * 0x85ebca6bu;
    value = (value ^ (value >> 13)) * 0xc2b2ae35u;
    return value ^ (value >> 16);
}
}  // namespace

int main(int argc, char** argv)
{
    MPI_Init(&argc, &argv);
    int rank = 0;
    int processes = 0;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &processes);

    int count = default_count;
    int repeats = default_repeats;
    if (argc > 3 || (argc >= 2 && !parse_positive(argv[1], count))
                 || (argc == 3 && !parse_positive(argv[2], repeats))) {
        if (rank == 0) {
            std::cerr << "Usage: lab5_generation [array_size [repeats]]\n";
        }
        MPI_Finalize();
        return EXIT_FAILURE;
    }

    // MPI_Allgather требует равных блоков. Буфер дополняется нулями.
    const int block = count / processes + (count % processes != 0);
    const auto begin = static_cast<std::size_t>(rank) * block;
    const auto end = std::min(begin + block, static_cast<std::size_t>(count));
    const auto padded_count = static_cast<std::size_t>(processes) * block;

    std::vector<std::uint32_t> array;
    try {
        array.resize(padded_count, 0);
    } catch (const std::bad_alloc&) {
        std::cerr << "Rank " << rank << ": cannot allocate the array\n";
        MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
        return EXIT_FAILURE;
    }

    const auto run = [&](Method method, std::uint32_t seed) {
        MPI_Barrier(MPI_COMM_WORLD);
        const double start = MPI_Wtime();

        if (method == Method::broadcast) {
            if (rank == 0) {
                for (int i = 0; i < count; ++i) {
                    array[i] = element_at(i, seed);
                }
            }
        } else {
            for (std::size_t i = begin; i < end; ++i) {
                array[i] = element_at(static_cast<std::uint32_t>(i), seed);
            }
        }

        const double generated = MPI_Wtime();
        if (method == Method::broadcast) {
            MPI_Bcast(array.data(), count, MPI_UINT32_T, 0, MPI_COMM_WORLD);
        } else {
            MPI_Allgather(MPI_IN_PLACE, 0, MPI_UINT32_T, array.data(), block,
                          MPI_UINT32_T, MPI_COMM_WORLD);
        }
        const double finished = MPI_Wtime();
        return std::array<double, 3>{
            generated - start, finished - generated, finished - start
        };
    };

    // Два прогревочных запуска с проверкой полного массива на каждом процессе.
    const auto check = [&](Method method, std::uint32_t seed) {
        run(method, seed);
        for (int i = 0; i < count; ++i) {
            if (array[i] != element_at(i, seed)) {
                std::cerr << "Rank " << rank << ": invalid element at index " << i << '\n';
                MPI_Abort(MPI_COMM_WORLD, EXIT_FAILURE);
                std::exit(EXIT_FAILURE);
            }
        }
    };
    check(Method::broadcast, 0);
    check(Method::allgather, 1);

    std::array<double, 3> broadcast_sum{};
    std::array<double, 3> allgather_sum{};
    const auto measure = [&](Method method, std::uint32_t seed, auto& sum) {
        const auto local = run(method, seed);
        std::array<double, 3> maximum{};
        MPI_Reduce(local.data(), maximum.data(), static_cast<int>(local.size()),
                   MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
        if (rank == 0) {
            for (std::size_t i = 0; i < sum.size(); ++i) {
                sum[i] += maximum[i];
            }
        }
    };

    for (int trial = 0; trial < repeats; ++trial) {
        const auto seed = static_cast<std::uint32_t>(trial) + 2;
        // Обе схемы получают одинаковые данные. Порядок запуска чередуется.
        if (trial % 2 == 0) {
            measure(Method::broadcast, seed, broadcast_sum);
            measure(Method::allgather, seed, allgather_sum);
        } else {
            measure(Method::allgather, seed, allgather_sum);
            measure(Method::broadcast, seed, broadcast_sum);
        }
    }

    if (rank == 0) {
        std::cout.imbue(std::locale::classic());
        std::cout << "processes,count,repeats,method,generation_us,collective_us,total_us\n"
                  << std::fixed << std::setprecision(6);
        const auto print = [&](const char* name, const auto& sum) {
            std::cout << processes << ',' << count << ',' << repeats << ',' << name;
            for (double seconds : sum) {
                std::cout << ',' << seconds * 1'000'000.0 / repeats;
            }
            std::cout << '\n';
        };
        print("broadcast", broadcast_sum);
        print("allgather", allgather_sum);
    }

    MPI_Finalize();
    return EXIT_SUCCESS;
}
