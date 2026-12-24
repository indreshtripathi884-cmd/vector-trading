"""Skills 1-33 + 39 - executable logic stubs with real conditions"""
import json, pathlib
from typing import Dict, Any

SKILL_DEFS = json.loads(pathlib.Path(__file__).parent.joinpath("../skills.def.json").read_text())

def list_skills():
    return SKILL_DEFS

def get_skill(skill_id: int):
    if str(skill_id) not in SKILL_DEFS:
        raise ValueError(f"Skill {skill_id} not defined - provide original definition")
    return SKILL_DEFS[str(skill_id)]
