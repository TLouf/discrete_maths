"""Hasse diagrams: simplify the graph of a partial order step by step.

0. full directed graph of the relation, 1. without self-loops, 2. without
transitive edges, 3. Hasse diagram (no arrowheads). The nodes keep their Hasse
diagram position at every step, so only the edges change. A subset chosen in the
sidebar gets its maximal, minimal, greatest and least elements highlighted.
"""

import streamlit as st

from common import (
    ACCENT,
    AMBER,
    GREEN,
    GREY,
    RED,
    dot_document,
    dot_quote,
    header,
    show_graph,
    stepper,
)

POSETS: dict[str, dict] = {
    "Subset inclusion on P({a,b,c})": {
        "elements": [
            frozenset(),
            frozenset("a"),
            frozenset("b"),
            frozenset("c"),
            frozenset("ab"),
            frozenset("ac"),
            frozenset("bc"),
            frozenset("abc"),
        ],
        "relation": lambda a, b: a <= b,
        "label": lambda s: "{" + ",".join(sorted(s)) + "}" if s else "∅",
    },
    "Divisibility on {1,2,3,4,6,12}": {
        "elements": [1, 2, 3, 4, 6, 12],
        "relation": lambda a, b: b % a == 0,
        "label": str,
    },
    "Divisibility on {1,2,3,6,12,18,36}": {
        "elements": [1, 2, 3, 6, 12, 18, 36],
        "relation": lambda a, b: b % a == 0,
        "label": str,
    },
    "Divisibility on {1,2,3,5,6,10,15,30}": {
        "elements": [1, 2, 3, 5, 6, 10, 15, 30],
        "relation": lambda a, b: b % a == 0,
        "label": str,
    },
}

# (icon, title, explanation) for each step of the simplification.
STEPS = [
    (
        ":material/hub:",
        "Step 0 — Full directed graph",
        r"""Every pair $(a, b)$ with $a \preceq b$ is drawn as an arrow from $a$ to $b$.
This includes **self-loops** ($a \to a$, reflexivity) and **transitive shortcuts**
($a \to c$ when $a \to b \to c$ already exists), which makes the graph complete but very
cluttered. The elements are already placed in levels, so that every other arrow points upward.

The dashed loops are the next to go.""",
    ),
    (
        ":material/remove_circle:",
        "Step 1 — Remove self-loops",
        r"""**Reflexivity** ($a \preceq a$) is an axiom of partial orders: it holds for every
element by definition. Drawing $a \to a$ adds clutter without information, so we remove
all self-loops.

The dashed transitive edges are the next to go.""",
    ),
    (
        ":material/auto_fix:",
        "Step 2 — Remove transitive edges",
        r"""**Transitivity** says: if $a \preceq b$ and $b \preceq c$, then $a \preceq c$.
The edge $a \to c$ is therefore *implied* by the path $a \to b \to c$, so we remove every
edge $a \to c$ for which an intermediate $b$ exists with $a \to b$ and $b \to c$.

Only the non-redundant relations remain, and they all point upward.""",
    ),
    (
        ":material/align_vertical_bottom:",
        "Step 3 — Hasse diagram",
        r"""If $a \prec b$, then $b$ is drawn **above** $a$. Because all edges point upward,
arrowheads are conventionally omitted: the direction is implicit from the vertical position.
This is the **Hasse diagram** of the poset.

The result is a clean picture of the partial order that immediately reveals its structure:
chains, antichains, greatest/least elements, and the non-redundant relations at a glance.""",
    ),
]
LAST_STEP = len(STEPS) - 1

X_GAP, Y_GAP = 1.3, 1.1  # inches between nodes of a level, and between levels
UPPER_FILL = AMBER + "99"  # maximal: semi-transparent so the labels stay readable
LOWER_FILL = GREEN + "66"  # minimal
FADING = RED + "aa"  # edges removed at the next step

# --------------------------------------------------------------------------- #
# Order computations                                                          #
# --------------------------------------------------------------------------- #


