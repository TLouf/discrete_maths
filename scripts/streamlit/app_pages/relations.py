"""Relation sandbox: explore the properties of a binary relation on a finite set.

A page of the discrete maths app (see app.py).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from itertools import product

import pandas as pd
import streamlit as st
from common import (
    ACCENT_LIGHT,
    AMBER,
    RED,
    TEXT,
    WHITE,
    dot_document,
    dot_quote,
    header,
    note,
    pastel,
    predict_toggle,
    preset_picker,
    show_graph,
)

Pair = tuple[int, int]
Rel = frozenset[Pair]

MAX_N = 8
PROPS = ["Reflexive", "Irreflexive", "Symmetric", "Antisymmetric", "Transitive"]
LABEL_MODES = ["1, 2, 3, …", "a, b, c, …", "Custom"]


# --------------------------------------------------------------------------- #
# Relation logic                                                              #
# --------------------------------------------------------------------------- #


def compose(r: Rel, s: Rel) -> Rel:
    """Pairs (a, c) such that a R b and b S c for some b."""
    return frozenset((a, c) for (a, b) in r for (b2, c) in s if b == b2)


def power(r: Rel, k: int) -> Rel:
    p = r
    for _ in range(k - 1):
        p = compose(r, p)
    return p


def reflexive_closure(r: Rel, n: int) -> Rel:
    return r | {(i, i) for i in range(n)}


def symmetric_closure(r: Rel, n: int) -> Rel:
    return r | {(b, a) for (a, b) in r}


def transitive_closure(r: Rel, n: int = 0) -> Rel:
    while True:
        nxt = r | compose(r, r)
        if nxt == r:
            return r
        r = nxt


def equivalence_closure(r: Rel, n: int) -> Rel:
    return transitive_closure(symmetric_closure(reflexive_closure(r, n), n))


# Challenge targets: the smallest relation containing r with the property. A
# relation has the property exactly when it is its own closure.
GOALS: dict[str, Callable[[Rel, int], Rel]] = {
    "Reflexive": reflexive_closure,
    "Symmetric": symmetric_closure,
    "Transitive": transitive_closure,
    "Equivalence": equivalence_closure,
}
GOAL_TEXT = {
    "Reflexive": "reflexive",
    "Symmetric": "symmetric",
    "Transitive": "transitive",
    "Equivalence": "an equivalence relation",
}


@dataclass(frozen=True)
class Witness:
    """A counterexample to a property, with the pairs to highlight."""

    text: str
    present: frozenset[Pair] = frozenset()  # pairs in R involved in the failure
    missing: frozenset[Pair] = frozenset()  # pairs not in R, to add to fix it
    remove: frozenset[Pair] = frozenset()  # pairs in R, to remove to fix it


def fmt(p: Pair, lab: list[str]) -> str:
    return f"({lab[p[0]]}, {lab[p[1]]})"


def fmt_pairs(pairs: frozenset[Pair] | set[Pair], lab: list[str]) -> str:
    if not pairs:
        return "∅"
    return "{" + ", ".join(fmt(p, lab) for p in sorted(pairs)) + "}"


def witnesses(prop: str, r: Rel, n: int, lab: list[str]) -> list[Witness]:
    """All counterexamples to `prop` (empty list if the property holds)."""
    if prop == "Reflexive":
        miss = frozenset((i, i) for i in range(n) if (i, i) not in r)
        if not miss:
            return []
        return [
            Witness(f"{', '.join(fmt(p, lab) for p in sorted(miss))} ∉ R", missing=miss)
        ]
    if prop == "Irreflexive":
        bad = frozenset((i, i) for i in range(n) if (i, i) in r)
        if not bad:
            return []
        return [
            Witness(f"{', '.join(fmt(p, lab) for p in sorted(bad))} ∈ R", remove=bad)
        ]
    if prop == "Symmetric":
        return [
            Witness(
                f"{fmt((a, b), lab)} ∈ R but {fmt((b, a), lab)} ∉ R",
                present=frozenset({(a, b)}),
                missing=frozenset({(b, a)}),
            )
            for (a, b) in sorted(r)
            if (b, a) not in r
        ]
    if prop == "Antisymmetric":
        return [
            Witness(
                f"{fmt((a, b), lab)} ∈ R and {fmt((b, a), lab)} ∈ R but {lab[a]} ≠ {lab[b]}: "
                "one of them must go",
                remove=frozenset({(a, b), (b, a)}),
            )
            for (a, b) in sorted(r)
            if a < b and (b, a) in r
        ]
    if prop == "Transitive":
        return [
            Witness(
                f"{fmt((a, b), lab)} ∈ R and {fmt((b, c), lab)} ∈ R but {fmt((a, c), lab)} ∉ R",
                present=frozenset({(a, b), (b, c)}),
                missing=frozenset({(a, c)}),
            )
            for (a, b) in sorted(r)
            for (b2, c) in sorted(r)
            if b == b2 and (a, c) not in r
        ]
    raise ValueError(prop)


def reason(prop: str, r: Rel) -> str:
    """One-line explanation of why a property holds."""
    off_diagonal = [(a, b) for (a, b) in r if a != b]
    if prop == "Reflexive":
        return "The diagonal is full: every element is related to itself."
    if prop == "Irreflexive":
        return "The diagonal is empty: no element is related to itself."
    if prop == "Symmetric":
        if not off_diagonal:
            return "Vacuously: there is no arrow between distinct elements."
        return (
            "The adjacency matrix equals its transpose: every arrow has a return arrow."
        )
    if prop == "Antisymmetric":
        if not off_diagonal:
            return "Vacuously: there is no arrow between distinct elements."
        return "No two distinct elements are related in both directions."
    if prop == "Transitive":
        if not compose(r, r):
            return "Vacuously: there is no two-step path a → b → c."
        return "Every two-step path a → b → c has its shortcut a → c."
    raise ValueError(prop)


def equivalence_classes(r: Rel, n: int) -> list[frozenset[int]]:
    classes: list[frozenset[int]] = []
    for i in range(n):
        cls = frozenset(j for j in range(n) if (i, j) in r)
        if cls not in classes:
            classes.append(cls)
    return classes


def make_labels(n: int, mode: str | None, custom: str) -> list[str]:
    if mode == "a, b, c, …":
        base = [chr(ord("a") + i) for i in range(n)]
    elif mode == "Custom":
        given = [s.strip() for s in custom.split(",") if s.strip()]
        base = given[:n] + [str(i + 1) for i in range(len(given), n)]
    else:
        base = [str(i + 1) for i in range(n)]
    labels: list[str] = []
    for x in base:  # make names unique, otherwise rows/columns get confused
        while x in labels:
            x += "'"
        labels.append(x)
    return labels


def random_rel(n: int, density: float) -> Rel:
    return frozenset(
        p for p in product(range(n), repeat=2) if random.random() < density
    )


# --------------------------------------------------------------------------- #
# Presets                                                                     #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Preset:
    note: str
    build: Callable[[int], Rel]
    n: int | None = None  # None: keep the current size of A
    labels: str | None = None  # custom element names; None: 1, 2, 3, …


def where(cond: Callable[[int, int], bool]) -> Callable[[int], Rel]:
    """Relation on {1, …, n} defined by a condition on (a, b)."""
    return lambda n: frozenset(
        (i, j) for i, j in product(range(n), repeat=2) if cond(i + 1, j + 1)
    )


def fixed(pairs: set[Pair]) -> Callable[[int], Rel]:
    return lambda n: frozenset(pairs)


FAMILY = ["Ana", "Ben", "Carlos", "Diana", "Eva", "Fran"]
FAMILY_ID = [0, 0, 0, 0, 1, 1]
MALES = {1, 2, 5}


def brother_of(n: int) -> Rel:
    return frozenset(
        (a, b)
        for a in MALES
        for b in range(len(FAMILY))
        if a != b and FAMILY_ID[a] == FAMILY_ID[b]
    )


PRESETS: dict[str, Preset] = {
    "Equality (a = b)": Preset(
        "The smallest reflexive relation. It is both an equivalence relation and a partial order.",
        where(lambda a, b: a == b),
    ),
    "Less than or equal (a ≤ b)": Preset("A total order.", where(lambda a, b: a <= b)),
    "Strictly less than (a < b)": Preset(
        "Compare with ≤: which property is lost?", where(lambda a, b: a < b)
    ),
    "Divides (a | b)": Preset(
        "A partial order which is not total: 2 and 3 are incomparable.",
        where(lambda a, b: b % a == 0),
    ),
    "Congruence mod 3": Preset(
        "An equivalence relation: its classes group numbers by their remainder mod 3.",
        where(lambda a, b: (a - b) % 3 == 0),
    ),
    "Empty relation ∅": Preset(
        "No pair at all. Which properties still hold, and why?", fixed(set())
    ),
    "Full relation A × A": Preset(
        "Everything is related to everything.", where(lambda a, b: True)
    ),
    "Brother of": Preset(
        "Example from the notes: Ana, Ben, Carlos and Diana are siblings, and so are Eva and Fran. "
        "Is “is the brother of” an equivalence relation? Which closures turn it into one?",
        brother_of,
        n=len(FAMILY),
        labels=", ".join(FAMILY),
    ),
    "Trap: symmetric and antisymmetric": Preset(
        "Symmetric and antisymmetric are not opposites: a relation can be both…",
        fixed({(0, 0), (2, 2)}),
        n=3,
    ),
    "Trap: neither symmetric nor antisymmetric": Preset(
        "…and a relation can also be neither.", fixed({(0, 1), (1, 0), (1, 2)}), n=3
    ),
    "Trap: neither reflexive nor irreflexive": Preset(
        "“Not reflexive” does not mean “irreflexive”.", fixed({(0, 0), (0, 1)}), n=3
    ),
    "Trap: a 2-cycle is not transitive": Preset(
        "1 R 2 and 2 R 1 force 1 R 1: take c = a in the definition of transitivity.",
        fixed({(0, 1), (1, 0)}),
        n=3,
    ),
    "Trap: transitive by vacuity": Preset(
        "There is no two-step path, so there is nothing to check. "
        "What happens to transitivity if you make it symmetric?",
        fixed({(0, 1), (2, 1)}),
        n=3,
    ),
}


# --------------------------------------------------------------------------- #
# State and callbacks                                                         #
# --------------------------------------------------------------------------- #

ss = st.session_state
# Widgets
ss.setdefault("rel_n", 4)
ss.setdefault("rel_label_mode", LABEL_MODES[0])
ss.setdefault("rel_custom_labels", "")
ss.setdefault("rel_predict", False)
ss.setdefault("rel_challenge_goal", "Transitive")
# Page state
ss.setdefault("rel_R", frozenset({(0, 1), (1, 2)}))
ss.setdefault("rel_rev", 0)  # incremented whenever R changes
ss.setdefault("rel_focus", None)  # property whose counterexample is highlighted
ss.setdefault("rel_wit_idx", 0)  # which counterexample of that property
ss.setdefault("rel_added", frozenset())  # pairs just added by "Show solution"
ss.setdefault("rel_message", None)
ss.setdefault("rel_preset_note", None)
ss.setdefault(
    "rel_checked_rev", -1
)  # revision of R for which the prediction was checked
ss.setdefault("rel_guess_result", {})
ss.setdefault(
    "rel_challenge", None
)  # {"goal": str, "start": Rel} while a challenge runs


def set_relation(new, added: Rel = frozenset(), message: str | None = None) -> None:
    ss.rel_R = frozenset(new)
    ss.rel_rev += 1
    ss.rel_added = frozenset(added)
    ss.rel_message = message
    ss.pop("rel_guess", None)  # a new relation calls for a new prediction
    if ss.rel_predict:  # don't leak the answer for the new relation
        ss.rel_focus = None


def toggle_cell(i: int, j: int) -> None:
    set_relation(ss.rel_R ^ {(i, j)})


def on_n_change() -> None:
    set_relation(p for p in ss.rel_R if max(p) < ss.rel_n)


def load_preset() -> None:
    preset = PRESETS[ss.rel_preset]
    if preset.n is not None:
        ss.rel_n = preset.n
    if preset.labels is not None:
        ss.rel_label_mode = "Custom"
        ss.rel_custom_labels = preset.labels
    else:
        ss.rel_label_mode = LABEL_MODES[0]
    ss.rel_focus = None
    set_relation(preset.build(ss.rel_n))
    ss.rel_preset_note = f"**{ss.rel_preset}.** {preset.note}"


def clear_relation() -> None:
    ss.rel_preset_note = None
    set_relation(frozenset())


def randomize_relation() -> None:
    ss.rel_preset_note = None
    set_relation(random_rel(ss.rel_n, 0.3))


def toggle_focus(prop: str) -> None:
    ss.rel_focus = None if ss.rel_focus == prop else prop
    ss.rel_wit_idx = 0


def next_witness() -> None:
    ss.rel_wit_idx += 1


def check_prediction(lab: list[str]) -> None:
    guessed = set(ss.get("rel_guess") or [])
    actual = {p for p in PROPS if not witnesses(p, ss.rel_R, ss.rel_n, lab)}
    ss.rel_guess_result = {p: (p in guessed, p in actual) for p in PROPS}
    ss.rel_checked_rev = ss.rel_rev


def start_challenge(randomize: bool) -> None:
    goal = ss.rel_challenge_goal or "Transitive"
    if randomize:
        # Avoid starting from a relation that already has the property.
        for _ in range(50):
            r = random_rel(ss.rel_n, 0.25)
            if GOALS[goal](r, ss.rel_n) != r:
                break
        ss.rel_preset_note = None
        set_relation(r)
    ss.rel_focus = None
    ss.rel_message = None
    ss.rel_challenge = {"goal": goal, "start": ss.rel_R}


def stop_challenge() -> None:
    ss.rel_challenge = None


def show_solution(lab: list[str]) -> None:
    goal, start = ss.rel_challenge["goal"], ss.rel_challenge["start"]
    target = GOALS[goal](start, ss.rel_n)
    added = target - start
    set_relation(
        target,
        added=added,
        message=(
            f"Solution: the smallest relation containing the starting one that is "
            f"{GOAL_TEXT[goal]} adds {len(added)} pair(s) {fmt_pairs(added, lab)}."
        ),
    )
    ss.rel_challenge = None


# --------------------------------------------------------------------------- #
# Rendering helpers                                                           #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Highlight:
    """Pairs to highlight in the adjacency matrix and the graph."""

    present: Rel = frozenset()  # involved in the counterexample (amber)
    missing: Rel = frozenset()  # to change from 0 to 1 (red)
    remove: Rel = frozenset()  # to change from 1 to 0 (red)
    added: Rel = frozenset()  # just added by the challenge solution (red)


def cell_style(p: Pair, hl: Highlight) -> tuple[str, str, str] | None:
    """(label, background, text colour) of a highlighted cell, None otherwise."""
    if p in hl.missing:
        return "**0→1**", RED, WHITE
    if p in hl.remove:
        return "**1→0**", RED, WHITE
    if p in hl.present:
        return "**1**", AMBER, TEXT
    if p in hl.added:
        return "**1**", RED, WHITE
    return None


def cell_css(i: int, j: int, background: str, text: str) -> str:
    sel = f".st-key-rel_cell_{i}_{j} button"
    return (
        f"{sel} {{background-color: {background} !important; border-color: {background} !important;}}\n"
        f"{sel}:hover {{filter: brightness(1.1);}}\n"
        f"{sel} * {{color: {text} !important;}}\n"
    )


# The matrix is built from rows of fixed-width elements rather than st.columns,
# whose columns have a minimum width that makes 8 + 1 of them overflow.
CELL_WIDTH = 34  # pixels
MATRIX_CSS = """
[class*="st-key-rel_cell_"] button {
  padding: 0 !important; min-width: 0 !important; min-height: 2rem;
}
"""


def matrix_row():
    return st.container(
        horizontal=True, gap="xxsmall", vertical_alignment="center", wrap=False
    )


def render_matrix(r: Rel, n: int, lab: list[str], hl: Highlight) -> None:
    css: list[str] = [MATRIX_CSS]
    # Labels as wide as the cells and centred, so that each one sits right above
    # (or beside) its cells.
    with matrix_row():
        st.markdown(":gray[a \\\\ b]", width=CELL_WIDTH, text_alignment="center")
        for j in range(n):
            st.markdown(f"**{lab[j]}**", width=CELL_WIDTH, text_alignment="center")
    for i in range(n):
        row = matrix_row()
        row.markdown(f"**{lab[i]}**", width=CELL_WIDTH, text_alignment="center")
        for j in range(n):
            p = (i, j)
            styled = cell_style(p, hl)
            if styled is None:
                label = "1" if p in r else ":gray[0]"
            else:
                label, background, text = styled
                css.append(cell_css(i, j, background, text))
            row.button(
                label,
                key=f"rel_cell_{i}_{j}",
                type="primary" if p in r else "secondary",
                on_click=toggle_cell,
                args=(i, j),
                width=CELL_WIDTH,
                help=f"{lab[i]} R {lab[j]}",
            )
    st.html("<style>\n" + "".join(css) + "</style>")


def to_dot(r: Rel, n: int, lab: list[str], hl: Highlight, fill: dict[int, str]) -> str:
    radius = 0.6 + 0.3 * n  # nodes pinned on a circle, so the layout never jumps
    body: list[str] = []
    for i in range(n):
        angle = math.pi / 2 - 2 * math.pi * i / n
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        body.append(
            f'{i} [label={dot_quote(lab[i])}, pos="{x:.2f},{y:.2f}!", '
            f'fillcolor="{fill.get(i, ACCENT_LIGHT)}"];'
        )

    def style(p: Pair) -> str:
        if p in hl.missing:
            return f'color="{RED}", penwidth=2.2, style=dashed'
        if p in hl.remove:
            return f'color="{RED}", penwidth=2.6'
        if p in hl.present:
            return f'color="{AMBER}", penwidth=2.6'
        if p in hl.added:
            return f'color="{RED}", penwidth=2.6'
        return ""

    drawn: set[Pair] = set()
    for a, b in sorted(r | hl.missing):
        if (a, b) in drawn:
            continue
        attrs = style((a, b))
        back = (b, a)
        # Merge a ⇄ b into a single double-headed arrow when both look the same.
        if a != b and (a, b) in r and back in r and style(back) == attrs:
            drawn.add(back)
            attrs = ", ".join(x for x in (attrs, "dir=both") if x)
        body.append(f"{a} -> {b} [{attrs}];")
    return dot_document(
        body,
        graph="layout=neato, splines=true, outputorder=edgesfirst",
        node="width=0.45",
    )


def matrix_df(
    rel: Rel, n: int, lab: list[str], highlight: Rel = frozenset(), colour: str = "red"
) -> pd.DataFrame:
    def cell(p: Pair) -> str:
        if p in highlight:
            return f":{colour}-background[**1**]"
        return "1" if p in rel else ":gray[0]"

    return pd.DataFrame(
        [[cell((i, j)) for j in range(n)] for i in range(n)], index=lab, columns=lab
    )


def join_words(words: list[str]) -> str:
    if len(words) <= 2:
        return " and ".join(words)
    return ", ".join(words[:-1]) + " and " + words[-1]


# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

locked = ss.rel_challenge is not None

with st.sidebar:
    st.header("The set A")
    st.slider(
        "Number of elements",
        1,
        MAX_N,
        key="rel_n",
        on_change=on_n_change,
        disabled=locked,
        persist_state="session",
    )
    st.segmented_control(
        "Element names", LABEL_MODES, key="rel_label_mode", persist_state="session"
    )
    if ss.rel_label_mode == "Custom":
        st.text_input(
            "Names, separated by commas",
            key="rel_custom_labels",
            placeholder="Ana, Ben, Carlos",
            persist_state="session",
        )

    st.header("The relation R")
    row = preset_picker(PRESETS, key="rel_preset", on_load=load_preset, disabled=locked)
    row.button(
        "Clear", icon=":material/delete:", on_click=clear_relation, disabled=locked
    )
    row.button(
        "Random", icon=":material/casino:", on_click=randomize_relation, disabled=locked
    )
    if locked:
        st.caption(
            "Finish or stop the challenge to change the set or load another relation."
        )

    st.divider()
    predict_toggle(
        "rel_predict",
        help="Hide the properties of each new relation until you've guessed which ones hold.",
    )


# --------------------------------------------------------------------------- #
# Main page                                                                   #
# --------------------------------------------------------------------------- #

n: int = ss.rel_n
R: Rel = ss.rel_R
lab = make_labels(n, ss.rel_label_mode, ss.rel_custom_labels)

props = {p: witnesses(p, R, n, lab) for p in PROPS}
holds = {p: not ws for p, ws in props.items()}
revealed = not ss.rel_predict or ss.rel_checked_rev == ss.rel_rev

hl = Highlight(added=ss.rel_added)
if revealed and ss.rel_focus is not None and props[ss.rel_focus]:
    ws = props[ss.rel_focus]
    w = ws[ss.rel_wit_idx % len(ws)]
    hl = Highlight(
        present=w.present, missing=w.missing, remove=w.remove, added=ss.rel_added
    )

is_equivalence = holds["Reflexive"] and holds["Symmetric"] and holds["Transitive"]
classes = equivalence_classes(R, n) if is_equivalence else []
node_fill = (
    {i: pastel(k) for k, cls in enumerate(classes) for i in cls} if revealed else {}
)

header(
    "Relation sandbox",
    "A relation R on a set A is a subset of A × A. Click a cell of the adjacency matrix to add or "
    "remove a pair: the cell in row a and column b is 1 when a R b.",
)
note(ss.rel_preset_note)

matrix_col, graph_col = st.columns([3, 2], gap="medium")  # the matrix needs the room
with matrix_col:
    st.subheader("Adjacency matrix")
    render_matrix(R, n, lab, hl)
with graph_col:
    st.subheader("Directed graph")
    show_graph(
        to_dot(R, n, lab, hl, node_fill),
        alt=f"Directed graph of R, with {n} vertices and {len(R)} arrows",
        engine="neato",
    )

st.caption(
    ":red[■] Red: pair to change to fix the property (**0→1** and dashed arrow: add it; "
    "**1→0**: remove it), or pair added by the challenge solution · "
    ":orange[■] Orange: pair involved in the counterexample"
)
st.markdown(
    f"`A = {{{', '.join(lab)}}}`  \n`R = {fmt_pairs(R, lab)}`, so |R| = {len(R)}"
)
if ss.rel_message:
    st.info(ss.rel_message, icon=":material/info:")

tab_props, tab_powers, tab_challenge = st.tabs(
    [
        ":material/fact_check: Properties",
        ":material/functions: Powers of R",
        ":material/emoji_events: Challenge",
    ]
)

# ----- Properties ---------------------------------------------------------- #
with tab_props:
    if not revealed:
        st.markdown(
            "**Predict first.** Which properties does R have? Select all that apply."
        )
        st.pills(
            "Your prediction",
            PROPS,
            selection_mode="multi",
            key="rel_guess",
            label_visibility="collapsed",
            persist_state="session",
        )
        st.button(
            "Check my prediction",
            type="primary",
            icon=":material/check:",
            on_click=check_prediction,
            args=(lab,),
        )
    else:
        if ss.rel_predict and ss.rel_guess_result:
            wrong = [p for p, (g, a) in ss.rel_guess_result.items() if g != a]
            if not wrong:
                st.success(
                    f"All {len(PROPS)} answers correct!", icon=":material/celebration:"
                )
            else:
                st.warning(
                    "  \n".join(
                        f"**{p}**: you said {'yes' if ss.rel_guess_result[p][0] else 'no'}, "
                        f"but the answer is {'yes' if ss.rel_guess_result[p][1] else 'no'}."
                        for p in wrong
                    ),
                    title=f"{len(PROPS) - len(wrong)}/{len(PROPS)} correct",
                )

        with st.container(horizontal=True, gap="small"):
            for prop in PROPS:
                ws = props[prop]
                with st.container(border=True, width=230, height="stretch"):
                    if not ws:
                        st.markdown(f":green[:material/check_circle:] **{prop}**")
                        st.caption(reason(prop, R))
                        continue
                    st.markdown(f":red[:material/cancel:] **{prop}**")
                    focused = ss.rel_focus == prop
                    idx = ss.rel_wit_idx % len(ws) if focused else 0
                    st.caption(f"Counterexample: {ws[idx].text}")
                    with st.container(horizontal=True):
                        st.button(
                            "Hide" if focused else "Show",
                            key=f"rel_show_{prop}",
                            icon=":material/visibility_off:"
                            if focused
                            else ":material/visibility:",
                            type="tertiary",
                            on_click=toggle_focus,
                            args=(prop,),
                        )
                        if focused and len(ws) > 1:
                            st.button(
                                f"Next ({idx + 1}/{len(ws)})",
                                key=f"rel_next_{prop}",
                                icon=":material/arrow_forward:",
                                type="tertiary",
                                on_click=next_witness,
                            )

        st.subheader("What kind of relation is R?")
        eq_missing = [
            p.lower() for p in ("Reflexive", "Symmetric", "Transitive") if not holds[p]
        ]
        po_missing = [
            p.lower()
            for p in ("Reflexive", "Antisymmetric", "Transitive")
            if not holds[p]
        ]

        if not eq_missing:
            st.success(
                f"R is an **equivalence relation**. Its {len(classes)} equivalence class(es) "
                "partition A (they match the node colours in the graph):",
                icon=":material/category:",
            )
            st.markdown(
                "  \n".join(
                    f"[{lab[min(c)]}] = {{{', '.join(lab[i] for i in sorted(c))}}}"
                    for c in classes
                )
            )
        if not po_missing:
            incomparable = next(
                (
                    (a, b)
                    for a in range(n)
                    for b in range(a + 1, n)
                    if (a, b) not in R and (b, a) not in R
                ),
                None,
            )
            if incomparable is None:
                st.success(
                    "R is a **total order**: any two elements are comparable.",
                    icon=":material/sort:",
                )
            else:
                a, b = incomparable
                st.success(
                    f"R is a **partial order**, but not a total one: {lab[a]} and {lab[b]} are incomparable.",
                    icon=":material/account_tree:",
                )
        if eq_missing and po_missing:
            st.info(
                f"R is neither an equivalence relation (it is not {join_words(eq_missing)}) "
                f"nor a partial order (it is not {join_words(po_missing)})."
            )
        elif eq_missing:
            st.caption(
                f"Not an equivalence relation: it is not {join_words(eq_missing)}."
            )
        elif po_missing:
            st.caption(f"Not a partial order: it is not {join_words(po_missing)}.")

# ----- Powers -------------------------------------------------------------- #
with tab_powers:
    st.markdown(
        "Powers are defined by $R^1 = R$ and $R^n = R \\circ R^{n-1}$, so $a \\, R^n \\, b$ means "
        "that there is a path of length $n$ from $a$ to $b$. "
        "**R is transitive if and only if $R \\circ R \\subseteq R$.**"
    )
    extra = compose(R, R) - R
    if extra:
        st.warning(
            f"These pairs are in R∘R but not in R: {fmt_pairs(extra, lab)}.",
            title="R∘R ⊄ R, so R is not transitive",
        )
    else:
        st.success("R∘R ⊆ R, so R is transitive.", icon=":material/check_circle:")

    k = st.slider("Power k", 1, MAX_N, 2, key="rel_power_k", persist_state="session")
    rk = power(R, k)
    union = R
    for i in range(2, k + 1):
        union = union | power(R, i)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("$R$")
        st.table(matrix_df(R, n, lab), alt="Adjacency matrix of R")
    with c2:
        st.markdown(f"$R^{{{k}}}$")
        st.table(
            matrix_df(rk, n, lab, rk - R, "red"),
            alt=f"Adjacency matrix of R to the power {k}",
        )
    with c3:
        st.markdown(f"$R \\cup R^2 \\cup \\dots \\cup R^{{{k}}}$" if k > 1 else "$R$")
        st.table(
            matrix_df(union, n, lab, union - R, "green"),
            alt=f"Union of the powers of R up to {k}",
        )
    st.caption(
        "Pairs that are not in R are highlighted. Once k ≥ |A|, the union stops changing: "
        "it is the transitive closure of R."
    )

# ----- Challenge ----------------------------------------------------------- #
with tab_challenge:
    st.markdown(
        "Make R have the target property **by only adding pairs, and as few as possible**. "
        "Edit the adjacency matrix, then read the feedback below."
    )
    st.segmented_control(
        "Target",
        list(GOALS),
        key="rel_challenge_goal",
        disabled=locked,
        persist_state="session",
    )
    challenge = ss.rel_challenge
    if challenge is None:
        with st.container(horizontal=True):
            st.button(
                "Start from the current relation",
                type="primary",
                icon=":material/play_arrow:",
                on_click=start_challenge,
                args=(False,),
            )
            st.button(
                "Start from a random relation",
                icon=":material/casino:",
                on_click=start_challenge,
                args=(True,),
            )
    else:
        goal, start = challenge["goal"], challenge["start"]
        target = GOALS[goal](start, n)
        removed = start - R
        st.caption(
            f"Goal: make R {GOAL_TEXT[goal]}. Starting relation: {fmt_pairs(start, lab)}."
        )
        if removed:
            st.error(
                f"Only additions are allowed. Put these pairs back: {fmt_pairs(removed, lab)}."
            )
        elif GOALS[goal](R, n) == R:  # R has the property
            unneeded = R - target
            if unneeded:
                st.warning(
                    f"R is {GOAL_TEXT[goal]}, but these pairs were not needed: "
                    f"{fmt_pairs(unneeded, lab)}. Remove them.",
                    title="Almost there",
                )
            else:
                st.success(
                    f"R is {GOAL_TEXT[goal]} and you added the minimum: "
                    f"{len(target - start)} pair(s).",
                    title="Well done!",
                    icon=":material/celebration:",
                )
        else:
            st.info(
                f"R is not {GOAL_TEXT[goal]} yet: at least {len(target - R)} more pair(s) are needed. "
                "The Properties tab shows what is still wrong."
            )
        with st.container(horizontal=True):
            st.button(
                "Show solution",
                icon=":material/lightbulb:",
                on_click=show_solution,
                args=(lab,),
            )
            st.button("Stop challenge", icon=":material/stop:", on_click=stop_challenge)
