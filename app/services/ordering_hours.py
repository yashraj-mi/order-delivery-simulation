"""When orders may be created. Uses real clock time in TIMEZONE."""
from datetime import datetime

from config.constants import END_TIME, START_TIME, TIMEZONE


def now_local():
    return datetime.now(TIMEZONE)


def is_open(now=None):
    now = now or now_local()
    return START_TIME <= now.time() < END_TIME
