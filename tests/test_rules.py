import random

import pytest

from game import rules
from game.errors import RuleError
from tests.helpers import (
    all_unwrapped,
    assert_line_is_consistent,
    decide_steal,
    holders,
    lobby,
    start_steal,
    started,
    unwrap,
)


# --- rule 1: join -----------------------------------------------------------


def test_players_get_numbers_in_join_order():
    state, (ada, bo, cy) = lobby(3)
    assert [state["players"][p]["number"] for p in (ada, bo, cy)] == [1, 2, 3]


def test_joining_needs_a_selfie():
    with pytest.raises(RuleError, match="selfie"):
        rules.join(rules.new_game(), "Ada", None)


def test_joining_with_a_taken_name_creates_nothing():
    state, _ = lobby(2)
    with pytest.raises(RuleError, match="rejoin code"):
        rules.join(state, "  aDA ", "selfie.jpg")
    assert len(state["players"]) == 2


def test_start_needs_two_players():
    state, _ = lobby(1)
    with pytest.raises(RuleError):
        rules.start(state, random.Random(1))


def test_the_turn_order_is_shuffled_at_the_start_and_the_numbers_still_follow_arrival():
    state, ids = lobby(8)
    orders = {tuple(rules.start(state, random.Random(seed))["line"]) for seed in range(30)}
    assert len(orders) > 20  # different games, different orders
    assert all(sorted(order) == sorted(ids) for order in orders)  # everyone is in line exactly once
    shuffled = rules.start(state, random.Random(4))
    assert [shuffled["players"][p]["number"] for p in ids] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert shuffled["line"] != ids
    assert rules.start(state, random.Random(4))["line"] == shuffled["line"]  # the draw comes from the given rng only


def test_the_first_in_the_shuffled_line_is_up_whatever_their_number():
    state, ids = lobby(5)
    state = rules.start(state, random.Random(4))
    first, second = state["line"][:2]
    for player in ids:
        assert rules.is_players_turn(state, player) == (player == first)
    state = unwrap(state, first)
    assert state["gifts"]["1"]["holder"] == first  # gift 1 is the first gift unwrapped
    assert rules.is_players_turn(state, second)


def test_joining_after_the_start_puts_you_last_in_line():
    state, (ada, _, _) = started(3)
    state, late = rules.join(state, "Late", "selfie.jpg")
    assert state["players"][late]["number"] == 4
    assert state["line"][-1] == late
    assert rules.who_is_up(state) == ada


def test_joining_after_everyone_has_unwrapped_makes_it_your_turn():
    state, _ = all_unwrapped(2)
    assert rules.who_is_up(state) is None
    state, late = rules.join(state, "Late", "selfie.jpg")
    assert rules.is_players_turn(state, late)


# --- rule 2: pick -----------------------------------------------------------


def test_unwrapping_numbers_the_gift_by_unwrap_order_and_passes_the_turn():
    state, (ada, bo, _) = started(3)
    state = unwrap(state, ada)
    assert state["gifts"]["1"]["holder"] == ada
    assert state["players"][ada]["gift"] == 1
    assert rules.is_players_turn(state, bo)


def test_you_cannot_unwrap_out_of_turn():
    state, (_, bo, _) = started(3)
    with pytest.raises(RuleError, match="not your turn"):
        unwrap(state, bo)


def test_the_turn_ends_after_the_last_player():
    state, _ = all_unwrapped(3)
    assert rules.who_is_up(state) is None
    assert rules.every_gift_is_unwrapped(state)


# --- rule 3: steal ----------------------------------------------------------


def test_there_is_nothing_to_steal_before_the_photo_is_uploaded():
    state, (_, bo, _) = started(3)
    with pytest.raises(RuleError, match="not on the table"):
        start_steal(state, bo, 1)


def test_the_attempt_is_spent_when_the_steal_starts():
    state, (ada, bo, _) = all_unwrapped(3)
    state = start_steal(state, bo, 1)
    assert not state["players"][bo]["steal_attempt_left"]
    assert state["steal"]["owner"] == ada


def test_a_second_steal_at_the_same_time_is_rejected():
    state, (_, bo, cy) = all_unwrapped(3)
    state = start_steal(state, bo, 1)
    with pytest.raises(RuleError, match="One at a time"):
        start_steal(state, cy, 1)


def test_each_player_has_one_attempt():
    state, (ada, bo, _) = all_unwrapped(3)
    state = decide_steal(start_steal(state, bo, 1), ada)
    with pytest.raises(RuleError, match="used your steal"):
        start_steal(state, bo, 3)


def test_you_cannot_steal_your_own_gift():
    state, (ada, _, _) = all_unwrapped(3)
    with pytest.raises(RuleError, match="already hold"):
        start_steal(state, ada, 1)


