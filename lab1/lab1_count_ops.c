#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <stdint.h>
#include <inttypes.h>

int main(int argc, char** argv)
{
    const int count_min = 10000;
    const int count_max = 10000000;
    const int times = 100;
    srand(time(NULL));

    uint64_t op_count = 0;
    uint64_t avg_op_count = 0;

    int* array = NULL;

    printf("|    n     | avg_op_count |\n");
    printf("---------------------------\n");
    for (int c = count_min; c <= count_max; c += (count_max - count_min) / 20) {
        op_count = 0;

        array = (int*) malloc(c * sizeof(int));

        for (int t = 0; t < times; t++){

            for (int i = 0; i < c; i++){
                array[i] = rand();
            }

            int max = -1;
            uint64_t current_array_ops = 0;

            for (int i = 0; i < c; ++i){
                if (array[i] > max) {
                    max = array[i];
                    current_array_ops += 3;
                } else {
                    current_array_ops += 2;
                }
            }
            op_count += current_array_ops;
        }

        avg_op_count = op_count / times;
        printf("| %8d | %13ld|\n", c, avg_op_count);
        free(array);
        array = NULL;
    }

    return 0;
}
