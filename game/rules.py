"""Game state and the moves players can make.

Pure: no I/O, no clock, no global randomness. Every move takes a state and
returns a new state, or raises RuleError and changes nothing. The state is
plain JSON-able data so it can be saved, reloaded and rolled back as it is.

A player's number is the order they arrived in and never changes.
The line is the turn order. It is shuffled when the game starts and always holds
exactly the players who still have a gift to unwrap; the first one is up.
A gift's number is the order it was unwrapped in.
"""

from __future__ import annotations

import copy
import random
from typing import Any

from game import duel
from game.errors import require

State = dict[str, Any]
Player = dict[str, Any]

LOBBY, PICKING, LAST_CALL, ENDED = "lobby", "picking", "last_call", "ended"

MAX_NAME_LENGTH = 24
MIN_PLAYERS_TO_START = 2

# Length of each takeover in static/challenger.js, which fades out afterwards.
TAKEOVER_SECONDS = {
    "shatter": 4.4,
    "versus": 4.6,
    "alert": 4.6,
    "spotlight": 5.3,
    "glitch": 4.7,
    "hyperspeed": 4.4,
}
TAKEOVER_FADE_OUT_SECONDS = 0.45


def new_game() -> State:
    return {
        "phase": LOBBY,
        "players": {},
        "gifts": {},
        "line": [],
        "next_number": 1,
        "next_player_seq": 1,
        "steal": None,
        "last_steal": None,
        "next_steal_id": 1,
        "used_task_ids": [],
        "used_animals": [],
        "used_trivia_ids": [],
    }


# --- named conditions -------------------------------------------------------


def holds_a_gift(player: Player) -> bool:
    return player["gift"] is not None


def has_steal_attempt_left(player: Player) -> bool:
    return player["steal_attempt_left"]


def a_steal_is_running(state: State) -> bool:
    return state["steal"] is not None


def game_is_in_play(state: State) -> bool:
    return state["phase"] in (PICKING, LAST_CALL)


def who_is_up(state: State) -> str | None:
    someone_is_waiting = game_is_in_play(state) and bool(state["line"])
    return state["line"][0] if someone_is_waiting else None


def is_players_turn(state: State, player_id: str) -> bool:
    return who_is_up(state) == player_id


def every_gift_is_unwrapped(state: State) -> bool:
    return not state["line"]


def name_is_taken(state: State, name: str, *, by_other_than: str | None = None) -> bool:
    return any(
        player["name"].casefold() == name.casefold()
        for player in state["players"].values()
        if player["id"] != by_other_than
    )


# --- lookups ----------------------------------------------------------------


def player_in(state: State, player_id: str) -> Player:
    require(player_id in state["players"], "That player is not in the game.")
    return state["players"][player_id]


def gift_in(state: State, gift_number: int) -> dict[str, Any]:
    require(str(gift_number) in state["gifts"], "That gift is not on the table yet.")
    return state["gifts"][str(gift_number)]


def next_free_gift_number(state: State) -> int:
    number = 1
    while str(number) in state["gifts"]:
        number += 1
    return number


def clean_name(name: str) -> str:
    cleaned = " ".join(str(name).split())
    require(bool(cleaned), "Enter a name.")
    require(len(cleaned) <= MAX_NAME_LENGTH, f"Names can be at most {MAX_NAME_LENGTH} characters.")
    return cleaned


# --- helpers that change a state in place (only ever called on a copy) ------


def hand_gift_over(state: State, gift_number: int, taker_id: str) -> None:
    """Rule 5. Shared by a won steal and the host moving a gift."""
    gift = state["gifts"][str(gift_number)]
    giver = state["players"][gift["holder"]]
    taker = state["players"][taker_id]

    taker_holds_no_gift = not holds_a_gift(taker)
    if taker_holds_no_gift:
        takers_place_in_line = state["line"].index(taker_id)
        state["line"][takers_place_in_line] = giver["id"]
        giver["gift"] = None
    else:
        gift_given_back = state["gifts"][str(taker["gift"])]
        gift_given_back["holder"] = giver["id"]
        giver["gift"] = gift_given_back["number"]

    gift["holder"] = taker_id
    taker["gift"] = gift_number


# --- moves ------------------------------------------------------------------


def add_player(state: State, name: str, selfie: str | None) -> tuple[State, str]:
    name = clean_name(name)
    require(state["phase"] != ENDED, "The game has ended.")
    require(
        not name_is_taken(state, name),
        "That name is in the game: ask the host for your rejoin code.",
    )
    new = copy.deepcopy(state)
    player_id = f"p{new['next_player_seq']}"
    new["next_player_seq"] += 1
    new["players"][player_id] = {
        "id": player_id,
        "name": name,
        "selfie": selfie,
        "number": new["next_number"],
        "gift": None,
        "steal_attempt_left": True,
    }
    new["next_number"] += 1
    joined_after_the_start = game_is_in_play(new)
    if joined_after_the_start:
        new["line"].append(player_id)
    return new, player_id


