#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <omp.h>
#include <limits.h>

#ifndef REPEATS
#define REPEATS 1000
#endif

int main() {
    
    const int size = 10000000;     ///< Number of array elements
   
    const int random_seed = 920214; ///< RNG seed
    const int target = 16;          ///< Number to look for

    int* array = 0;                 ///< The array we need to find the max in

    srand(random_seed);

    array = malloc((size_t)size * sizeof(*array));
    for (int i = 0; i < size; ++i) array[i] = rand();
    

    for (int i = 0; i < size; ++i) if (array[i] == target) array[i] = 17;
    array[size - 1] = target;
    
    omp_set_dynamic(0);
    
    printf("threads,search_us,empty_parallel_us,index\n");
    for (int threads = 1; threads <= 16; ++threads) {
        double search_total = 0, overhead_total = 0;
        int answer = -1;
        for (int r = 0; r < REPEATS; ++r) {
            int index = INT_MAX;
            double start = omp_get_wtime();
            
            #pragma omp parallel num_threads(threads) reduction(min:index)
            {
                #pragma omp for schedule(static)
                for (int i = 0; i < size; ++i)
                    if (array[i] == target && i < index) index = i;
            }
            
            search_total += omp_get_wtime() - start;
            answer = index == INT_MAX ? -1 : index;
            
            volatile int sink = 0;
            start = omp_get_wtime();
            #pragma omp parallel num_threads(threads) reduction(+:sink)
            { 
                sink += omp_get_thread_num() == -1; 
            }
            overhead_total += omp_get_wtime() - start;
        }

        printf("%d,%.3f,%.3f,%d\n", threads, search_total * 1e6 / REPEATS, overhead_total * 1e6 / REPEATS, answer);
    }

    free(array);

    return 0;
}