def order_structure(name: str):
    """Labels, ⪯ matrix, covering pairs and Hasse level of each element."""
    poset = POSETS[name]
    elements, relation = poset["elements"], poset["relation"]
    n = len(elements)
    le = [[relation(a, b) for b in elements] for a in elements]
    lt = [[le[i][j] and i != j for j in range(n)] for i in range(n)]
    covers = {
        (i, j)
        for i in range(n)
        for j in range(n)
        if lt[i][j] and not any(lt[i][k] and lt[k][j] for k in range(n))
    }
    # Level = length of the longest chain below. Sorting by the size of the down-set
    # visits every element after all the elements below it.
    level = [0] * n
    for j in sorted(range(n), key=lambda j: sum(le[i][j] for i in range(n))):
        level[j] = max((level[i] + 1 for i in range(n) if lt[i][j]), default=0)
    labels = [poset["label"](e) for e in elements]
    return labels, le, covers, level


def positions(level: list[int]) -> list[tuple[float, float]]:
    """Hasse layout: one row per level, nodes of a row spread around x = 0."""
    pos = [(0.0, 0.0)] * len(level)
    for lv in set(level):
        row = [i for i, l in enumerate(level) if l == lv]
        for k, i in enumerate(row):
            pos[i] = ((k - (len(row) - 1) / 2) * X_GAP, lv * Y_GAP)
    return pos


def extremal_roles(subset: list[int], le) -> dict[int, set[str]]:
    """Roles of each element of the subset: maximal, minimal, greatest, least."""
    roles = {}
    for m in subset:
        roles[m] = {
            role
            for role, holds in (
                ("maximal", not any(le[m][s] and s != m for s in subset)),
                ("minimal", not any(le[s][m] and s != m for s in subset)),
                ("greatest", all(le[s][m] for s in subset)),
                ("least", all(le[m][s] for s in subset)),
            )
            if holds
        }
    return roles


# --------------------------------------------------------------------------- #
# Drawing                                                                     #
# --------------------------------------------------------------------------- #


def node_style(i: int, roles: dict[int, set[str]]) -> str:
    if not roles:  # no subset chosen
        return ""
    if i not in roles:
        return f', fillcolor=white, color="{GREY}", fontcolor="{GREY}"'
    r = roles[i]
    attrs = f', penwidth=2.5, color="{ACCENT}"'
    if {"maximal", "minimal"} <= r:
        attrs += f', style=wedged, fillcolor="{UPPER_FILL}:{LOWER_FILL}"'
    elif "maximal" in r:
        attrs += f', fillcolor="{UPPER_FILL}"'
    elif "minimal" in r:
        attrs += f', fillcolor="{LOWER_FILL}"'
    if r & {"greatest", "least"}:
        attrs += ", peripheries=2"
    return attrs


def hasse_dot(labels, le, covers, level, step: int, roles) -> str:
    body = []
    for i, (x, y) in enumerate(positions(level)):
        body.append(
            f'n{i} [label={dot_quote(labels[i])}, pos="{x:.2f},{y:.2f}!"{node_style(i, roles)}];'
        )
    for i in range(len(labels)):
        for j in range(len(labels)):
            if not le[i][j]:
                continue
            # Step at which this edge disappears (covering edges stay).
            removed_at = 1 if i == j else LAST_STEP + 1 if (i, j) in covers else 2
            if step >= removed_at:
                continue
            fading = (
                f' [style=dashed, color="{FADING}"]' if step == removed_at - 1 else ""
            )
            body.append(f"n{i} -> n{j}{fading};")
    return dot_document(
        body, graph="splines=true", edge="dir=none" if step == LAST_STEP else ""
    )


def coloured(text: str, colour: str) -> str:
    return f':color[{text}]{{foreground="{colour}"}}'


# --------------------------------------------------------------------------- #
# State                                                                       #
# --------------------------------------------------------------------------- #

ss = st.session_state
ss.setdefault("hasse_poset", next(iter(POSETS)))
ss.setdefault("hasse_subset", [])


def clear_subset() -> None:
    ss.hasse_subset = []


# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Poset")
    st.selectbox(
        "Partial order",
        list(POSETS),
        key="hasse_poset",
        on_change=clear_subset,
        persist_state="session",
    )
    labels, le, covers, level = order_structure(ss.hasse_poset)

    st.header("Subset")
    st.pills(
        "Elements of the subset S",
        labels,
        selection_mode="multi",
        key="hasse_subset",
        persist_state="session",
        help="Pick elements to highlight the extremal elements of the subset.",
    )
    st.button(
        "Clear subset",
        icon=":material/clear:",
        on_click=clear_subset,
        key="hasse_clear",
        disabled=not ss.hasse_subset,
        width="stretch",
    )

subset = sorted(labels.index(x) for x in ss.hasse_subset if x in labels)
roles = extremal_roles(subset, le)

# --------------------------------------------------------------------------- #
# Main area                                                                   #
# --------------------------------------------------------------------------- #

header(
    "Hasse diagrams",
    "Draw a partial order as a directed graph, then simplify it step by step into its "
    "Hasse diagram. Pick a subset in the sidebar to find its maximal, minimal, greatest "
    "and least elements.",
)

step = stepper(
    "Simplification step",
    key="hasse_step",
    maximum=LAST_STEP,
    next_label="Next step",
    help="Strip away self-loops, then transitive edges, then arrowheads.",
)

icon, title, explanation = STEPS[step]
st.subheader(title, icon=icon, anchor=False)
st.markdown(explanation)

graph_col, info_col = st.columns([2, 1], gap="medium")

with graph_col:
    show_graph(
        hasse_dot(labels, le, covers, level, step, roles),
        alt=f"Step {step} of the Hasse diagram construction for {ss.hasse_poset}",
        engine="neato",
    )
    if subset:
        st.caption(
            f"{coloured('**Amber**', AMBER)}: maximal in S · "
            f"{coloured('**green**', GREEN)}: minimal in S · "
            "half and half: both · double ring: greatest or least · "
            "grey: not in S."
        )

with info_col:
    with st.container(border=True):
        st.markdown("**Graph statistics**")
        n = len(labels)
        n_pairs = sum(map(sum, le))
        c1, c2 = st.columns(2)
        c1.metric("Elements", n)
        c2.metric("Hasse edges", len(covers))
        c3, c4 = st.columns(2)
        c3.metric("Self-loops", n, help="Removed in step 1")
        c4.metric(
            "Transitive edges", n_pairs - n - len(covers), help="Removed in step 2"
        )

    with st.container(border=True):
        st.markdown("**Subset analysis**")
        if not subset:
            st.caption(
                "Select elements with the pills in the sidebar to explore extremal elements."
            )
        else:
            st.markdown(f"S = {{ {', '.join(labels[i] for i in subset)} }}")
            for role, colour in (
                ("greatest", AMBER),
                ("maximal", AMBER),
                ("least", GREEN),
                ("minimal", GREEN),
            ):
                found = (
                    ", ".join(labels[i] for i in subset if role in roles[i]) or "*none*"
                )
                st.markdown(f"{coloured(f'**{role.capitalize()}**', colour)}: {found}")
            st.caption(
                "Greatest/least must be **in S** and comparable to all others. "
                "Maximal/minimal need only have no element strictly above/below them **in S**. "
                "The greatest (resp. least) element is always also maximal (resp. minimal)."
            )

    with st.expander("Definitions", icon=":material/menu_book:"):
        st.markdown(
            r"""
**Partial order** $(A, \preceq)$: reflexive, antisymmetric, transitive.

**Hasse diagram**: directed graph of non-redundant relations, drawn with
larger elements higher, arrows omitted.

| Element | Definition |
|---|---|
| **Maximal** $M$ | $M \preceq a \Rightarrow a = M$ |
| **Minimal** $m$ | $a \preceq m \Rightarrow a = m$ |
| **Greatest** $M^*$ | $\forall a \in S,\ a \preceq M^*$ |
| **Least** $m^*$ | $\forall a \in S,\ m^* \preceq a$ |

**Theorem:** The greatest element (if it exists) is unique and is also maximal.
The least element (if it exists) is unique and is also minimal.
            """
        )
