"""Recurrence unroller: compute, unroll and recurse through a linear recurrence relation.

Page of app.py. Recurrences have the form used in the notes,

    a_n = c_1 a_{n-1} + ... + c_k a_{n-k} + f(n),   with initial conditions a_0, ..., a_{k-1},

with integer coefficients and f(n) = 0, d, d·n or d·r^n.
"""

from __future__ import annotations

from dataclasses import dataclass

import altair as alt
import pandas as pd
import streamlit as st

from common import (
    ORANGE,
    dot_document,
    header,
    note,
    pastel,
    preset_picker,
    show_graph,
    stepper,
)

MAX_ORDER = 3
MAX_TERMS = 40
MAX_UNROLL_N = 25
MAX_TREE_N = 14
MAX_TREE_NODES = 150
F_KINDS = ["0", "d", "d·n", "d·rⁿ"]
SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


# --------------------------------------------------------------------------- #
# Recurrences                                                                 #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Recurrence:
    coefs: tuple[int, ...]  # c_1, ..., c_k
    initial: tuple[int, ...]  # a_0, ..., a_{k-1}
    f_kind: str = "0"
    d: int = 0
    r: int = 2

    @property
    def k(self) -> int:
        return len(self.coefs)

    def f(self, n: int) -> int:
        if self.f_kind == "d":
            return self.d
        if self.f_kind == "d·n":
            return self.d * n
        if self.f_kind == "d·rⁿ":
            return self.d * self.r**n
        return 0

    def terms(self, count: int) -> list[int]:
        a = list(self.initial[:count])
        for n in range(self.k, count):
            a.append(sum(c * a[n - i] for i, c in enumerate(self.coefs, 1)) + self.f(n))
        return a

    def f_term(self) -> tuple[int, str] | None:
        """f(n) as (coefficient, symbol) for display, None if f = 0."""
        if self.f_kind == "0" or self.d == 0:
            return None
        return self.d, {"d": "", "d·n": "n", "d·rⁿ": f"{self.r}^{{n}}"}[self.f_kind]


def combo(parts: list[tuple[int, str]]) -> str:
    """LaTeX of a sum of coef·symbol (empty symbol: a constant), skipping zeros."""
    out = ""
    for coef, sym in parts:
        if coef == 0:
            continue
        sign = "-" if coef < 0 else "+"
        mag = abs(coef)
        body = str(mag) if not sym else (sym if mag == 1 else f"{mag}\\,{sym}")
        out += (("-" if sign == "-" else "") if not out else f" {sign} ") + body
    return out or "0"


def recurrence_latex(rec: Recurrence) -> str:
    parts = [(c, f"a_{{n-{i}}}") for i, c in enumerate(rec.coefs, 1)]
    if (ft := rec.f_term()) is not None:
        parts.append(ft)
    initial = ", \\quad ".join(f"a_{{{i}}} = {v}" for i, v in enumerate(rec.initial))
    return f"a_n = {combo(parts)} \\quad (n \\geq {rec.k}), \\qquad {initial}"


def unroll(rec: Recurrence, n: int) -> list[tuple[dict[int, int], int]]:
    """Successive expressions of a_n: (coefficient of each a_j, constant), one per substitution."""
    coefs, const = {n: 1}, 0
    steps = [(dict(coefs), const)]
    while coefs and (top := max(coefs)) >= rec.k:
        alpha = coefs.pop(top)
        for i, c in enumerate(rec.coefs, 1):
            coefs[top - i] = coefs.get(top - i, 0) + alpha * c
        const += alpha * rec.f(top)
        coefs = {j: v for j, v in coefs.items() if v != 0}
        steps.append((dict(coefs), const))
    return steps


def naive_calls(rec: Recurrence, n: int) -> int:
    """Number of calls made by the naive recursive computation of a_n."""
    calls: dict[int, int] = {}
    for m in range(n + 1):
        calls[m] = (
            1
            if m < rec.k
            else 1 + sum(calls[m - i] for i, c in enumerate(rec.coefs, 1) if c)
        )
    return calls[n]


def needed_terms(rec: Recurrence, n: int) -> set[int]:
    """Indices of the terms the computation of a_n depends on (a_n included)."""
    seen, todo = set(), [n]
    while todo:
        m = todo.pop()
        if m in seen:
            continue
        seen.add(m)
        if m >= rec.k:
            todo += [m - i for i, c in enumerate(rec.coefs, 1) if c]
    return seen


def term_node(m: int) -> str:
    return f'label=<a<SUB>{m}</SUB>>, fillcolor="{pastel(m)}"'