def test_turns_pause_while_a_steal_runs():
    state, (ada, bo, _) = started(3)
    state = unwrap(state, ada)
    state = start_steal(state, bo, 1)
    with pytest.raises(RuleError, match="paused"):
        unwrap(state, bo)


def test_the_takeover_is_one_of_the_six_and_ends_after_its_length():
    state, (_, bo, _) = all_unwrapped(3)
    state = start_steal(state, bo, 1, now=100.0)
    steal = state["steal"]
    assert steal["animation"] in rules.TAKEOVER_SECONDS
    expected_end = 100.0 + rules.TAKEOVER_SECONDS[steal["animation"]] + rules.TAKEOVER_FADE_OUT_SECONDS
    assert steal["takeover_ends_at"] == pytest.approx(expected_end)


# --- rule 5: steal won ------------------------------------------------------


def test_a_won_steal_between_two_holders_swaps_the_gifts_and_keeps_their_numbers():
    state, (ada, bo, _) = all_unwrapped(3)
    state = decide_steal(start_steal(state, bo, 1), bo)
    assert holders(state) == {1: bo, 2: ada, 3: state["gifts"]["3"]["holder"]}
    assert state["players"][ada]["gift"] == 2
    assert state["players"][bo]["gift"] == 1
    assert state["last_steal"]["stealer_won"]
    assert_line_is_consistent(state)


def test_a_stolen_gift_can_be_stolen_again():
    state, (ada, bo, cy) = all_unwrapped(3)
    state = decide_steal(start_steal(state, bo, 1), bo)
    state = decide_steal(start_steal(state, cy, 1), cy)
    assert state["gifts"]["1"]["holder"] == cy
    assert_line_is_consistent(state)


def test_a_giftless_stealer_who_wins_gives_the_owner_their_place_in_line():
    state, (ada, bo, cy) = started(3)
    state = unwrap(state, ada)
    state = decide_steal(start_steal(state, cy, 1), cy)
    assert state["gifts"]["1"]["holder"] == cy
    assert state["line"] == [bo, ada]  # Ada took Cy's place in line
    assert state["players"][ada]["gift"] is None
    assert state["players"][cy]["number"] == 3  # the number follows arrival, not the line
    assert_line_is_consistent(state)


def test_a_giftless_stealer_who_wins_on_their_own_turn_makes_the_owner_unwrap_next():
    state, (ada, bo, cy) = started(3)
    state = unwrap(state, ada)
    assert rules.is_players_turn(state, bo)
    state = decide_steal(start_steal(state, bo, 1), bo)
    assert rules.is_players_turn(state, ada)
    state = unwrap(state, ada)
    assert state["gifts"]["2"]["holder"] == ada  # the second gift unwrapped
    assert state["gifts"]["1"]["holder"] == bo
    assert rules.is_players_turn(state, cy)
    assert_line_is_consistent(state)


# --- rule 6: steal lost -----------------------------------------------------


def test_a_lost_steal_moves_nothing_and_still_costs_the_attempt():
    state, (ada, bo, _) = all_unwrapped(3)
    before = holders(state)
    state = decide_steal(start_steal(state, bo, 1), ada)
    assert holders(state) == before
    assert not state["players"][bo]["steal_attempt_left"]
    assert state["players"][ada]["steal_attempt_left"]  # being stolen from costs the owner nothing
    assert not state["last_steal"]["stealer_won"]


def test_a_steal_cannot_be_resolved_before_the_duel_is_over():
    state, (_, bo, _) = all_unwrapped(3)
    with pytest.raises(RuleError, match="not over"):
        rules.resolve_steal(start_steal(state, bo, 1))


# --- rule 7: end ------------------------------------------------------------


def test_last_call_waits_for_the_last_gift():
    state, (ada, _, _) = started(3)
    with pytest.raises(RuleError, match="still has a gift"):
        rules.last_call(unwrap(state, ada))


def test_steals_are_open_during_last_call_and_closed_after_the_end():
    state, (ada, bo, cy) = all_unwrapped(3)
    state = rules.last_call(state)
    state = decide_steal(start_steal(state, bo, 1), bo)
    state = rules.end(state)
    assert state["phase"] == rules.ENDED
    with pytest.raises(RuleError, match="not open"):
        start_steal(state, cy, 1)


def test_the_game_cannot_end_without_a_last_call_or_during_a_steal():
    state, (_, bo, _) = all_unwrapped(3)
    with pytest.raises(RuleError, match="last call"):
        rules.end(state)
    state = start_steal(rules.last_call(state), bo, 1)
    with pytest.raises(RuleError, match="steal is running"):
        rules.end(state)


def test_a_failed_move_changes_nothing():
    state, (_, bo, _) = started(3)
    snapshot = repr(state)
    with pytest.raises(RuleError):
        unwrap(state, bo)
    assert repr(state) == snapshot
