"""One authorized cold stock boot. Reads state and writes only .skip-once."""
# The stock-benchmark helpers and reboot guard are concatenated by stock-source.py.

def idle_without_job():
    return {'readiness': preflight(states=IDLE_STATES, minimum_kib=60 * 1024), 'mem_kib': available()}


def boot_once():
    owner = read(LOCK / 'owner')
    if not re.fullmatch(r'stockload \d+', owner):
        raise RuntimeError('Stockload lock ownership was not confirmed')
    marker = APP / '.skip-once'
    created = False
    attempted = False
    try:
        output(boot_id=read(PROC / 'sys/kernel/random/boot_id'), preflight=idle_without_job())
        with marker.open('x'):
            pass
        created = True
        subprocess.run(['sync'], check=True)
        output(final_preflight=idle_without_job(), reboot='issuing once')
        attempted = True
        subprocess.run(['reboot'], check=True)
    finally:
        # Once reboot was invoked, the host checks boot identity and never retries it.
        if not attempted:
            if created:
                marker.unlink(missing_ok=True)
            if read(LOCK / 'owner') == owner:
                shutil.rmtree(LOCK)


boot_once()
