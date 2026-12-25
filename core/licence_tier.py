"""The licence tier of this session ("standard" or "academic"), set by the licence screen after the licence is verified.

Academic licences are for teaching and non-commercial research: reports and saved models say so.
"""

ACADEMIC = "academic"
STANDARD = "standard"
NOTICE = "Academic licence - not for commercial use"

_tier = STANDARD


def set_tier(tier):
    global _tier
    _tier = ACADEMIC if str(tier or "").lower() == ACADEMIC else STANDARD


def get_tier():
    return _tier


def is_academic():
    return _tier == ACADEMIC
