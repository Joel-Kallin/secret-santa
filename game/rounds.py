"""The best-of-three duels: maths, trivia, 50/50 and guesstimate.

They are played in the room, not on the phones. The host opens a question, the
two players answer out loud, and the host says who took the round. Only then
does the answer become public.

A guesstimate round is judged on numbers instead: the host types in both guesses,
the big screen counts up from zero to the answer, and the closest guess takes the round.
A tie goes to the defender: equally close guesses, and a duel that ends level.
"""

from __future__ import annotations

import copy
import math
import random
from typing import Any

from game import duel, questions
from game.errors import require

State = dict[str, Any]
Steal = dict[str, Any]

ROUNDS_IN_A_DUEL = 3
ROUNDS_TO_WIN = 2

# The big screen's count-up for a guesstimate round. No result is shown and no gift moves before it is over.
COUNT_UP_SECONDS = 8.0
CLOSEST_GUESS_SHOWN_SECONDS = 4.0


# --- named conditions -------------------------------------------------------


def a_round_is_open(steal: Steal) -> bool:
    current = steal["duel"]["round"]
    return current is not None and current["is_open"]


def a_player_has_won_enough_rounds(steal: Steal) -> bool:
    return any(points >= ROUNDS_TO_WIN for points in steal["duel"]["score"].values())


def all_rounds_are_played(steal: Steal) -> bool:
    return steal["duel"]["rounds_played"] >= ROUNDS_IN_A_DUEL


def count_up_is_running(steal: Steal, now: float) -> bool:
    current = steal["duel"].get("round")
    has_a_count_up = current is not None and current.get("count_up") is not None
    return has_a_count_up and now < current["count_up"]["ends_at"]


def is_a_guess(value: Any) -> bool:
    is_a_number = isinstance(value, (int, float)) and not isinstance(value, bool)
    return is_a_number and math.isfinite(value) and value >= 0


def _running_round_duel(state: State) -> Steal:
    steal = duel.running_steal(state)
    require(steal["duel"]["kind"] in duel.ROUND_KINDS, "This duel is not played in rounds.")
    require(duel.duel_is_running(steal), "The duel is not running.")
    return steal


# --- moves ------------------------------------------------------------------


def open_round(state: State, banks: dict[str, Any], rng: random.Random) -> State:
    """The question is drawn here, so it cannot leak before its round starts."""
    steal = _running_round_duel(state)
    require(not a_round_is_open(steal), "Say who took this round first.")
    new = copy.deepcopy(state)
    played = new["steal"]["duel"]
    asked = questions.draw_question(new, duel.category_of(played), banks, rng)
    round_before = played["round"]
    if round_before is not None:
        played["closed_rounds"].append(round_before)  # kept so the screens can still show its answer
    played["round"] = {"number": played["rounds_played"] + 1, "winner": None, "is_open": True, **asked}
    return new


def award_round(state: State, winner_id: str | None) -> State:
    """The host's call. Nobody takes the round when neither player got it, or when they are equal."""
    steal = _running_round_duel(state)
    require(a_round_is_open(steal), "No round is open.")
    nobody_took_the_round = winner_id is None
    require(
        nobody_took_the_round or duel.is_duelist(steal, winner_id),
        "The round goes to one of the two duelists, or to nobody.",
    )
    new = copy.deepcopy(state)
    _close_round(new["steal"], winner_id)
    return new


def award_closest_guess(state: State, guesses: dict[str, float], now: float) -> State:
    """A guesstimate round: the host types in both guesses. Equally close guesses give the round to the defender."""
    steal = _running_round_duel(state)
    require(steal["duel"]["kind"] == duel.GUESSTIMATE, "Only a guesstimate round is decided by guesses.")
    require(a_round_is_open(steal), "No round is open.")
    stealer, owner = steal["stealer"], steal["owner"]
    both_duelists_guessed = isinstance(guesses, dict) and set(guesses) == {stealer, owner}
    require(both_duelists_guessed, "Enter one guess for each of the two duelists.")
    require(all(is_a_guess(guess) for guess in guesses.values()), "A guess is a number, zero or higher.")

    answer = steal["duel"]["round"]["answer"]
    stealer_is_off_by = abs(guesses[stealer] - answer)
    owner_is_off_by = abs(guesses[owner] - answer)
    stealer_is_strictly_closer = stealer_is_off_by < owner_is_off_by
    closest = stealer if stealer_is_strictly_closer else owner  # a tie goes to the defender

    new = copy.deepcopy(state)
    _close_round(new["steal"], closest)
    judged = new["steal"]["duel"]["round"]
    judged["guesses"] = dict(guesses)
    judged["guesses_were_equally_close"] = stealer_is_off_by == owner_is_off_by
    counter_stops_at = now + COUNT_UP_SECONDS
    judged["count_up"] = {
        "starts_at": now,
        "stops_at": counter_stops_at,
        "ends_at": counter_stops_at + CLOSEST_GUESS_SHOWN_SECONDS,
    }
    return new


def _close_round(steal: Steal, winner_id: str | None) -> None:
    """Changes the steal in place (only ever called on a copy). Finishes the duel when it is decided."""
    played = steal["duel"]
    played["round"]["is_open"] = False
    played["round"]["winner"] = winner_id
    played["rounds_played"] += 1
    somebody_took_the_round = winner_id is not None
    if somebody_took_the_round:
        played["score"][winner_id] = played["score"].get(winner_id, 0) + 1

    duel_is_decided = a_player_has_won_enough_rounds(steal) or all_rounds_are_played(steal)
    if duel_is_decided:
        winner = duel.winner_or_owner_on_draw(
            steal,
            stealer_points=played["score"].get(steal["stealer"], 0),
            owner_points=played["score"].get(steal["owner"], 0),
        )
        duel.finish(steal, winner)
