// Diagnostic ffmpeg wrapper: runs the real ffmpeg, then appends one line with wall start/end and rusage to $FFWRAP_LOG.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/time.h>
#include <sys/resource.h>
#include <sys/wait.h>
int main(int argc, char **argv) {
  const char *real = getenv("FFWRAP_REAL"); if (!real) real = "/opt/homebrew/bin/ffmpeg";
  struct timeval t0, t1; gettimeofday(&t0, 0);
  pid_t p = fork();
  if (p == 0) { argv[0] = (char *)real; execv(real, argv); _exit(127); }
  int st = 0; struct rusage ru; wait4(p, &st, 0, &ru); gettimeofday(&t1, 0);
  const char *log = getenv("FFWRAP_LOG");
  if (log) {
    char buf[1024]; int n = snprintf(buf, sizeof buf, "%.6f %.6f %.3f %.3f %ld %d %s\n", t0.tv_sec + t0.tv_usec / 1e6, t1.tv_sec + t1.tv_usec / 1e6,
      ru.ru_utime.tv_sec + ru.ru_utime.tv_usec / 1e6, ru.ru_stime.tv_sec + ru.ru_stime.tv_usec / 1e6, ru.ru_maxrss, WEXITSTATUS(st), argv[argc - 1]);
    int fd = open(log, O_WRONLY | O_APPEND | O_CREAT, 0644); if (fd >= 0) { write(fd, buf, n); close(fd); }
  }
  return WIFEXITED(st) ? WEXITSTATUS(st) : 1;
}
