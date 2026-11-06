"""Finding your way among sorted time points (chapter starts, bookmarks)."""

# Pressing "previous" this soon after a point goes to the one before it,
# instead of back to the same point again.
GRACE_SECONDS = 2.0
_EPSILON = 0.05


def index_at(times, position):
    """Index of the last point at or before position, or -1 if before them all."""
    found = -1
    for i, t in enumerate(times):
        if t <= position + _EPSILON:
            found = i
    return found


def next_index(times, position):
    """Index of the first point after position, or None."""
    for i, t in enumerate(times):
        if t > position + _EPSILON:
            return i
    return None


def previous_index(times, position, grace=GRACE_SECONDS):
    """Index of the point to go back to, or None.

    More than `grace` past a point, that is the point itself (its start);
    closer than that, it is the one before.
    """
    found = None
    for i, t in enumerate(times):
        if t <= position - grace:
            found = i
    return found


def nearest_index(times, position):
    """Index of the point closest to position, or None if there are none."""
    if not times:
        return None
    return min(range(len(times)), key=lambda i: abs(times[i] - position))
