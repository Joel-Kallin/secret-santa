"""What players and the big screen may see of the state. The host sees all of it.

Pure. This is the one place that enforces the secrecy rules:
- the category and task of a duel stay hidden until the duel starts;
- the answer of a round stays hidden until the host has said who took it;
- the guesses of a guesstimate round are sent with its answer, and the pages hold the result back
  until the big screen's count-up is over;
The banks and the tokens are not part of the state, so they cannot leak from here.
"""

from __future__ import annotations

import copy
from typing import Any

from game import duel, rules

State = dict[str, Any]


def host_view(state: State) -> State:
    return copy.deepcopy(state)


def public_view(state: State) -> dict[str, Any]:
    in_arrival_order = sorted(state["players"].values(), key=lambda player: player["number"])
    return {
        "phase": state["phase"],
        "turn": rules.who_is_up(state),
        "line": list(state["line"]),
        "players": copy.deepcopy(in_arrival_order),
        "gifts": copy.deepcopy(sorted(state["gifts"].values(), key=lambda gift: gift["number"])),
        "steal": _public_steal(state["steal"]),
        "last_steal": copy.deepcopy(state["last_steal"]),
    }


def player_view(state: State, player_id: str) -> dict[str, Any]:
    """The public view plus which player this phone is."""
    view = public_view(state)
    view["you"] = {"id": player_id}
    return view


def _public_steal(steal: dict[str, Any] | None) -> dict[str, Any] | None:
    if steal is None:
        return None
    return {
        "id": steal["id"],
        "stealer": steal["stealer"],
        "owner": steal["owner"],
        "gift": steal["gift"],
        "animation": steal["animation"],
        "takeover_ends_at": steal["takeover_ends_at"],
        "category_chosen": duel.category_is_chosen(steal),
        "duel": _public_duel(steal["duel"]) if duel.duel_has_started(steal) else None,
    }


def _public_duel(full: dict[str, Any]) -> dict[str, Any]:
    shown = {"kind": full["kind"], "status": full["status"], "winner": full["winner"]}
    if full["kind"] == duel.STAGE:
        return shown | {"task": dict(full["task"])}
    return shown | {
        "subject": full.get("subject"),
        "score": dict(full["score"]),
        "rounds_played": full["rounds_played"],
        "round": _public_round(full["round"]) if full["round"] else None,
        "closed_rounds": [_public_round(closed) for closed in full["closed_rounds"]],
    }


def _public_round(full: dict[str, Any]) -> dict[str, Any]:
    round_is_closed = not full["is_open"]
    return {
        "number": full["number"],
        "question": full["question"],
        "unit": full["unit"],
        "winner": full["winner"],
        "is_open": full["is_open"],
        "answer": full["answer"] if round_is_closed else None,
        "guesses": full.get("guesses"),
        "guesses_were_equally_close": full.get("guesses_were_equally_close", False),
        "count_up": full.get("count_up"),
    }
