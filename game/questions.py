"""What a round asks, per category. The host reads it out and judges the answers in the room.

Every question is {"question", "unit", "answer"}. A 50/50 statement has no answer:
the two players compare themselves and the host sees who it is.
"""

from __future__ import annotations

import random
from typing import Any

from game import duel, tasks

State = dict[str, Any]
Question = dict[str, Any]


def draw_question(state: State, category: str, banks: tasks.Banks, rng: random.Random) -> Question:
    """Changes the state in place: the drawn question is not asked again until its bank has run out."""
    draw_for = {
        duel.MATHS: _maths_question,
        duel.TRIVIA: _trivia_question,
        duel.FIFTY_FIFTY: _fifty_fifty_statement,
        duel.GUESSTIMATE: _guesstimate_question,
    }[category]
    return draw_for(state, banks, rng)


def _maths_question(state: State, banks: tasks.Banks, rng: random.Random) -> Question:
    a, b, c = rng.randint(3, 12), rng.randint(3, 12), rng.randint(1, 20)
    return {"question": f"{a} × {b} + {c}", "unit": None, "answer": str(a * b + c)}


def _trivia_question(state: State, banks: tasks.Banks, rng: random.Random) -> Question:
    drawn = _draw_unused(state, "used_trivia_ids", banks["trivia"], rng)
    return {"question": drawn["question"], "unit": None, "answer": drawn["answer"]}


def _fifty_fifty_statement(state: State, banks: tasks.Banks, rng: random.Random) -> Question:
    """Every trait comes with its opposite and one of the two is drawn, so neither player is favoured."""
    trait = _draw_unused(state, "used_trait_ids", banks["fifty_fifty"], rng)
    statement = rng.choice([trait["wins"], trait["opposite"]])
    return {"question": statement, "unit": None, "answer": None}


def _guesstimate_question(state: State, banks: tasks.Banks, rng: random.Random) -> Question:
    drawn = _draw_unused(state, "used_guesstimate_ids", banks["guesstimates"], rng)
    return {"question": drawn["question"], "unit": drawn["unit"], "answer": drawn["answer"]}


def _draw_unused(state: State, used_key: str, bank: list[dict[str, Any]], rng: random.Random) -> dict[str, Any]:
    used = state.setdefault(used_key, [])
    drawn = rng.choice(tasks.not_yet_used(bank, used, key=lambda item: item["id"]))
    tasks.remember_used(used, drawn["id"], len(bank))
    return drawn
