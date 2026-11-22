#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
#include <time.h>

int main(int argc, char** argv)
{
    srand((unsigned int)time(NULL));
    
    const int count = 10000000;
    const int times = 1000;
    
    printf("OpenMP version: %d\n", _OPENMP);
    printf("Array size: %d elements\n", count);
    printf("===============================\n");

    int* array = (int*)malloc(count * sizeof(int));
    
    for(int i = 0; i < count; i++){ 
        array[i] = rand(); 
    }

    printf("| Threads  |    avg_time  |\n");
    printf("---------------------------\n");


    for (int thread_counts = 1; thread_counts <= 16; thread_counts++){
        double time_summ = 0.0;


        for (int t = 0; t < times; t++){
            
            int max_val = array[0]; 

            double start_time = omp_get_wtime();

            #pragma omp parallel num_threads(thread_counts) shared(array, count) reduction(max: max_val)
            {
                #pragma omp for
                for(int i = 0; i < count; i++){
                    if(array[i] > max_val){ 
                        max_val = array[i]; 
                    }
                }
            }

            double end_time = omp_get_wtime();
            
            time_summ += (end_time - start_time);

            volatile int prevent_optimization = max_val;
        }

        double avg_time = (time_summ / times) * 1e6;

        printf("| %8d | %12.3lf |\n", thread_counts, avg_time);
    }

    free(array);
    return 0;
}
