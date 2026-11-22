#define _POSIX_C_SOURCE 200112L
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <omp.h>

#ifndef N
#define N 32000000UL
#endif
#ifndef REPS
#define REPS 9
#endif
#ifndef BARRIER_ITERS
#define BARRIER_ITERS 10000
#endif
static volatile double checksum;
static double median(double *v, int n) {
    for(int i=1;i<n;i++){double x=v[i];int j=i;while(j>0&&v[j-1]>x){v[j]=v[j-1];j--;}v[j]=x;}
    return v[n/2];
}
int main(void){
    omp_set_dynamic(0);
    const size_t bytes=N*sizeof(double);
    double *a=NULL;
    if(posix_memalign((void**)&a,64,bytes)){perror("posix_memalign");return 1;}
    #pragma omp parallel for schedule(static)
    for(size_t i=0;i<N;i++)a[i]=(double)(i%97);
    FILE *f=fopen("memory_barrier_results.csv","w");
    if(!f){perror("fopen");free(a);return 1;}
    fprintf(f,"threads,read_median_us,effective_read_gbs,barrier_pair_ns,baseline_pair_ns,barrier_extra_ns,actual_threads\n");
    for(int p=1;p<=16;p++){
        double timings[REPS];
        double sum=0;
        int actual=0;
        for(int r=0;r<REPS;r++){
            double start=omp_get_wtime();
            #pragma omp parallel num_threads(p) reduction(+:sum)
            {
                #pragma omp single
                actual=omp_get_num_threads();
                #pragma omp for schedule(static)
                for(size_t i=0;i<N;i++)sum+=a[i];
            }
            timings[r]=(omp_get_wtime()-start)*1e6;
        }
        checksum=sum;
        double read_us=median(timings,REPS);
        /* Paired test: same persistent parallel team, same loop work,
           one version has two explicit barriers per iteration. */
        double start=omp_get_wtime();
        #pragma omp parallel num_threads(p)
        {
            volatile int local=omp_get_thread_num();
            for(int k=0;k<BARRIER_ITERS;k++)local+=(k&1);
        }
        double base_us=(omp_get_wtime()-start)*1e6;
        start=omp_get_wtime();
        #pragma omp parallel num_threads(p)
        {
            volatile int local=omp_get_thread_num();
            for(int k=0;k<BARRIER_ITERS;k++){
                local+=(k&1);
                #pragma omp barrier
                #pragma omp barrier
            }
        }
        double bar_us=(omp_get_wtime()-start)*1e6;
        double extra_ns=(bar_us-base_us)*1000.0/(2.0*BARRIER_ITERS);
        fprintf(f,"%d,%.3f,%.3f,%.3f,%.3f,%.3f,%d\n",p,read_us,(double)bytes/read_us/1000.0,bar_us*1000.0/(2*BARRIER_ITERS),base_us*1000.0/(2*BARRIER_ITERS),extra_ns,actual);
        printf("%2d threads: read %.1f GB/s, barrier incremental %.1f ns\n",p,(double)bytes/read_us/1000.0,extra_ns);
    }
    fclose(f);free(a);return 0;
}
