"""Decision trees for the product rule (and the division rule).

Each counting problem is a sequence of decisions. The tree has one level per
decision, and the outcomes are its leaves: when every node of a level has the
same number of branches, the number of leaves is the product of these numbers.

A page of the discrete maths app (app.py).
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass, field

import pandas as pd
import streamlit as st

from common import (
    ACCENT,
    GREY,
    LIGHT_GREY,
    dot_document,
    dot_quote,
    header,
    note,
    pastel,
    predict_toggle,
    show_graph,
    stepper,
)

Outcome = tuple[str, ...]

MAX_DRAWN_LEAVES = 100
MAX_CUSTOM_LEVELS = 4
MAX_CUSTOM_OPTIONS = 8


# --------------------------------------------------------------------------- #
# Scenarios                                                                   #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Scenario:
    question: str
    stages: tuple[str, ...]  # name of each decision
    options: Callable[[Outcome], list[str]]  # choices available after a given prefix
    note: str
    # Outcomes with the same key count as one (division rule), if given.
    group: Callable[[Outcome], Hashable] | None = None
    group_toggle: str = ""


def fixed_options(*lists: list[str]) -> Callable[[Outcome], list[str]]:
    """The same choices at a level, whatever was chosen before."""
    return lambda prefix: lists[len(prefix)]


def without_repeats(pool: list[str]) -> Callable[[Outcome], list[str]]:
    """Choose from a pool, never reusing an earlier choice."""
    return lambda prefix: [x for x in pool if x not in prefix]


def unordered(t: Outcome) -> Hashable:
    return tuple(sorted(t))


def rotation_class(t: Outcome) -> Hashable:
    """Seatings around a round table, up to rotation: start from the smallest name."""
    i = t.index(min(t))
    return t[i:] + t[:i]


def increasing(pool: list[str]) -> Callable[[Outcome], list[str]]:
    return lambda prefix: [x for x in pool if not prefix or x > prefix[-1]]


SCENARIOS: dict[str, Scenario] = {
    "Meal": Scenario(
        "How many different meals with a starter, a main course and a dessert?",
        ("Starter", "Main", "Dessert"),
        fixed_options(["Salad", "Soup", "Pasta"], ["Fish", "Meat"], ["Cake", "Fruit"]),
        "The example from the notes, with three courses. Each choice is independent of the "
        "previous ones, so every level has the same number of branches.",
    ),
    "Functions": Scenario(
        "How many functions are there from {1, 2, 3} to {a, b}?",
        ("f(1)", "f(2)", "f(3)"),
        fixed_options(["a", "b"], ["a", "b"], ["a", "b"]),
        "Example from the notes: a function is a choice of image for each element of the "
        "domain. Each leaf is one function, written as (f(1), f(2), f(3)).",
    ),
    "Podium": Scenario(
        "In a race with 4 runners A, B, C, D, how many possible podiums (gold, silver, bronze)?",
        ("Gold", "Silver", "Bronze"),
        without_repeats(["A", "B", "C", "D"]),
        "The available choices depend on the previous ones (a runner can't win two medals), "
        "but their *number* doesn't: the product rule still applies.",
    ),
    "Committee": Scenario(
        "How many ways to choose a committee of 2 people among A, B, C, D?",
        ("First pick", "Second pick"),
        without_repeats(["A", "B", "C", "D"]),
        "The tree counts ordered picks, but (A, B) and (B, A) are the same committee. "
        "Turn on the division rule to group them.",
        group=unordered,
        group_toggle="Count committees: picks with the same people are the same committee",
    ),
    "Round table": Scenario(
        "How many ways to seat A, B, C, D around a round table, where two seatings are the "
        "same when everyone has the same left and right neighbours?",
        ("Seat 1", "Seat 2", "Seat 3", "Seat 4"),
        without_repeats(["A", "B", "C", "D"]),
        "Example from the notes. Rotating everyone by one seat gives the same seating: "
        "turn on the division rule to group seatings that only differ by a rotation.",
        group=rotation_class,
        group_toggle="Count seatings up to rotation",
    ),
    "Increasing pairs (trap)": Scenario(
        "How many pairs of digits from 1, 2, 3, 4 with the second larger than the first?",
        ("First digit", "Second digit"),
        increasing(["1", "2", "3", "4"]),
        "The number of branches now depends on the first choice, and the branch after 4 is "
        "a dead end: the product rule doesn't apply, but you can still add up the leaves "
        "(sum rule). Compare with the committee example!",
    ),
    "Unordered dice (trap)": Scenario(
        "Two 3-sided dice are rolled together. How many different results, "
        "if the order of the dice doesn't matter?",
        ("First die", "Second die"),
        fixed_options(["1", "2", "3"], ["1", "2", "3"]),
        "Turn on the division rule: (1, 2) and (2, 1) are the same result, but (1, 1) is "
        "alone in its group. The groups don't all have the same size, so dividing 9 by 2 "
        "can't work.",
        group=unordered,
        group_toggle="Count results up to order",
    ),
}


# --------------------------------------------------------------------------- #
# Trees                                                                       #
# --------------------------------------------------------------------------- #


@dataclass
class Node:
    path: Outcome
    children: list[Node] = field(default_factory=list)


def build_tree(
    options: Callable[[Outcome], list[str]], depth: int, path: Outcome = ()
) -> Node:
    node = Node(path)
    if len(path) < depth:
        node.children = [build_tree(options, depth, path + (o,)) for o in options(path)]
    return node


def nodes_at(node: Node, depth: int) -> list[Node]:
    if len(node.path) == depth:
        return [node]
    return [n for child in node.children for n in nodes_at(child, depth)]


def count_leaves(node: Node, depth: int) -> int:
    if len(node.path) == depth:
        return 1
    return sum(count_leaves(child, depth) for child in node.children)


def fmt_outcome(t: Outcome) -> str:
    return "(" + ", ".join(t) + ")"


def tree_dot(root: Node, shown: int, depth: int, fill: dict[Outcome, str]) -> str:
    body: list[str] = []
    ids: dict[Outcome, str] = {}

    def visit(node: Node) -> None:
        nid = ids.setdefault(node.path, f"n{len(ids)}")
        d = len(node.path)
        if d == 0:
            attrs = f'shape=point, width=0.12, color="{ACCENT}"'
        elif d < depth and not node.children:  # dead end
            attrs = (
                f'label={dot_quote(fmt_outcome(node.path) + "  ✗")}, fillcolor="{LIGHT_GREY}", '
                f'color="{GREY}", fontcolor="{GREY}", style="rounded,filled,dashed"'
            )
        elif d == shown:
            attrs = f"label={dot_quote(fmt_outcome(node.path))}"
            if node.path in fill:
                attrs += f', fillcolor="{fill[node.path]}"'
        else:
            attrs = f'shape=point, width=0.08, color="{ACCENT}"'
        body.append(f"{nid} [{attrs}];")
        if d >= shown:
            return
        for child in node.children:
            visit(child)
            body.append(
                f"{nid} -> {ids[child.path]} [label={dot_quote(child.path[-1])}];"
            )

    visit(root)
    return dot_document(
        body,
        graph="rankdir=LR, nodesep=0.06, ranksep=0.7",
        node='shape=box, style="rounded,filled", fontsize=11, height=0.22, margin="0.06,0.02"',
        edge="arrowsize=0.5",
    )


# --------------------------------------------------------------------------- #
# State                                                                       #
# --------------------------------------------------------------------------- #

ss = st.session_state
ss.setdefault("tree_checked", {})  # problem signature -> guess


def check_guess(sig: str) -> None:
    ss.tree_checked = {**ss.tree_checked, sig: ss.get(f"tree_guess_{sig}")}


# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Problem")
    choice = st.selectbox(
        "Example", [*SCENARIOS, "Custom"], key="tree_scenario", persist_state="session"
    )

    if choice == "Custom":
        n_levels = st.number_input(
            "Number of decisions",
            1,
            MAX_CUSTOM_LEVELS,
            2,
            key="tree_custom_levels",
            persist_state="session",
        )
        stage_options: list[list[str]] = []
        for i in range(n_levels):
            raw = st.text_input(
                f"Choices for decision {i + 1}",
                value="A, B, C",
                key=f"tree_custom_opts_{i}",
                help="Separate the choices with commas.",
                persist_state="session",
            )
            opts = list(dict.fromkeys(s.strip() for s in raw.split(",") if s.strip()))
            stage_options.append(opts[:MAX_CUSTOM_OPTIONS])
        no_repeats = st.toggle(
            "No repeats (a choice can't be reused)",
            key="tree_custom_norepeat",
            persist_state="session",
        )
        order_free = st.toggle(
            "Order doesn't matter (enables the division rule)",
            key="tree_custom_unordered",
            persist_state="session",
        )

        def custom_options(prefix: Outcome) -> list[str]:
            opts = stage_options[len(prefix)]
            return [o for o in opts if o not in prefix] if no_repeats else opts

        scenario = Scenario(
            "How many outcomes?",
            tuple(f"Decision {i + 1}" for i in range(n_levels)),
            custom_options,
            f"At most {MAX_CUSTOM_OPTIONS} choices per decision.",
            group=unordered if order_free else None,
            group_toggle="Count outcomes up to order",
        )
        sig = f"custom|{stage_options}|{no_repeats}|{order_free}"
    else:
        scenario = SCENARIOS[choice]
        sig = choice

    st.divider()
    predict = predict_toggle(
        "tree_predict", help="Hide the count until you've given your answer."
    )

depth = len(scenario.stages)

# --------------------------------------------------------------------------- #
# Main page                                                                   #
# --------------------------------------------------------------------------- #

header(
    "Counting with decision trees",
    "Each level of the tree is one decision, each branch one possible choice, and each "
    "leaf one outcome. Counting outcomes means counting leaves.",
)
st.subheader(scenario.question)
note(scenario.note)

if not scenario.options(()):
    st.error("Give at least one choice for the first decision.")
    st.stop()

root = build_tree(scenario.options, depth)
leaves = [n.path for n in nodes_at(root, depth)]

use_division = False
if scenario.group is not None:
    use_division = st.toggle(
        f"Division rule: {scenario.group_toggle}",
        key=f"tree_division_{sig}",
        persist_state="session",
    )
sig_full = f"{sig}|{use_division}"

groups: dict[Hashable, list[Outcome]] = {}
if use_division:
    for leaf in leaves:
        groups.setdefault(scenario.group(leaf), []).append(leaf)
fill = {
    leaf: pastel(k) for k, members in enumerate(groups.values()) for leaf in members
}

shown = stepper(
    "Decisions shown",
    key=f"tree_shown_{sig}",
    maximum=depth,
    next_label="Next decision",
    help="Build the tree one decision at a time.",
)

tree_col, count_col = st.columns([3, 2], gap="large")

# ----- Tree ---------------------------------------------------------------- #
with tree_col:
    n_drawn = len(nodes_at(root, shown))
    if n_drawn > MAX_DRAWN_LEAVES:
        st.warning(
            f"The tree has {n_drawn} branches at this level: too many to draw. "
            "Show fewer decisions or use fewer choices.",
            icon=":material/warning:",
        )
    else:
        show_graph(
            tree_dot(root, shown, depth, fill),
            alt=f"Decision tree with {shown} level(s) and {n_drawn} node(s) at the last level",
        )
    if use_division:
        st.caption("Outcomes of the same colour count as one.")

# ----- Counting --------------------------------------------------------------- #
with count_col:
    st.markdown("**Branches per decision**")
    rows = []
    factors: list[int] = []
    for d in range(depth):
        branching = sorted({len(n.children) for n in nodes_at(root, d)})
        same = len(branching) == 1
        if same:
            factors.append(branching[0])
        rows.append(
            {
                "Decision": scenario.stages[d],
                "Branches per node": " or ".join(map(str, branching))
                if branching
                else "–",
                "Same for every node?": "✅" if same else "❌",
            }
        )
    st.dataframe(
        pd.DataFrame(rows), hide_index=True, alt="Number of branches at each decision"
    )

    revealed = not predict or sig_full in ss.tree_checked
    if not revealed:
        st.markdown(
            "**Predict first.** How many different outcomes are there"
            + (" once equivalent ones are grouped?" if use_division else "?")
        )
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.number_input(
                "Your answer",
                min_value=0,
                step=1,
                key=f"tree_guess_{sig_full}",
                persist_state="session",
            )
            st.button(
                "Check",
                type="primary",
                on_click=check_guess,
                args=(sig_full,),
                key="tree_check",
            )
    else:
        n_leaves = len(leaves)
        answer = n_leaves
        product_ok = len(factors) == depth

        st.markdown("**Count**")
        if product_ok:
            prod = " \\times ".join(map(str, factors)) if factors else "1"
            st.markdown(
                "Every node of a level has the same number of branches, so by the "
                "**product rule**:"
            )
            st.latex(f"{prod} = {n_leaves}" if depth > 1 else f"{n_leaves}")
        else:
            first = [count_leaves(child, depth) for child in root.children]
            st.markdown(
                "The number of branches **varies** from node to node, so the product rule "
                "doesn't apply. Count the leaves under each first choice and add them up "
                "(**sum rule**):"
            )
            st.latex(" + ".join(map(str, first)) + f" = {n_leaves}")

        if use_division:
            answer = len(groups)
            sizes = sorted({len(members) for members in groups.values()})
            if len(sizes) == 1:
                d = sizes[0]
                st.markdown(
                    f"Each group contains exactly **{d}** outcomes, so by the **division rule**:"
                )
                num = (
                    " \\times ".join(map(str, factors))
                    if product_ok and depth > 1
                    else str(n_leaves)
                )
                st.latex(f"\\frac{{{num}}}{{{d}}} = {answer}")
            else:
                st.warning(
                    f"The groups have different sizes ({', '.join(map(str, sizes))}), so the "
                    f"division rule doesn't apply: {n_leaves} / {sizes[-1]} isn't the answer. "
                    f"Counting the groups directly gives **{answer}**.",
                    icon=":material/warning:",
                )
            with st.expander(f"The {len(groups)} groups"):
                st.markdown(
                    "  \n".join(
                        " = ".join(fmt_outcome(t) for t in members)
                        for members in groups.values()
                    )
                )

        if predict:
            guess = ss.tree_checked.get(sig_full)
            if guess == answer:
                st.success(
                    f"Your answer, {guess}, is correct!", icon=":material/celebration:"
                )
            else:
                st.error(
                    f"Your answer was {guess}; the correct count is {answer}.",
                    icon=":material/close:",
                )

        st.metric("Number of outcomes", answer, border=True)
