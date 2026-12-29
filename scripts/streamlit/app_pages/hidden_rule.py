"""Guess the hidden rule: sort numbers into bins, then name the equivalence relation.

The page hides a relation R on {1, ..., N}. Students sort numbers into bins
(placements are checked against R: a number must be related to everything in its
bin and to nothing outside it), ask whether two numbers are related, and finally
guess the rule. Bins are exactly the equivalence classes, and some hidden
relations are not equivalences at all: then, at some point, no bin works.

A page of the discrete maths app (see app.py).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Hashable
from dataclasses import dataclass

import streamlit as st

from common import header

NOT_EQUIVALENCE = "… whatever the rule, it is not an equivalence relation: no sorting into bins can work"


# --------------------------------------------------------------------------- #
# Rules                                                                       #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Rule:
    description: str
    related: Callable[[int, int], bool]
    key: Callable[[int], Hashable] | None = (
        None  # x R y iff key(x) == key(y), for equivalences
    )

    @property
    def is_equivalence(self) -> bool:
        return self.key is not None


def digit_sum(x: int) -> int:
    return sum(map(int, str(x)))


def n_divisors(x: int) -> int:
    return sum(1 for d in range(1, x + 1) if x % d == 0)


def smallest_prime_factor(x: int) -> int:
    if x == 1:
        return 1
    return next(p for p in range(2, x + 1) if x % p == 0)


def equivalence(description: str, f: Callable[[int], Hashable]) -> Rule:
    return Rule(description, lambda x, y: f(x) == f(y), f)


RULES: list[Rule] = [
    equivalence("have the same parity (both even or both odd)", lambda x: x % 2),
    equivalence("have the same remainder when divided by 3", lambda x: x % 3),
    equivalence("have the same remainder when divided by 4", lambda x: x % 4),
    equivalence("have the same remainder when divided by 5", lambda x: x % 5),
    equivalence("have the same last digit", lambda x: x % 10),
    equivalence("have the same tens digit", lambda x: x // 10),
    equivalence("have the same sum of digits", digit_sum),
    equivalence(
        "have sums of digits with the same remainder when divided by 3",
        lambda x: digit_sum(x) % 3,
    ),
    equivalence("have the same number of divisors", n_divisors),
    equivalence(
        "have the same number of 1s when written in binary", lambda x: bin(x).count("1")
    ),
    equivalence("have the same smallest prime factor", smallest_prime_factor),
    equivalence(
        "have squares with the same remainder when divided by 5", lambda x: x * x % 5
    ),
]

# Relations that look reasonable but are not equivalence relations.
TRAPS: list[Rule] = [
    Rule("differ by at most 2", lambda x, y: abs(x - y) <= 2),
    Rule("have a digit in common", lambda x, y: bool(set(str(x)) & set(str(y)))),
    Rule("have a common factor larger than 1", lambda x, y: math.gcd(x, y) > 1),
    Rule("have a sum that is a multiple of 3", lambda x, y: (x + y) % 3 == 0),
]

ALL_RULES = {r.description: r for r in RULES + TRAPS}


def same_relation(r1: Rule, r2: Rule, n: int) -> bool:
    """Whether two rules define the same relation on {1, ..., n}."""
    return all(
        r1.related(x, y) == r2.related(x, y)
        for x in range(1, n + 1)
        for y in range(1, n + 1)
    )


def failure(rule: Rule, n: int) -> str:
    """A property that fails on {1, ..., n}, with a counterexample."""
    rel = rule.related
    xs = range(1, n + 1)
    for x in xs:
        if not rel(x, x):
            return f"it is **not reflexive**: {x} is not even related to itself."
    for x in xs:
        for y in xs:
            if rel(x, y) and not rel(y, x):
                return f"it is **not symmetric**: {x} R {y} but not {y} R {x}."
    for x in xs:
        for y in xs:
            if not rel(x, y):
                continue
            for z in xs:
                if rel(y, z) and not rel(x, z):
                    return (
                        f"it is **not transitive**: {x} R {y} and {y} R {z}, but not {x} R {z}. "
                        f"So {y} would have to share a bin with both {x} and {z}, which can't be together."
                    )
    return "on these numbers it happens to be one: try a larger range!"


# --------------------------------------------------------------------------- #
# Game state                                                                  #
# --------------------------------------------------------------------------- #

ss = st.session_state
ss.setdefault("hr_n", 30)
ss.setdefault("hr_traps", True)
ss.setdefault("hr_teacher", False)
ss.setdefault("hr_teacher_rule", RULES[1].description)
# ss.hr_game is set by new_game() below.


def new_game(rule_name: str | None = None) -> None:
    if rule_name is None:
        pool = RULES + (TRAPS if ss.hr_traps else [])
        # Traps are rarer, so that the game mostly practises equivalence classes.
        weights = [3] * len(RULES) + ([2] * len(TRAPS) if ss.hr_traps else [])
        rule_name = random.choices(pool, weights=weights)[0].description
    ss.hr_game = {
        "rule": rule_name,
        "n": ss.hr_n,
        "bins": [],  # list of lists of numbers
        "log": [],  # (x, y, answer) for each question asked
        "mistakes": 0,
        "solved": False,
        "gave_up": False,
        "feedback": None,  # (kind, text)
    }
    # Forget widget values from the previous game (bins and range may have changed).
    for k in ("hr_bin_choice", "hr_guess", "hr_ask_x", "hr_ask_y", "hr_next_x"):
        ss.pop(k, None)
    pick_random()


def unplaced() -> list[int]:
    placed = {x for b in ss.hr_game["bins"] for x in b}
    return [x for x in range(1, ss.hr_game["n"] + 1) if x not in placed]


def pick_random() -> None:
    left = unplaced()
    if left:
        ss.hr_next_x = random.choice(left)


def rule() -> Rule:
    return ALL_RULES[ss.hr_game["rule"]]


def valid_choices(x: int) -> list[int | None]:
    """Bins (by index, None for a new bin) where x can go consistently."""
    rel, bins = rule().related, ss.hr_game["bins"]
    if not rel(x, x):
        return []
    related_bins = [i for i, b in enumerate(bins) if any(rel(x, y) for y in b)]
    if not related_bins:
        return [None]
    return [
        i
        for i in related_bins
        if all(rel(x, y) and rel(y, x) for y in bins[i])
        and not any(rel(x, z) for j, b in enumerate(bins) if j != i for z in b)
    ]


def place() -> None:
    g = ss.hr_game
    x, choice = ss.get("hr_next_x"), ss.get("hr_bin_choice")
    if x is None or choice is None:
        g["feedback"] = ("warning", "Choose a number and a bin first.")
        return
    rel = rule().related
    target = None if choice == "New bin" else int(choice.split()[-1]) - 1
    if target is None:
        clash = next((y for b in g["bins"] for y in b if rel(x, y)), None)
        if clash is None and rel(x, x):
            g["bins"].append([x])
            g["feedback"] = (
                "success",
                f"Right: {x} is not related to anything placed so far, so it starts a new bin.",
            )
        else:
            g["mistakes"] += 1
            reason = (
                f"{x} R {clash}"
                if clash is not None
                else f"{x} is not even related to itself"
            )
            g["feedback"] = ("error", f"Wrong: {reason}, so {x} can't start a new bin.")
            return
    else:
        b = g["bins"][target]
        outsider = next((y for y in b if not rel(x, y)), None)
        insider = next(
            (
                z
                for j, bb in enumerate(g["bins"])
                if j != target
                for z in bb
                if rel(x, z)
            ),
            None,
        )
        if outsider is not None:
            g["mistakes"] += 1
            g["feedback"] = (
                "error",
                f"Wrong: {x} and {outsider} are not related, so they can't share bin {target + 1}.",
            )
            return
        if insider is not None:
            g["mistakes"] += 1
            other = next(j for j, bb in enumerate(g["bins"]) if insider in bb)
            g["feedback"] = (
                "error",
                f"Wrong: {x} R {insider}, which is in bin {other + 1}.",
            )
            return
        if not rel(x, x):
            g["mistakes"] += 1
            g["feedback"] = ("error", f"Wrong: {x} is not even related to itself.")
            return
        b.append(x)
        b.sort()
        g["feedback"] = ("success", f"Right: {x} goes in bin {target + 1}.")
    pick_random()


def no_bin_fits() -> None:
    g = ss.hr_game
    x = ss.get("hr_next_x")
    if x is None:
        return
    if valid_choices(x):
        g["mistakes"] += 1
        g["feedback"] = (
            "error",
            f"There is a bin where {x} fits. Ask a few questions to find it!",
        )
    else:
        g["solved"] = True
        g["feedback"] = (
            "success",
            f"Well spotted: {x} fits nowhere, so the hidden relation can't be sorted into bins, "
            f"and it is not an equivalence relation. Indeed, {failure(rule(), g['n'])}",
        )


def ask() -> None:
    x, y = ss.hr_ask_x, ss.hr_ask_y
    ss.hr_game["log"].insert(0, (x, y, rule().related(x, y)))


def check_guess() -> None:
    g = ss.hr_game
    guess = ss.get("hr_guess")
    if guess is None:
        return
    hidden = rule()
    if guess == NOT_EQUIVALENCE:
        correct = not hidden.is_equivalence
    else:
        correct = same_relation(ALL_RULES[guess], hidden, g["n"])
    if not correct:
        g["mistakes"] += 1
        g["feedback"] = ("error", "No, that's not the hidden rule. Ask more questions!")
        return
    g["solved"] = True
    if not hidden.is_equivalence:
        extra = f" The rule was “x R y when x and y {hidden.description}”, and {failure(hidden, g['n'])}"
    elif guess != hidden.description:
        extra = f" The rule was described as “x R y when x and y {hidden.description}”: two descriptions, same relation!"
    else:
        extra = ""
    g["feedback"] = ("success", "Correct!" + extra)


def give_up() -> None:
    ss.hr_game["gave_up"] = True
    ss.hr_game["solved"] = True
    ss.hr_game["feedback"] = None


def on_teacher_rule() -> None:
    new_game(ss.hr_teacher_rule)


if "hr_game" not in ss:
    new_game()

# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Game")
    st.slider(
        "Numbers from 1 to N",
        12,
        60,
        key="hr_n",
        help="Applies to the next game.",
        persist_state="session",
    )
    st.toggle(
        "Include relations that are not equivalences",
        key="hr_traps",
        persist_state="session",
    )
    st.button(
        "New game",
        type="primary",
        icon=":material/refresh:",
        on_click=new_game,
        width="stretch",
    )
    st.divider()
    st.toggle(
        "Teacher mode: choose the rule", key="hr_teacher", persist_state="session"
    )
    if ss.hr_teacher:
        st.selectbox(
            "Hidden rule",
            list(ALL_RULES),
            key="hr_teacher_rule",
            on_change=on_teacher_rule,
            persist_state="session",
        )
        st.button("Start with this rule", on_click=on_teacher_rule, width="stretch")

g = ss.hr_game
hidden = rule()

# --------------------------------------------------------------------------- #
# Main page                                                                   #
# --------------------------------------------------------------------------- #

header(
    "Guess the hidden rule",
    f"I'm thinking of a relation R on the numbers 1 to {g['n']}. "
    "**Sort the numbers into bins** so that two numbers share a bin exactly when they are related, "
    "**ask** whether two numbers are related, and **guess the rule** when you think you know it.",
)

with st.container(horizontal=True):
    st.metric("Numbers placed", f"{g['n'] - len(unplaced())} / {g['n']}", border=True)
    st.metric("Questions asked", len(g["log"]), border=True)
    st.metric("Mistakes", g["mistakes"], border=True)

if g["feedback"]:
    kind, text = g["feedback"]
    getattr(st, kind)(text)

if g["solved"]:
    if g["gave_up"]:
        st.info(
            f"The hidden rule was: **x R y when x and y {hidden.description}**.",
            icon=":material/visibility:",
        )
    if hidden.is_equivalence:
        classes: dict[Hashable, list[int]] = {}
        for x in range(1, g["n"] + 1):
            classes.setdefault(hidden.key(x), []).append(x)
        st.subheader(f"The {len(classes)} equivalence classes")
        st.caption(
            "Each bin is an equivalence class: the set of all numbers related to any one of its members."
        )
        with st.container(horizontal=True, gap="small"):
            for members in classes.values():
                with st.container(border=True, width=220):
                    st.markdown(
                        f"**[{members[0]}]** = {{{', '.join(map(str, members))}}}"
                    )
    elif g["gave_up"]:
        st.warning(
            f"This relation is not an equivalence relation: {failure(hidden, g['n'])}",
            icon=":material/warning:",
        )
    st.button(
        "Play again", type="primary", icon=":material/refresh:", on_click=new_game
    )
    st.stop()

play_col, side_col = st.columns([3, 2], gap="large")

# ----- Bins and placement ------------------------------------------------------ #
with play_col:
    st.subheader("Bins")
    if not g["bins"]:
        st.caption("No bins yet: the first number always starts a new bin.")
    else:
        with st.container(horizontal=True, gap="small"):
            for i, b in enumerate(g["bins"]):
                with st.container(border=True, width=160):
                    st.markdown(f"**Bin {i + 1}**")
                    st.markdown(" ".join(f":blue-background[{x}]" for x in b))

    left = unplaced()
    if left:
        st.subheader("Place a number")
        if ss.get("hr_next_x") not in left:
            ss.hr_next_x = random.choice(left)
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.selectbox(
                "Number", left, key="hr_next_x", width=120, persist_state="session"
            )
            st.button("Random", icon=":material/casino:", on_click=pick_random)
        st.pills(
            "Put it in",
            [f"Bin {i + 1}" for i in range(len(g["bins"]))] + ["New bin"],
            key="hr_bin_choice",
            persist_state="session",
        )
        with st.container(horizontal=True):
            st.button(
                "Place", type="primary", icon=":material/move_to_inbox:", on_click=place
            )
            st.button(
                "No bin fits!",
                icon=":material/block:",
                on_click=no_bin_fits,
                help="Click if this number can't go anywhere: neither in an existing bin, nor in a new one.",
            )
    else:
        st.success(
            "All numbers are placed: now guess the rule!",
            icon=":material/check_circle:",
        )

# ----- Questions and guess ------------------------------------------------------ #
with side_col:
    st.subheader("Ask a question")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.number_input(
            "Is", 1, g["n"], 1, key="hr_ask_x", width=100, persist_state="session"
        )
        st.number_input(
            "related to",
            1,
            g["n"],
            2,
            key="hr_ask_y",
            width=100,
            persist_state="session",
        )
        st.button("Ask", icon=":material/help:", on_click=ask)
    if g["log"]:
        with st.container(height=220, border=True):
            for x, y, ans in g["log"]:
                st.markdown(
                    f"{x} R {y}? " + (":green[**yes**]" if ans else ":red[**no**]")
                )

    st.subheader("Guess the rule")
    st.selectbox(
        "x R y when x and y…",
        [r.description for r in RULES] + [NOT_EQUIVALENCE],
        index=None,
        placeholder="Choose a rule",
        key="hr_guess",
        persist_state="session",
    )
    with st.container(horizontal=True):
        st.button(
            "Check my guess",
            type="primary",
            icon=":material/check:",
            on_click=check_guess,
        )
        st.button("Give up", icon=":material/flag:", on_click=give_up)
