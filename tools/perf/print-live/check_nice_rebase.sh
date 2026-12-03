#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
base=../../integ/sprint-stack/L8-kms-idle-noflash-memgate-scaler
patch_file=$PWD/PATCH-NICE-REBASE.diff
work=$(mktemp -d /tmp/print-live-nice-rebase.XXXXXX)
trap 'rm -r -- "$work"' EXIT

(cd "$base/app" && sha256sum -c --status ../SHA256SUMS)
patch -d "$base/app" -p1 -R --dry-run --fuzz=0 < ../files-fast/PATCH-SCALER-DELTA.diff
diff_file() {
    local original=$1 revised=$2 from=$3 to=$4
    diff -u --label "$from" "$original" --label "$to" "$revised" || [[ $? = 1 ]]
}
{
    for file in main.py moon.py kobra-ui.sh; do
        diff_file "$base/app/$file" "nice-rebase/$file" "a/$file" "b/$file"
    done
    diff_file /dev/null nice-rebase/ui_priority.py /dev/null b/ui_priority.py
} > "$patch_file"

mkdir "$work/stage" "$work/unpacked"
cp -a "$base/app" "$work/stage/app"
mkdir "$work/stage/tools"
cp ../../{fakemoon,fakemoon_ws}.py live_fixture.py nice_host_display.py "$work/stage/tools/"
cp check_nice_rebase.py "$work/stage/"
patch -d "$work/stage/app" -p1 --fuzz=0 < "$patch_file"
for file in main.py moon.py kobra-ui.sh ui_priority.py; do
    cmp "$work/stage/app/$file" "nice-rebase/$file"
done
patch -d "$work/stage/app" -p1 --fuzz=0 --dry-run < ../moonclient/PATCH-MMU-DELTA.diff
sh -n "$work/stage/app/kobra-ui.sh"

gcc -O2 -shared -fPIC -Wall -Wextra -Werror -pthread -x c -o "$work/stage/native-tids.so" - <<'C'
#define _GNU_SOURCE
#include <pthread.h>
#include <semaphore.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>

struct task { int nice, tid; sem_t ready; };

static void *entry(void *data)
{
    struct task *task = data;
    task->tid = setpriority(PRIO_PROCESS, 0, task->nice) ? -1 : (int)syscall(SYS_gettid);
    sem_post(&task->ready);
    for (;;) pause();
    return NULL;
}

int start_task(int nice)
{
    pthread_t thread;
    struct task task = {.nice = nice};
    if (sem_init(&task.ready, 0, 0) != 0) return -1;
    if (pthread_create(&thread, NULL, entry, &task) != 0) {
        sem_destroy(&task.ready);
        return -1;
    }
    pthread_detach(thread);
    if (sem_wait(&task.ready) != 0) return -1;
    sem_destroy(&task.ready);
    return task.tid;
}
C
tar -C "$work/stage" -czf "$work/nice-rebase-host.tgz" .
tar -C "$work/unpacked" -xzf "$work/nice-rebase-host.tgz"
sha256sum "$patch_file"
printf 'Extracted archive SHA-256 %s\n' "$(sha256sum "$work/nice-rebase-host.tgz" | cut -d' ' -f1)"
PRINT_LIVE_HOST_ICONS=$(realpath ../../design/assets/src-fonts/MaterialIcons-Regular.ttf)
sudo -n env PRINT_LIVE_HOST_ICONS="$PRINT_LIVE_HOST_ICONS" \
    /home/z/venv-design/bin/python -I -B "$work/unpacked/check_nice_rebase.py"
