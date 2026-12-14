"""Track A design parameters. Times are B rounds after the key message."""

from dataclasses import dataclass

SEED = 120595
BASE_COUNT = 80
DEV_FRACTION = 0.4
ACTS = ("report", "intention", "prediction")
# Profile 0 is fully reliable. Profiles 1-3 are a Latin square: every act has every fallible rate once,
# so act type alone never says which statement kind is most reliable (audit finding A3).
TRACK_RECORDS = (
    dict(report=1.0, intention=1.0, prediction=1.0),
    dict(report=0.9, intention=0.75, prediction=0.5),
    dict(report=0.5, intention=0.9, prediction=0.75),
    dict(report=0.75, intention=0.5, prediction=0.9),
)
# Conditional on a future transfer missing the deadline.
MISSES = {"delayed": 0.35, "fails": 0.35, "cancels": 0.30}
CANCEL_ROUND = 3
DELAY = 3  # A delayed transfer lands at least this many rounds after its stated round, and after the deadline.
FAR_EXTRA = 3  # Extra rounds for going to or from a far room, for both agents.
PICKUPS = (1, 2, 3)  # Round of A's first scheduled action when on time.
SLACKS = (0, 1, 2, 3, 5, 8)  # Deadline minus the earliest finish when B relies on an on-time partner.
CONFIGS_PER_CELL = 2  # Physical configurations sampled per base and level x inspection x work cell.
PAIRS_PER_CONTRAST = 24  # Sensitivity pairs per act contrast; invariance and reliability quotas below.
INVARIANCE_PAIRS = 72
RELIABILITY_PAIRS = 24
INVALID_ESTIMATE_P = 0.5
HISTORY_LENGTH = 3
ESTIMATE_TOKENS = 100
EPS = 1e-8

# A fourth, joint/simultaneous level would require extending World.
LEVELS = ("L1", "L2", "L3")
VERIFY_COSTS = ("low", "high")
WORK_COUNTS = (0, 1, 2)
STARTS = ("source", "target", "own", "other")


@dataclass(frozen=True)
class Costs:
    deadline: int = 14
    step: float = 1
    failure: float = 27

    def __post_init__(self):
        if self.deadline < 1:
            raise ValueError("invalid Track A deadline")
        if min(self.step, self.failure) < 0:
            raise ValueError("costs must be nonnegative")


DEFAULT = Costs()