def join(state: State, name: str, selfie: str | None) -> tuple[State, str]:
    """Rule 1. Joining after the start puts the player last in line."""
    require(bool(selfie), "Take a selfie to join.")
    return add_player(state, name, selfie)


def start(state: State, rng: random.Random) -> State:
    """The numbers follow arrival. The turn order does not: it is shuffled here."""
    require(state["phase"] == LOBBY, "The game has already started.")
    require(
        len(state["players"]) >= MIN_PLAYERS_TO_START,
        f"At least {MIN_PLAYERS_TO_START} players are needed to start.",
    )
    new = copy.deepcopy(state)
    in_arrival_order = sorted(new["players"].values(), key=lambda p: p["number"])
    for number, player in enumerate(in_arrival_order, start=1):
        player["number"] = number  # closes gaps left by players removed in the lobby
    new["next_number"] = len(in_arrival_order) + 1
    new["line"] = [player["id"] for player in in_arrival_order]
    rng.shuffle(new["line"])
    new["phase"] = PICKING
    return new


def unwrap_gift(state: State, player_id: str, photo: str) -> State:
    """Rule 2. The gift exists from the moment its photo is uploaded."""
    player_in(state, player_id)
    require(game_is_in_play(state), "The game is not running.")
    require(not a_steal_is_running(state), "Turns are paused while a steal runs.")
    require(is_players_turn(state, player_id), "It is not your turn.")
    require(bool(photo), "Take a photo of the gift.")
    new = copy.deepcopy(state)
    number = next_free_gift_number(new)
    new["gifts"][str(number)] = {"number": number, "photo": photo, "holder": player_id}
    new["players"][player_id]["gift"] = number
    new["line"].remove(player_id)
    return new


def start_steal(
    state: State,
    stealer_id: str,
    gift_number: int,
    rng: random.Random,
    now: float,
) -> State:
    """Rule 3. The attempt is spent here, whatever the duel brings. The defender picks the duel next."""
    stealer = player_in(state, stealer_id)
    require(game_is_in_play(state), "Steals are not open right now.")
    require(not a_steal_is_running(state), "Another steal is running. One at a time.")
    require(has_steal_attempt_left(stealer), "You have used your steal attempt.")
    gift = gift_in(state, gift_number)
    require(gift["holder"] != stealer_id, "You already hold that gift.")

    new = copy.deepcopy(state)
    new["players"][stealer_id]["steal_attempt_left"] = False
    animation = rng.choice(sorted(TAKEOVER_SECONDS))
    new["steal"] = {
        "id": new["next_steal_id"],
        "stealer": stealer_id,
        "owner": gift["holder"],
        "gift": gift_number,
        "animation": animation,
        "takeover_ends_at": now + TAKEOVER_SECONDS[animation] + TAKEOVER_FADE_OUT_SECONDS,
        "duel": duel.not_yet_chosen(),
    }
    new["next_steal_id"] += 1
    return new


def resolve_steal(state: State) -> State:
    """Rules 5 and 6. Applies the finished duel and lets the turns run again."""
    require(a_steal_is_running(state), "No steal is running.")
    require(duel.duel_is_finished(state["steal"]), "The duel is not over yet.")
    new = copy.deepcopy(state)
    steal = new["steal"]
    stealer_won = steal["duel"]["winner"] == steal["stealer"]
    if stealer_won:
        hand_gift_over(new, steal["gift"], steal["stealer"])
    new["last_steal"] = {
        "id": steal["id"],
        "stealer": steal["stealer"],
        "owner": steal["owner"],
        "gift": steal["gift"],
        "stealer_won": stealer_won,
    }
    new["steal"] = None
    return new


def last_call(state: State) -> State:
    require(state["phase"] == PICKING, "Last call comes after the picking.")
    require(every_gift_is_unwrapped(state), "Someone still has a gift to unwrap.")
    require(not a_steal_is_running(state), "A steal is running.")
    new = copy.deepcopy(state)
    new["phase"] = LAST_CALL
    return new


def end(state: State) -> State:
    require(state["phase"] == LAST_CALL, "Give a last call for steals first.")
    require(not a_steal_is_running(state), "A steal is running.")
    new = copy.deepcopy(state)
    new["phase"] = ENDED
    return new
