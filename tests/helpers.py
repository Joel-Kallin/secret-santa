"""Shared set-up for the rule tests: a small bank and shortcuts to reach a game position."""

from __future__ import annotations

import random

from game import duel, host_actions, rules

BANKS = {
    "tasks": [
        {"id": "dance_off", "title": "Dance-off", "text": "Any dance you like."},
        {"id": "song", "title": "Song", "text": "Sing anything you want."},
        {"id": "catwalk", "title": "Catwalk", "text": "Walk the room as a model."},
        {"id": "animal", "title": "Animal", "text": "Act out this animal: {animal}.", "needs_animal": True},
    ],
    "animals": ["penguin", "giraffe", "crab"],
    "trivia": [
        {"id": "q1", "question": "Colour of Rudolph's nose?", "answer": "Red", "wrong": ["Blue", "Gold", "Pink"]},
        {"id": "q2", "question": "Candles in an advent candlestick?", "answer": "4", "wrong": ["3", "5", "7"]},
        {"id": "q3", "question": "Colour of the Grinch?", "answer": "Green", "wrong": ["Red", "Grey", "Blue"]},
    ],
    "fifty_fifty": [
        {"id": "height", "wins": "The taller one wins", "opposite": "The shorter one wins"},
        {"id": "hair", "wins": "The one with the longest hair wins", "opposite": "The one with the shortest hair wins"},
        {"id": "age", "wins": "The older one wins", "opposite": "The younger one wins"},
    ],
    "guesstimates": [
        {"id": "e4", "question": "How long is the E4?", "unit": "km", "answer": 1590},
        {"id": "piano", "question": "How many keys has a piano?", "unit": "keys", "answer": 88},
        {"id": "everest", "question": "How high is Mount Everest?", "unit": "metres", "answer": 8849},
    ],
}

NAMES = ["Ada", "Bo", "Cy", "Di", "Ed", "Fay", "Gus", "Hal"]


class TurnsInArrivalOrder(random.Random):
    """A game whose shuffle changes nothing, so a test can say who is up without a seed."""

    def shuffle(self, x):
        pass


def lobby(player_count: int):
    state, ids = rules.new_game(), []
    for name in NAMES[:player_count]:
        state, player_id = rules.join(state, name, f"selfie-{name}.jpg")
        ids.append(player_id)
    return state, ids


def started(player_count: int):
    state, ids = lobby(player_count)
    return rules.start(state, TurnsInArrivalOrder()), ids


def unwrap(state, player_id):
    return rules.unwrap_gift(state, player_id, f"gift-by-{player_id}.jpg")


def all_unwrapped(player_count: int):
    state, ids = started(player_count)
    for player_id in ids:
        state = unwrap(state, player_id)
    return state, ids


def start_steal(state, stealer_id, gift_number, *, kind=duel.QUIZ, seed=1, now=0.0):
    """Starts the steal and enters the defender's pick. `kind` is a category, or QUIZ for a maths duel."""
    state = rules.start_steal(state, stealer_id, gift_number, random.Random(seed), now)
    category = duel.MATHS if kind == duel.QUIZ else kind
    return duel.choose_category(state, category, BANKS, random.Random(seed))


def begin(state):
    return duel.begin_duel(state, BANKS, now=state["steal"]["takeover_ends_at"])


def decide_steal(state, winner_id):
    return rules.resolve_steal(host_actions.declare_duel_winner(state, winner_id))


def holders(state):
    return {gift["number"]: gift["holder"] for gift in state["gifts"].values()}


def assert_line_is_consistent(state):
    """The line holds exactly the players without a gift, each once, and every gift has one holder."""
    without_a_gift = [p["id"] for p in state["players"].values() if p["gift"] is None]
    assert sorted(state["line"]) == sorted(without_a_gift)
    assert len({gift["holder"] for gift in state["gifts"].values()}) == len(state["gifts"])
    for gift in state["gifts"].values():
        assert state["players"][gift["holder"]]["gift"] == gift["number"]
