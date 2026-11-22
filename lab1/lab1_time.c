#include <stdio.h>
#include <stdlib.h>
#include <time.h>



int main(int argc, char** argv)
{
    srand((unsigned int)time(NULL));
    
    const int count_min = 10000;
    const int count_max = 10000000;
    const int times = 100;

    printf("|    n     |    avg_time  |\n");
    printf("---------------------------\n");

    for (int c = count_min; c <= count_max; c += (count_max - count_min) / 20){
        double time_summ = 0.0; 

        int* array = (int*)malloc(c * sizeof(int));

        for (int t = 0; t < times; t++){

            // init random array
            for (int i = 0; i < c; i++){
                array[i] = rand();
            }

            int max_val = array[0];
            clock_t START = clock();
            
            for (int i = 1; i < c; ++i){
                if (array[i] > max_val){
                    max_val = array[i];
                }
            }
            
            clock_t END = clock();

            // defense from gcc optimizations
            volatile int prevent_optimization = max_val;

            double exec_time = ((double)(END - START)) / CLOCKS_PER_SEC;
            time_summ += exec_time;
        }

        double avg_time = (time_summ / times) * 1e6;
        
        printf("| %8d | %12.3lf |\n", c, avg_time);

        free(array);
    }

    return 0;
}