"""Water jugs: measure exactly c litres with two jugs of a and b litres.

Page of app.py, meant to be played before gcds and Bézout's identity. Students
fill, empty and pour, and some levels are impossible. Once a level is solved,
the page reveals that the amount obtained is an integer combination x·a + y·b
(the app tracks it along the way), and that every reachable amount is a multiple
of gcd(a, b), which is why the impossible levels are impossible.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from common import ACCENT, GREEN, GREY, ORANGE, TEXT, header, note

Combo = tuple[int, int]  # (x, y) standing for x·a + y·b


@dataclass(frozen=True)
class Level:
    a: int
    b: int
    c: int
    hint: str = ""


LEVELS: dict[str, Level] = {
    "1 · The classic": Level(3, 5, 4, "The puzzle from the film Die Hard with a Vengeance."),
    "2 · Warming up": Level(4, 9, 6),
    "3 · Two even jugs": Level(4, 6, 3, "Take your time…"),
    "4 · Just one litre": Level(7, 11, 1),
    "5 · Multiples of three": Level(6, 15, 9),
    "6 · Ten litres": Level(6, 15, 10),
    "7 · Big jugs": Level(13, 21, 1, "Try to find a short solution."),
    "8 · Halfway": Level(8, 12, 6),
}
CUSTOM = "Custom jugs"


def combo_str(combo: Combo, a: int, b: int) -> str:
    x, y = combo
    return f"{x}·{a} {'+' if y >= 0 else '−'} {abs(y)}·{b}"


# --------------------------------------------------------------------------- #
# Moves                                                                       #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class State:
    """Contents of the jugs, each with how it is made of a and b litres."""

    x: int
    y: int
    cx: Combo = (0, 0)  # x == cx[0]·a + cx[1]·b
    cy: Combo = (0, 0)


def add(u: Combo, v: Combo, sign: int = 1) -> Combo:
    return (u[0] + sign * v[0], u[1] + sign * v[1])


MOVES = ["Fill A", "Fill B", "Empty A", "Empty B", "Pour A → B", "Pour B → A"]


def apply(move: str, s: State, a: int, b: int) -> State:
    if move == "Fill A":
        return State(a, s.y, (1, 0), s.cy)
    if move == "Fill B":
        return State(s.x, b, s.cx, (0, 1))
    if move == "Empty A":
        return State(0, s.y, (0, 0), s.cy)
    if move == "Empty B":
        return State(s.x, 0, s.cx, (0, 0))
    total = add(s.cx, s.cy)
    if move == "Pour A → B":
        if s.x + s.y >= b:  # B ends up full, the rest stays in A
            return State(s.x + s.y - b, b, add(total, (0, 1), -1), (0, 1))
        return State(0, s.x + s.y, (0, 0), total)
    if move == "Pour B → A":
        if s.x + s.y >= a:
            return State(a, s.x + s.y - a, (1, 0), add(total, (1, 0), -1))
        return State(s.x + s.y, 0, total, (0, 0))
    raise ValueError(move)


def solved(s: State, c: int) -> bool:
    return c in (s.x, s.y)


def possible(level: Level) -> bool:
    return level.c <= max(level.a, level.b) and level.c % math.gcd(level.a, level.b) == 0


def shortest_solution(level: Level) -> list[tuple[str, State]] | None:
    """Fewest moves to get c litres in a jug (breadth-first search on (x, y))."""
    start = State(0, 0)
    previous: dict[tuple[int, int], tuple[tuple[int, int], str, State] | None] = {(0, 0): None}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        if solved(s, level.c):
            path = []
            key = (s.x, s.y)
            while previous[key] is not None:
                prev_key, move, state = previous[key]
                path.append((move, state))
                key = prev_key
            return path[::-1]
        for move in MOVES:
            t = apply(move, s, level.a, level.b)
            if (t.x, t.y) not in previous:
                previous[(t.x, t.y)] = ((s.x, s.y), move, t)
                queue.append(t)
    return None


# --------------------------------------------------------------------------- #
# Drawing                                                                     #
# --------------------------------------------------------------------------- #


def jugs_svg(level: Level, s: State, won: bool) -> str:
    a, b, c = level.a, level.b, level.c
    unit = 220 / max(a, b, c)  # pixels per litre
    bottom, width = 270, 100
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 330" width="440" '
        f'font-family="Helvetica, Arial, sans-serif" fill="{TEXT}">',
        '<rect width="440" height="330" fill="white"/>',
    ]
    for name, cap, amount, x0 in (("A", a, s.x, 70), ("B", b, s.y, 260)):
        top = bottom - cap * unit
        hit = won and amount == c
        water = GREEN if hit else ACCENT
        parts.append(
            f'<rect x="{x0}" y="{bottom - amount * unit:.1f}" width="{width}" height="{amount * unit:.1f}" '
            f'fill="{water}" fill-opacity="0.55"/>'
        )
        # Graduations, one per litre.
        step = 1 if cap <= 15 else 5
        for k in range(step, cap, step):
            y = bottom - k * unit
            parts.append(f'<line x1="{x0}" x2="{x0 + 12}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GREY}"/>')
        # Target level.
        if c <= cap:
            y = bottom - c * unit
            parts.append(
                f'<line x1="{x0 - 8}" x2="{x0 + width + 8}" y1="{y:.1f}" y2="{y:.1f}" stroke="{ORANGE}" '
                'stroke-width="2" stroke-dasharray="6 4"/>'
            )
        parts.append(
            f'<path d="M {x0} {top:.1f} V {bottom} H {x0 + width} V {top:.1f}" fill="none" '
            f'stroke="{TEXT}" stroke-width="3"/>'
        )
        parts.append(
            f'<text x="{x0 + width / 2}" y="{bottom + 24}" text-anchor="middle" font-weight="bold">'
            f"Jug {name} ({cap} L)</text>"
        )
        parts.append(
            f'<text x="{x0 + width / 2}" y="{min(bottom - amount * unit, bottom) - 8:.1f}" '
            f'text-anchor="middle" font-size="20" font-weight="bold" fill="{GREEN if hit else TEXT}">{amount} L</text>'
        )
    parts.append(
        f'<text x="220" y="318" text-anchor="middle" font-size="13" fill="{ORANGE}">'
        f"dashed line: the {c} L to measure</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# State                                                                       #
# --------------------------------------------------------------------------- #

ss = st.session_state
ss.setdefault("jug_level", next(iter(LEVELS)))
ss.setdefault("jug_a", 4)
ss.setdefault("jug_b", 7)
ss.setdefault("jug_c", 5)
ss.setdefault("jug_done", [])  # names of the levels solved


def current_level() -> Level:
    if ss.jug_level == CUSTOM:
        return Level(int(ss.jug_a), int(ss.jug_b), int(ss.jug_c))
    return LEVELS[ss.jug_level]


def restart() -> None:
    ss.jug_history = [("Start", State(0, 0))]
    ss.jug_status = "playing"  # or "won", "impossible" (correct claim), "gave_up"
    ss.jug_feedback = None
    ss.jug_mistakes = 0


def move(name: str) -> None:
    level = current_level()
    s = apply(name, ss.jug_history[-1][1], level.a, level.b)
    if (s.x, s.y) == (ss.jug_history[-1][1].x, ss.jug_history[-1][1].y):
        ss.jug_feedback = ("info", f"“{name}” changes nothing here.")
        return
    ss.jug_history = [*ss.jug_history, (name, s)]
    ss.jug_feedback = None
    if solved(s, level.c):
        ss.jug_status = "won"
        if ss.jug_level != CUSTOM and ss.jug_level not in ss.jug_done:
            ss.jug_done = [*ss.jug_done, ss.jug_level]


def undo() -> None:
    if len(ss.jug_history) > 1:
        ss.jug_history = ss.jug_history[:-1]
        ss.jug_feedback = None


def claim_impossible() -> None:
    level = current_level()
    if possible(level):
        ss.jug_mistakes += 1
        ss.jug_feedback = ("error", f"It is possible to measure {level.c} L with these jugs: keep trying!")
    else:
        ss.jug_status = "impossible"
        if ss.jug_level != CUSTOM and ss.jug_level not in ss.jug_done:
            ss.jug_done = [*ss.jug_done, ss.jug_level]


def give_up() -> None:
    ss.jug_status = "gave_up"


def next_level() -> None:
    names = list(LEVELS)
    if ss.jug_level in names and names.index(ss.jug_level) + 1 < len(names):
        ss.jug_level = names[names.index(ss.jug_level) + 1]
    restart()


if "jug_history" not in ss:
    restart()

# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Level")
    st.selectbox(
        "Level",
        [*LEVELS, CUSTOM],
        key="jug_level",
        on_change=restart,
        format_func=lambda name: f"{name} ✓" if name in ss.jug_done else name,
        persist_state="session",
    )
    if ss.jug_level == CUSTOM:
        cols = st.columns(3)
        cols[0].number_input("a", 1, 30, key="jug_a", on_change=restart, persist_state="session")
        cols[1].number_input("b", 1, 30, key="jug_b", on_change=restart, persist_state="session")
        cols[2].number_input("c", 1, 30, key="jug_c", on_change=restart, persist_state="session")
    st.caption(f"Levels solved: {len(ss.jug_done)} / {len(LEVELS)}")

level = current_level()
history: list[tuple[str, State]] = ss.jug_history
state = history[-1][1]
status: str = ss.jug_status
n_moves = len(history) - 1

# --------------------------------------------------------------------------- #
# Main page                                                                   #
# --------------------------------------------------------------------------- #

header(
    "Water jugs",
    f"You have a jug of **{level.a} litres**, a jug of **{level.b} litres**, an unlimited water "
    f"supply and a sink. Neither jug has any markings. Get **exactly {level.c} litres** in one "
    "of the jugs. You can fill a jug completely, empty it completely, or pour one jug into the "
    "other until the first is empty or the second is full. Some levels are impossible: if you "
    "think so, say it!",
)
note(level.hint or None)

play_col, side_col = st.columns([3, 2], gap="large")

with play_col:
    st.image(jugs_svg(level, state, status == "won"), alt=f"Jug A holds {state.x} L, jug B holds {state.y} L")
    playing = status == "playing"
    with st.container(horizontal=True):
        for i, name in enumerate(MOVES):
            st.button(name, key=f"jug_move_{i}", on_click=move, args=(name,), disabled=not playing)
    with st.container(horizontal=True):
        st.button("Undo", key="jug_undo", icon=":material/undo:", on_click=undo, disabled=not playing or n_moves == 0)
        st.button("Restart", key="jug_restart", icon=":material/restart_alt:", on_click=restart)
        st.button(
            "It's impossible!", key="jug_impossible", icon=":material/block:", on_click=claim_impossible,
            disabled=not playing,
        )
        st.button("Give up", key="jug_give_up", icon=":material/flag:", on_click=give_up, disabled=not playing)

    if ss.jug_feedback:
        kind, text = ss.jug_feedback
        getattr(st, kind)(text)

with side_col:
    with st.container(horizontal=True):
        st.metric("Moves", n_moves, border=True)
        st.metric("Wrong claims", ss.jug_mistakes, border=True)
    st.markdown("**Your moves**")
    st.dataframe(
        pd.DataFrame([{"#": i, "Move": name, "A": s.x, "B": s.y} for i, (name, s) in enumerate(history)]),
        hide_index=True,
        height=min(400, 38 + 35 * len(history)),
        alt="Moves played so far, with the contents of both jugs",
    )

# ----- After the level ------------------------------------------------------------ #
if status == "playing":
    st.stop()

g = math.gcd(level.a, level.b)
st.divider()

if status == "won":
    jug, combo = ("A", state.cx) if state.x == level.c else ("B", state.cy)
    best = shortest_solution(level)
    st.success(
        f"You measured {level.c} L in jug {jug} in {n_moves} moves"
        + (" — the minimum!" if best is not None and n_moves == len(best) else
           f" (the shortest solution takes {len(best)})." if best is not None else "."),
        icon=":material/celebration:",
    )
    st.subheader("What did you just compute?")
    st.markdown(
        f"Count the water: each *Fill A* adds {level.a} L to the jugs, each *Fill B* adds {level.b} L, "
        "and pouring or emptying only moves or removes amounts that were themselves made this way. "
        f"Following your moves, the {level.c} L in jug {jug} are:"
    )
    st.latex(
        f"{level.c} = {combo[0]} \\times {level.a} {'+' if combo[1] >= 0 else '-'} "
        f"{abs(combo[1])} \\times {level.b}"
    )
    st.markdown(
        f"So you wrote {level.c} as an integer combination of {level.a} and {level.b}. "
        f"Every amount you can ever get is of this form x·{level.a} + y·{level.b}, so it is always "
        f"a multiple of gcd({level.a}, {level.b}) = {g}."
    )
    with st.expander("How each amount was made"):
        st.dataframe(
            pd.DataFrame(
                [
                    {"#": i, "Move": name, "A": s.x, "A as x·a + y·b": combo_str(s.cx, level.a, level.b),
                     "B": s.y, "B as x·a + y·b": combo_str(s.cy, level.a, level.b)}
                    for i, (name, s) in enumerate(history)
                ]
            ),
            hide_index=True,
            alt="Each jug's content written as a combination of the two capacities",
        )
elif status == "impossible":
    st.success("Right: this level is impossible!", icon=":material/celebration:")
else:
    st.info(f"This level was {'possible' if possible(level) else 'impossible'}.", icon=":material/flag:")

if not possible(level):
    if level.c > max(level.a, level.b):
        st.markdown(f"Neither jug can even hold {level.c} L.")
    else:
        st.markdown(
            f"Every amount you can get in a jug is an integer combination x·{level.a} + y·{level.b}, "
            f"and both {level.a} and {level.b} are multiples of gcd({level.a}, {level.b}) = {g}. "
            f"So every amount is a multiple of {g}, and {level.c} is not."
        )
elif status != "won":
    best = shortest_solution(level)
    if best is not None:
        with st.expander(f"A shortest solution ({len(best)} moves)"):
            st.markdown("  \n".join(f"{i}. {name}: A = {s.x}, B = {s.y}" for i, (name, s) in enumerate(best, 1)))

with st.container(horizontal=True):
    st.button("Play again", key="jug_again", icon=":material/restart_alt:", on_click=restart)
    if ss.jug_level in LEVELS and ss.jug_level != list(LEVELS)[-1]:
        st.button("Next level", key="jug_next", type="primary", icon=":material/arrow_forward:", on_click=next_level)