def call_tree_dot(rec: Recurrence, n: int) -> str:
    """Every call of the naive recursion, as a tree (same term, same colour)."""
    body: list[str] = []

    def visit(m: int) -> str:
        nid = f"c{len(body)}"
        body.append(f"{nid} [{term_node(m)}];")
        if m >= rec.k:
            for i, c in enumerate(rec.coefs, 1):
                if c:
                    body.append(f"{nid} -> {visit(m - i)};")
        return nid

    visit(n)
    return dot_document(
        body,
        graph="nodesep=0.08, ranksep=0.35",
        node="width=0.42, fixedsize=true",
        edge="arrowsize=0.5",
    )


def memo_dag_dot(rec: Recurrence, n: int) -> str:
    """Each needed term once, with an arrow to each term it is computed from."""
    body = []
    for m in sorted(needed_terms(rec, n), reverse=True):
        body.append(f"t{m} [{term_node(m)}];")
        if m >= rec.k:
            body += [f"t{m} -> t{m - i};" for i, c in enumerate(rec.coefs, 1) if c]
    return dot_document(
        body,
        graph="ranksep=0.35",
        node="width=0.42, fixedsize=true",
        edge="arrowsize=0.5",
    )


# --------------------------------------------------------------------------- #
# Presets                                                                     #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Preset:
    rec: Recurrence
    note: str


PRESETS: dict[str, Preset] = {
    "Fibonacci numbers": Preset(
        Recurrence((1, 1), (0, 1)),
        "Unroll it: the coefficients that appear are themselves Fibonacci numbers. "
        "And look at how many calls the naive recursion makes!",
    ),
    "Powers of 2": Preset(
        Recurrence((2,), (1,)),
        "The recurrence version of aₙ = 2ⁿ, from the notes. Unrolling gives aₙ = 2ᵏ aₙ₋ₖ.",
    ),
    "Arithmetic progression": Preset(
        Recurrence((1,), (3,), "d", d=4),
        "aₙ = aₙ₋₁ + d: each substitution adds another d.",
    ),
    "Sum 0 + 1 + … + n": Preset(
        Recurrence((1,), (0,), "d·n", d=1),
        "aₙ = aₙ₋₁ + n adds up the integers: compare with n(n + 1)/2.",
    ),
    "Tower of Hanoi": Preset(
        Recurrence((2,), (0,), "d", d=1),
        "aₙ moves for n disks: move n − 1 disks away, the largest one, then the n − 1 disks back. "
        "Unrolling shows a geometric sum.",
    ),
    "Lucas numbers": Preset(
        Recurrence((1, 1), (2, 1)),
        "Same recurrence as Fibonacci, other initial conditions: a different sequence.",
    ),
    "aₙ = 3aₙ₋₁ − 2aₙ₋₂": Preset(
        Recurrence((3, -2), (0, 1)),
        "Characteristic roots 1 and 2: can you guess the closed formula from the terms?",
    ),
    "Repeated root: aₙ = 4aₙ₋₁ − 4aₙ₋₂": Preset(
        Recurrence((4, -4), (0, 1)),
        "The characteristic root 2 is repeated, so the closed formula involves n·2ⁿ.",
    ),
    "Alternating: aₙ = −2aₙ₋₁": Preset(
        Recurrence((-2,), (1,)),
        "A negative coefficient makes the sequence change sign at every step.",
    ),
    "Nonhomogeneous: aₙ = 2aₙ₋₁ + 3ⁿ": Preset(
        Recurrence((2,), (1,), "d·rⁿ", d=1, r=3),
        "The solution is a solution of the homogeneous part plus a particular solution.",
    ),
    "Tribonacci numbers": Preset(
        Recurrence((1, 1, 1), (0, 0, 1)),
        "A third-order recurrence: each term is the sum of the three previous ones.",
    ),
}


# --------------------------------------------------------------------------- #
# State                                                                       #
# --------------------------------------------------------------------------- #

ss = st.session_state


def load_preset() -> None:
    p = PRESETS[ss.rec_preset]
    rec = p.rec
    ss.rec_k = rec.k
    for i in range(MAX_ORDER):
        ss[f"rec_c{i + 1}"] = rec.coefs[i] if i < rec.k else 0
        ss[f"rec_a{i}"] = rec.initial[i] if i < rec.k else 0
    ss.rec_f, ss.rec_d, ss.rec_r = rec.f_kind, rec.d, rec.r
    ss.rec_note = f"**{ss.rec_preset}.** {p.note}"


def clear_note() -> None:
    ss.rec_note = None


if "rec_k" not in ss:
    ss.rec_preset = next(iter(PRESETS))
    load_preset()
ss.setdefault("rec_count", 15)


# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Recurrence")
    preset_picker(PRESETS, key="rec_preset", on_load=load_preset)

    st.segmented_control(
        "Order k",
        list(range(1, MAX_ORDER + 1)),
        key="rec_k",
        on_change=clear_note,
        persist_state="session",
    )
    k = ss.rec_k or 1

    st.markdown("Coefficients")
    for col, i in zip(st.columns(k), range(1, k + 1)):
        col.number_input(
            f"c{str(i).translate(SUB)}",
            -10,
            10,
            step=1,
            key=f"rec_c{i}",
            on_change=clear_note,
            persist_state="session",
        )
    st.markdown("Initial conditions")
    for col, i in zip(st.columns(k), range(k)):
        col.number_input(
            f"a{str(i).translate(SUB)}",
            -1000,
            1000,
            step=1,
            key=f"rec_a{i}",
            on_change=clear_note,
            persist_state="session",
        )

    st.segmented_control(
        "f(n)", F_KINDS, key="rec_f", on_change=clear_note, persist_state="session"
    )
    f_kind = ss.rec_f or "0"
    if f_kind != "0":
        cols = st.columns(2)
        cols[0].number_input(
            "d",
            -100,
            100,
            step=1,
            key="rec_d",
            on_change=clear_note,
            persist_state="session",
        )
        if f_kind == "d·rⁿ":
            cols[1].number_input(
                "r",
                -10,
                10,
                step=1,
                key="rec_r",
                on_change=clear_note,
                persist_state="session",
            )

    st.divider()
    st.slider("Number of terms", 5, MAX_TERMS, key="rec_count", persist_state="session")

rec = Recurrence(
    tuple(int(ss[f"rec_c{i}"]) for i in range(1, k + 1)),
    tuple(int(ss[f"rec_a{i}"]) for i in range(k)),
    f_kind,
    int(ss.rec_d),
    int(ss.rec_r),
)
count: int = ss.rec_count
terms = rec.terms(count)

# --------------------------------------------------------------------------- #
# Main page                                                                   #
# --------------------------------------------------------------------------- #

header(
    "Recurrence unroller",
    "A recurrence relation and its initial conditions define a unique sequence. Compute its "
    "terms, unroll the recurrence by substituting it into itself, and see how much work a "
    "naive recursive computation does: three reasons to look for a closed formula.",
)
note(ss.get("rec_note"))
st.latex(recurrence_latex(rec))
if rec.coefs[-1] == 0:
    st.warning(
        f"c{str(k).translate(SUB)} = 0, so this is really a recurrence of order lower than {k}.",
        icon=":material/warning:",
    )

tab_terms, tab_unroll, tab_tree = st.tabs(
    [
        ":material/format_list_numbered: Terms",
        ":material/unfold_more: Unroll",
        ":material/account_tree: Recursion tree",
    ]
)

# ----- Terms ------------------------------------------------------------------ #
with tab_terms:
    rows = []
    for n, value in enumerate(terms):
        if n < rec.k:
            how = "initial condition"
        else:
            parts = [f"{c}·{terms[n - i]}" for i, c in enumerate(rec.coefs, 1) if c]
            if rec.f_term() is not None:
                parts.append(str(rec.f(n)))
            how = " + ".join(parts).replace("+ -", "− ") + f" = {value}"
        rows.append({"n": n, "aₙ": str(value), "Computation": how})

    table_col, chart_col = st.columns([2, 3], gap="large")
    with table_col:
        st.dataframe(pd.DataFrame(rows), hide_index=True, alt="Terms of the sequence")
    with chart_col:
        log = st.toggle(
            "Logarithmic scale",
            key="rec_log",
            persist_state="session",
            help="Symmetric log scale, which also handles negative terms.",
        )
        chart = (
            alt.Chart(
                pd.DataFrame({"n": range(count), "aₙ": [float(t) for t in terms]})
            )
            .mark_line(point=True)
            .encode(
                x="n:Q",
                y=alt.Y("aₙ:Q", scale=alt.Scale(type="symlog" if log else "linear")),
            )
        )
        st.altair_chart(chart, alt="Terms of the sequence as a function of n")

