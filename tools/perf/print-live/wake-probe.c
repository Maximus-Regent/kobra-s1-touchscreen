#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <time.h>

enum { MAX_SAMPLES = 30000 };
static uint32_t overshoot[MAX_SAMPLES];
static volatile sig_atomic_t stopping;

static void stop(int signal_number)
{
    (void)signal_number;
    stopping = 1;
}

static int64_t ns(struct timespec value)
{
    return (int64_t)value.tv_sec * 1000000000 + value.tv_nsec;
}

static int order(const void *left, const void *right)
{
    uint32_t a = *(const uint32_t *)left, b = *(const uint32_t *)right;
    return (a > b) - (a < b);
}

int main(int argc, char **argv)
{
    int priority = argc > 1 ? atoi(argv[1]) : -5;
    int period_us = argc > 2 ? atoi(argv[2]) : 2000;
    int calibration = argc > 3;
    if (period_us < 2000 || period_us > 6000)
        return 5;
    if (setpriority(PRIO_PROCESS, 0, priority) != 0) {
        perror("wake probe setpriority");
        return 1;
    }
    struct sigaction action = {.sa_handler = stop};
    sigemptyset(&action.sa_mask);
    sigaction(SIGTERM, &action, NULL);
    sigaction(SIGINT, &action, NULL);
    struct timespec start_cpu, start, now, end_cpu;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &start_cpu);
    clock_gettime(CLOCK_MONOTONIC, &start);
    now = start;
    size_t count = 0;
    int64_t limit = calibration ? 2000000000LL : 120000000000LL;
    while (!stopping && count < MAX_SAMPLES && ns(now) - ns(start) < limit) {
        struct timespec deadline = now;
        deadline.tv_nsec += period_us * 1000;
        if (deadline.tv_nsec >= 1000000000) {
            deadline.tv_nsec -= 1000000000;
            deadline.tv_sec++;
        }
        int error = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &deadline, NULL);
        if (error == EINTR && stopping)
            break;
        if (error != 0)
            return 2;
        clock_gettime(CLOCK_MONOTONIC, &now);
        int64_t delay = ns(now) - ns(deadline);
        overshoot[count++] = delay > UINT32_MAX ? UINT32_MAX : delay > 0 ? (uint32_t)delay : 0;
    }
    clock_gettime(CLOCK_MONOTONIC, &now);
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &end_cpu);
    if (count == 0)
        return 3;
    qsort(overshoot, count, sizeof(*overshoot), order);
    size_t p99 = (99 * count + 99) / 100 - 1;
    double cpu = 100.0 * (ns(end_cpu) - ns(start_cpu)) / (ns(now) - ns(start));
    printf("{\"samples\":%zu,\"nice\":%d,\"period_us\":%d,\"cpu_percent\":%.3f,\"p50_ms\":%.4f,\"p99_ms\":%.4f,\"max_ms\":%.4f}\n",
           count, priority, period_us, cpu, overshoot[(count - 1) / 2] / 1e6, overshoot[p99] / 1e6,
           overshoot[count - 1] / 1e6);
    return calibration && cpu >= .5 ? 4 : 0;
}
