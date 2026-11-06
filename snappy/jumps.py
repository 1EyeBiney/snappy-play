"""Jump lengths, in seconds."""

# Fixed jumps, by the modifier held with Left or Right.
FIXED = {"": 5, "shift": 1, "ctrl": 30, "alt": 300}

# The lengths the adjustable jump (Ctrl+Shift+Left/Right) steps through.
STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800]
DEFAULT_ADJUSTABLE = 10


class AdjustableJump:
    def __init__(self, steps=STEPS, start=DEFAULT_ADJUSTABLE):
        self.steps = sorted(steps)
        self.index = self.steps.index(start) if start in self.steps else 0

    @property
    def seconds(self):
        return self.steps[self.index]

    def step(self, direction):
        """Move to the next longer (+1) or shorter (-1) length, stopping at the ends."""
        self.index = max(0, min(len(self.steps) - 1, self.index + direction))
        return self.seconds
