"""Use the stockload app's read-only idle checks for both screen operations."""
from stockload_idle import preflight as stockload_preflight

IDLE_STATES = ('standby', 'complete', 'cancelled', 'error')


def preflight(_restoring=None):
    return stockload_preflight(states=IDLE_STATES)

