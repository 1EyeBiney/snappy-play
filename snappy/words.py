"""Turning numbers into short spoken phrases."""


def _unit(count, name):
    return f"{count} {name}" if count == 1 else f"{count} {name}s"


def spoken_time(seconds):
    """Say a time in whole seconds, e.g. 65.9 -> "1 minute 5 seconds"."""
    # The small allowance stops a position a hair short of a whole second
    # (49.98 after jumping to 50) being read as the second before.
    total = max(0, int(seconds + 0.05))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    parts = []
    if hours:
        parts.append(_unit(hours, "hour"))
    if minutes:
        parts.append(_unit(minutes, "minute"))
    if secs or not parts:
        parts.append(_unit(secs, "second"))
    return " ".join(parts)


def spoken_jump(seconds):
    """Say a jump length briefly: 5 -> "5", 60 -> "1 minute", 90 -> "1 minute 30"."""
    total = abs(int(seconds))
    minutes, secs = divmod(total, 60)
    if not minutes:
        return str(secs)
    if not secs:
        return _unit(minutes, "minute")
    return f"{_unit(minutes, 'minute')} {secs}"


def spoken_speed(speed):
    """Say a playback speed, e.g. 1.0 -> "normal speed", 1.25 -> "1.25 times"."""
    if abs(speed - 1.0) < 0.001:
        return "normal speed"
    return f"{speed:.2f}".rstrip("0").rstrip(".") + " times"


def clock_time(seconds):
    """Show a time compactly: 65.9 -> "1:05", 3725 -> "1:02:05"."""
    total = max(0, int(seconds + 0.05))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
