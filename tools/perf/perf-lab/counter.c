/* Gate user-space instruction collection around a single interaction. */
#include <valgrind/callgrind.h>

void perf_lab_start(void)
{
    CALLGRIND_START_INSTRUMENTATION;
}

void perf_lab_stop(void)
{
    CALLGRIND_DUMP_STATS_AT("interaction");
    CALLGRIND_STOP_INSTRUMENTATION;
}
