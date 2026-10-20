#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <omp.h>

int main(int argc, char** argv) {
    
    const int size = 10000000;     ///< Number of array elements
    const int times = 100;
    const int random_seed = 920214; ///< RNG seed
    const int target = 16;          ///< Number to look for

    int* array = 0;                 ///< The array we need to find the max in
    int  index = -1;                ///< The index of the element we need

    /* Initialize the RNG */
    srand(random_seed);
    printf("| Threads | avg_time |\n");
    for(int threads = 1; threads <= 16; threads++)
    {
        double time_summ = 0.0;

        /* Generate the random array */
        array = (int*)malloc(size*sizeof(int));
        for (int t = 0; t < times; t++){

            for(int i=0; i<size; i++) { array[i] = rand(); }

            clock_t begin = clock();

            #pragma omp parallel num_threads(threads) shared(array, size, target) reduction(min: index) default(none)
            {
                #pragma omp for
                for(int i = 0; i < size; i++) {
                    if(index == size && array[i] == target) {
                        index = i;
                    }
                }
            }

            clock_t end = clock();
            double exec_time = ((double)(end - begin)) / CLOCKS_PER_SEC;
            
            time_summ += exec_time;
            
        }

        double avg_time = (time_summ / times) * 1e6;
        printf("| %8d | %8.3lf |\n", threads, avg_time);
        free(array);

    }
    
    
    return 0;
}