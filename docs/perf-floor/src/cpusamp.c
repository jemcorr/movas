// Per-core CPU sampler: every <ms> milliseconds prints epoch time and per-core busy fraction since the last sample, until killed or <secs> elapse.
#include <mach/mach.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/time.h>
#include <unistd.h>
int main(int argc, char **argv) {
  int ms = argc > 1 ? atoi(argv[1]) : 100; double secs = argc > 2 ? atof(argv[2]) : 60;
  natural_t n; processor_info_array_t a, prev = 0; mach_msg_type_number_t cnt, pcnt = 0;
  struct timeval t0; gettimeofday(&t0, 0); double start = t0.tv_sec + t0.tv_usec / 1e6;
  for (;;) {
    host_processor_info(mach_host_self(), PROCESSOR_CPU_LOAD_INFO, &n, &a, &cnt);
    struct timeval tv; gettimeofday(&tv, 0); double now = tv.tv_sec + tv.tv_usec / 1e6;
    if (prev) {
      printf("%.3f", now);
      for (natural_t i = 0; i < n; i++) {
        unsigned *c = (unsigned *)&a[i * CPU_STATE_MAX], *p = (unsigned *)&prev[i * CPU_STATE_MAX];
        double busy = (c[CPU_STATE_USER] - p[CPU_STATE_USER]) + (c[CPU_STATE_SYSTEM] - p[CPU_STATE_SYSTEM]) + (c[CPU_STATE_NICE] - p[CPU_STATE_NICE]);
        double tot = busy + (c[CPU_STATE_IDLE] - p[CPU_STATE_IDLE]);
        printf(" %.3f", tot > 0 ? busy / tot : 0);
      }
      printf("\n"); fflush(stdout);
      vm_deallocate(mach_task_self(), (vm_address_t)prev, pcnt * sizeof(integer_t));
    }
    prev = a; pcnt = cnt;
    if (now - start > secs) break;
    usleep(ms * 1000);
  }
  return 0;
}
