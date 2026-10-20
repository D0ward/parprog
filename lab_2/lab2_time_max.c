#include <stdio.h>
#include <stdlib.h>
#include <time.h>


int main(int argc, char** argv) {
    
    const int max_count = 10000000;     ///< Number of array elements
    const int min_count = 100000;
    const int times = 100;
    const int random_seed = 920214; ///< RNG seed
              ///< Number to look for

    int* array = 0;                 ///< The array we need to find the max in
    int  index = -1;                ///< The index of the element we need

    /* Initialize the RNG */
    srand(random_seed);
    printf("| Count | avg_time |\n");
    for(int count = min_count; count <= max_count; count += (max_count - min_count)/20)
    {
        double time_summ = 0.0;

        /* Generate the random array */
        array = (int*)malloc(count*sizeof(int));
        for (int t = 0; t < times; t++){

            for(int i=0; i<count; i++) { array[i] = rand(); }
            
            const int target = array[count-1];

            clock_t begin = clock();

            for(int i = 0; i < count; i++) {
                if(array[i] == target) {
                    index = i;
                    break;
                }
            }

            clock_t end = clock();
            double exec_time = ((double)(end - begin)) / CLOCKS_PER_SEC;
            
            time_summ += exec_time;
            
        }

        double avg_time = (time_summ / times) * 1e6;
        printf("| %8d | %8.3lf |\n", count, avg_time);
        free(array);

    }
    
    
    return 0;
}