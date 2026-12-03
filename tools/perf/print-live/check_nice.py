"""Check the dynamic policy without changing the host process priority."""
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / 'nice-app'))
from ui_priority import BOOST_BUDGET, UiPriority, Foreground


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class Target:
    def __init__(self, clock):
        self.clock = clock
        self.changes = []

    def set_nice(self, nice):
        self.changes.append((self.clock(), nice))


def status(state, stale=False):
    return {'online': True, 'stale': stale, 'print_stats': {'state': state},
            'mmu_machine': {'unit_0': {'dryer_status': 'start'}}}


def control():
    clock = Clock()
    target = Target(clock)
    policy = UiPriority(boost=True, clock=clock, watchdog=False)
    policy.attach(target)
    assert policy.level == 10
    return clock, target, policy


def modes_and_tail():
    clock, target, policy = control()
    for mode in ('standby', 'complete', 'cancelled', 'error'):
        policy.state(status(mode))
        assert policy.level == 0
        policy.state(status('printing'))
        assert policy.level == 10
    policy.state(status('paused'))
    policy.interaction()
    assert policy.level == 0
    clock.now = .44
    policy.extend()
    clock.now = .55
    policy.service()
    assert policy.level == 0
    clock.now = 1.02
    policy.service()
    assert policy.level == 10
    policy.extend()
    assert policy.level == 10, 'an unrelated frame restarted the boost'
    policy.interaction()
    policy.state(status('paused', stale=True))
    assert policy.level == 10
    policy.interaction()
    assert policy.level == 10, 'stale status admitted a boost'
    policy.state(status('idle-unknown'))
    assert policy.level == 10
    policy.close()


def duty():
    clock, target, policy = control()
    policy.state(status('printing'))
    for sample in range(4501):
        clock.now = sample / 100
        policy.interaction()
        policy.extend()
        policy.service()
    policy.close()
    starts = [at for at, level in target.changes if level == 0]
    ends = [at for at, level in target.changes[1:] if level == 10]
    intervals = list(zip(starts, ends, strict=True))
    peak = 0.0
    for stop in [edge for pair in intervals for edge in (*pair, pair[0] + 10, pair[1] + 10)]:
        used = sum(max(0, min(stop, end) - max(stop - 10, begin)) for begin, end in intervals)
        peak = max(peak, used)
    assert BOOST_BUDGET - .05 <= peak <= 2.0, peak
    assert any(start > 30 for start in starts), 'rolling budget stalled after the first window'
    print(f'Constant activity used at most {peak:.3f} s of each 10 s window')


def tids():
    py = [SimpleNamespace(native_id=101), SimpleNamespace(native_id=104)]
    with (patch('ui_priority.threading.main_thread', return_value=py[0]),
          patch('ui_priority.threading.enumerate', return_value=py),
          patch.object(Foreground, 'snapshot', return_value={101, 102, 103, 104}),
          patch('ui_priority._identity', side_effect=lambda tid: str(tid)),
          patch('ui_priority.os.setpriority') as setter):
        foreground = Foreground({101, 102})
        foreground.set_nice(0)
        assert {call.args for call in setter.call_args_list} == {(os.PRIO_PROCESS, 101, 0), (os.PRIO_PROCESS, 103, 0)}
        with patch('ui_priority._identity', side_effect=lambda tid: str(tid) if tid == 101 else 'reused'):
            setter.reset_mock()
            foreground.set_nice(10)
            setter.assert_called_once_with(os.PRIO_PROCESS, 101, 10)


def independent_expiry_and_kill_switch():
    target = Target(time.monotonic)
    policy = UiPriority(boost=True)
    policy.attach(target)
    try:
        policy.state(status('printing'))
        policy.interaction()
        time.sleep(.63)
        assert policy.level == 10
        promoted, lowered = target.changes[-2:]
        assert promoted[1] == 0 and lowered[1] == 10 and lowered[0] - promoted[0] <= .6, target.changes
    finally:
        policy.close()
    for env in ({}, {'KOBRA_DYNAMIC_NICE': '0'}):
        with patch.dict(os.environ, env, clear=True):
            policy = UiPriority()
            policy.attach(Target(time.monotonic))
            assert not policy.boost_enabled
            policy.state(status('standby'))
            assert policy.level == 0
            policy.state(status('printing'))
            policy.interaction()
            assert policy.level == 10 and policy.thread is None
            policy.close()
    with patch.dict(os.environ, {'KOBRA_DYNAMIC_NICE': '1'}):
        assert UiPriority().boost_enabled


def promotion_failure():
    clock = Clock()

    class Failure(Target):
        def set_nice(self, nice):
            super().set_nice(nice)
            if nice == 0:
                raise PermissionError('test partial promotion failure')

    policy = UiPriority(boost=True, clock=clock, watchdog=False)
    target = Failure(clock)
    policy.attach(target)
    policy.state(status('printing'))
    with patch('ui_priority.LOG.exception') as warning:
        policy.interaction()
        warning.assert_called_once()
    assert not policy.enabled and policy.started is None and policy.level == 10
    assert [nice for _, nice in target.changes] == [10, 0, 10]


if __name__ == '__main__':
    modes_and_tail()
    duty()
    tids()
    independent_expiry_and_kill_switch()
    promotion_failure()
    print('States, tail, task identities, watchdog, duty cap, kill switch and rollback passed')