# ----- Unroll ------------------------------------------------------------------ #
with tab_unroll:
    st.markdown(
        "Replace the term with the largest index by its definition, again and again, until only "
        "initial conditions remain. The term replaced next is in orange."
    )
    n = st.slider(
        "Unroll aₙ for n =",
        0,
        MAX_UNROLL_N,
        min(8, MAX_UNROLL_N),
        key="rec_unroll_n",
        persist_state="session",
    )
    steps = unroll(rec, n)
    shown = stepper(
        "Substitutions shown",
        key=f"rec_unroll_steps_{n}",
        maximum=len(steps),  # the last step substitutes the initial conditions
        next_label="Substitute",
    )

    def line(coefs: dict[int, int], const: int, mark: bool) -> str:
        """An expression of a_n; `mark` colours the term to substitute next."""
        top = max(coefs, default=None)
        parts = []
        for j in sorted(coefs, reverse=True):
            sym = f"a_{{{j}}}"
            if mark and j == top:
                sym = f"\\textcolor{{{ORANGE}}}{{{sym}}}"
            parts.append((coefs[j], sym))
        return combo(parts + [(const, "")])

    last = len(steps) - 1  # number of substitutions of the recurrence itself
    if shown == 0:
        lines = [line(*steps[0], mark=last > 0)]
    else:
        lines = [
            f"a_{{{n}}} &= {line(*steps[s], mark=s == shown and s < last)}"
            if s == 1
            else f"&= {line(*steps[s], mark=s == shown and s < last)}"
            for s in range(1, min(shown, last) + 1)
        ]
        if shown > last:  # finally, plug in the initial conditions
            coefs, const = steps[-1]
            numbers = " + ".join(
                f"{v} \\cdot ({rec.initial[j]})"
                for j, v in sorted(coefs.items(), reverse=True)
            )
            if const or not numbers:
                numbers = f"{numbers} + {const}" if numbers else str(const)
            value = rec.terms(n + 1)[n]
            prefix = f"a_{{{n}}} &= " if not lines else "&= "
            lines += [prefix + numbers.replace("+ -", "- "), f"&= {value}"]
    st.latex("\\begin{aligned}" + " \\\\ ".join(lines) + "\\end{aligned}")

    if shown == len(steps):
        hints = []
        if rec.k == 1 and rec.f_term() is None:
            hints.append(
                f"Each substitution multiplies by {rec.coefs[0]}: after j of them, "
                f"aₙ = {rec.coefs[0]}ʲ aₙ₋ⱼ, hence aₙ = {rec.coefs[0]}ⁿ a₀, as in the notes."
            )
        elif rec.k == 1:
            hints.append(
                "The coefficient of the remaining term is a power of c₁, and the constant collects "
                "f(n) + c₁ f(n − 1) + c₁² f(n − 2) + …: a sum you can compute in closed form."
            )
        if rec.coefs == (1, 1):
            hints.append(
                "The coefficients that appear along the way are Fibonacci numbers."
            )
        st.caption(
            " ".join(hints)
            or "Look at how the coefficients evolve from one line to the next: "
            "their pattern is what a closed formula captures."
        )

# ----- Recursion tree ------------------------------------------------------------ #
with tab_tree:
    st.markdown(
        "A naive recursive function computes aₙ by calling itself on every term aₙ is defined "
        "from, and those calls do the same, down to the initial conditions. The same term gets "
        "recomputed many times: terms of the same colour are identical computations."
    )
    n_tree = st.slider(
        "Compute aₙ for n =",
        0,
        MAX_TREE_N,
        min(5, MAX_TREE_N),
        key="rec_tree_n",
        persist_state="session",
    )
    memo = st.toggle(
        "Memoisation: compute each term only once",
        key="rec_memo",
        persist_state="session",
    )
    calls = naive_calls(rec, n_tree)
    needed = len(needed_terms(rec, n_tree))

    c1, c2 = st.columns(2)
    c1.metric("Calls of the naive recursion", f"{calls:,}", border=True)
    c2.metric("Different terms actually needed", needed, border=True)

    if memo:
        show_graph(
            memo_dag_dot(rec, n_tree),
            alt=f"Dependencies between the terms needed for a_{n_tree}",
        )
        st.caption(
            "Storing each term once computed (or computing them in order, as in the Terms tab) "
            "turns the tree into this graph: one node per term."
        )
    elif calls > MAX_TREE_NODES:
        st.warning(
            f"{calls:,} calls: too many to draw. Choose a smaller n.",
            icon=":material/warning:",
        )
    else:
        show_graph(
            call_tree_dot(rec, n_tree),
            alt=f"Call tree of the naive recursion for a_{n_tree}",
        )

    st.subheader("Growth of the number of calls")
    growth = pd.DataFrame(
        [
            {"n": m, "Calls": naive_calls(rec, m), "Computation": "naive recursion"}
            for m in range(count)
        ]
        + [
            {
                "n": m,
                "Calls": len(needed_terms(rec, m)),
                "Computation": "each term once",
            }
            for m in range(count)
        ]
    )
    st.altair_chart(
        alt.Chart(growth)
        .mark_line(point=True)
        .encode(
            x="n:Q",
            y=alt.Y("Calls:Q", scale=alt.Scale(type="log")),
            color=alt.Color("Computation:N", legend=alt.Legend(orient="top")),
        ),
        alt="Number of calls to compute a_n, naive recursion versus each term once, log scale",
    )
    st.caption(
        "Logarithmic scale: a straight line means exponential growth. A closed formula needs no "
        "previous terms at all."
    )
