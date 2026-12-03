/* Diagnostic shim. Called by LVGL before the cffi input callback. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <time.h>

#ifdef HOTPATH_ARM
typedef int PyGILState_STATE;
extern PyGILState_STATE PyGILState_Ensure(void);
extern void PyGILState_Release(PyGILState_STATE);
/* The printer's uClibc exports the ARM 32-bit time ABI. */
struct panel_timespec { long tv_sec, tv_nsec; };
extern int panel_clock_gettime(int clock_id, struct panel_timespec *now) __asm__("clock_gettime");
#else
#include <Python.h>
#endif

typedef void (*input_callback)(void *, void *);

static input_callback read_input;
static uint64_t waits[8192];
static uint64_t starts[8192];
static unsigned count;

static uint64_t monotonic_ns(void)
{
#ifdef HOTPATH_ARM
    struct panel_timespec now;
    panel_clock_gettime(CLOCK_MONOTONIC, &now);
#else
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
#endif
    return (uint64_t)now.tv_sec * 1000000000 + now.tv_nsec;
}

void probe_setup(uintptr_t callback)
{
    read_input = (input_callback)callback;
}

void probe_read(void *device, void *data)
{
    uint64_t start = monotonic_ns();
    PyGILState_STATE state = PyGILState_Ensure();
    uint64_t elapsed = monotonic_ns() - start;
    if (count < sizeof(waits) / sizeof(waits[0])) {
        starts[count] = start;
        waits[count++] = elapsed;
    }
    read_input(device, data);
    PyGILState_Release(state);
}

unsigned probe_count(void)
{
    return count;
}

uint64_t probe_wait(unsigned index)
{
    return waits[index];
}

uint64_t probe_start(unsigned index)
{
    return starts[index];
}
