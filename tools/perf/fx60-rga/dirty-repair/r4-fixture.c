/* In-process DRM transport for the host replay. It has no device access. */
#define _GNU_SOURCE
#include <errno.h>
#include <poll.h>
#include <stdint.h>
#include <time.h>
#include <unistd.h>

static const uint64_t second = 1000000000;

static uint64_t now_ns(void)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (uint64_t)now.tv_sec * second + now.tv_nsec;
}

int fx_test_drm(int fd, int stop, uint64_t period, uint32_t *shown, uint32_t *first_extra)
{
    struct pollfd fds[] = {{fd, POLLIN, 0}, {stop, POLLIN, 0}};
    uint32_t fb;
    for (;;) {
        int status = poll(fds, 2, -1);
        if (status < 0 && errno == EINTR)
            continue;
        if (status < 0 || fds[1].revents)
            return 0;
        if (read(fd, &fb, sizeof(fb)) != sizeof(fb) || fb == __atomic_load_n(shown, __ATOMIC_ACQUIRE))
            return -1;
        unsigned extra = __atomic_exchange_n(first_extra, 0, __ATOMIC_ACQ_REL);
        uint64_t sequence = now_ns() / period + 1 + extra;
        uint64_t due = sequence * period;
        struct timespec tick = {due / second, due % second};
        while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &tick, NULL) == EINTR)
            ;
        __atomic_store_n(shown, fb, __ATOMIC_RELEASE);
        uint32_t event[] = {2, 32, 0, 0, due / second, due % second / 1000, sequence, 42};
        if (write(fd, event, sizeof(event)) != sizeof(event))
            return -1;
    }
}

void fx_test_hold_gil(uint64_t *times)
{
    struct timespec delay = {0, 20000000};
    times[0] = now_ns();
    while (nanosleep(&delay, &delay) < 0 && errno == EINTR)
        ;
    times[1] = now_ns();
}
