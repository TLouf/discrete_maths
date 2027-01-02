"""Set operations on 2 or 3 sets, drawn as Venn diagrams and computed on bit vectors."""

import random
import re
from itertools import product

import pandas as pd
import streamlit as st
from common import ACCENT, GREEN, GREY, ORANGE, TEXT, VIOLET, header

ss = st.session_state

U = list(range(8))  # 8 elements: a bit vector is one byte

# Operations on sets a, b, c of the universe u, with their bitwise equivalent.
OPERATIONS = {
    2: {
        "Union (A ∪ B)": ("A ∪ B", lambda a, b, c, u: a | b),
        "Intersection (A ∩ B)": ("A ∩ B", lambda a, b, c, u: a & b),
        "Difference (A ∖ B)": ("A ∖ B", lambda a, b, c, u: a - b),
        "Symmetric difference (A ⊕ B)": ("A ⊕ B", lambda a, b, c, u: a ^ b),
        "Complement of A (Aᶜ)": ("Aᶜ", lambda a, b, c, u: u - a),
        "De Morgan: (A ∪ B)ᶜ": ("(A ∪ B)ᶜ", lambda a, b, c, u: u - (a | b)),
    },
    3: {
        "Union (A ∪ B ∪ C)": ("A ∪ B ∪ C", lambda a, b, c, u: a | b | c),
        "Intersection (A ∩ B ∩ C)": ("A ∩ B ∩ C", lambda a, b, c, u: a & b & c),
        "(A ∪ B) ∩ C": ("(A ∪ B) ∩ C", lambda a, b, c, u: (a | b) & c),
        "(A ∩ B) ∪ C": ("(A ∩ B) ∪ C", lambda a, b, c, u: (a & b) | c),
        "A ∖ (B ∪ C)": ("A ∖ (B ∪ C)", lambda a, b, c, u: a - (b | c)),
        "Symmetric difference (A ⊕ B ⊕ C)": (
            "A ⊕ B ⊕ C",
            lambda a, b, c, u: a ^ b ^ c,
        ),
        "Complement: (A ∪ B ∪ C)ᶜ": (
            "(A ∪ B ∪ C)ᶜ",
            lambda a, b, c, u: u - (a | b | c),
        ),
    },
}

SET_COLOURS = {"A": ORANGE, "B": GREEN, "C": VIOLET}

# Venn diagram layouts: canvas size, circle radius and centres, set labels, and
# where to write the elements of each region (keyed by membership in A, B, C).
GEOMETRY = {
    2: {
        "size": (460, 340),
        "radius": 110,
        "centres": {"A": (170, 165), "B": (290, 165)},
        "labels": {"A": (75, 55), "B": (385, 55)},
        "spots": {
            (True, False): (125, 165),
            (False, True): (335, 165),
            (True, True): (230, 165),
            (False, False): (230, 305),
        },
    },
    3: {
        "size": (460, 385),
        "radius": 105,
        "centres": {"A": (170, 145), "B": (290, 145), "C": (230, 245)},
        "labels": {"A": (75, 45), "B": (385, 45), "C": (230, 370)},
        "spots": {
            (True, False, False): (125, 118),
            (False, True, False): (335, 118),
            (False, False, True): (230, 295),
            (True, True, False): (230, 112),
            (True, False, True): (168, 215),
            (False, True, True): (292, 215),
            (True, True, True): (230, 178),
            (False, False, False): (55, 345),
        },
    },
}


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #


def apply(op_name: str, n: int, sets: list[set]) -> set:
    """The result of an operation on the sets A, B (and C) of U."""
    a, b, c = (sets + [set()])[:3]
    return OPERATIONS[n][op_name][1](a, b, c, set(U))


def format_roster(s: set) -> str:
    return "{ " + ", ".join(map(str, sorted(s))) + " }" if s else "∅"


def parse_roster(text: str) -> tuple[set | None, str | None]:
    """A roster such as `{0, 2, 5}` as a set of elements of U, or an error message."""
    cleaned = text.strip().lower()
    if cleaned in ("∅", "empty", "none"):
        return set(), None
    parsed = set()
    for token in re.split(r"[\s,]+", cleaned.strip("{}")):
        if not token:
            continue
        if not token.isdigit():
            return None, (
                f"Invalid token `{token}`. Enter integers from 0 to 7 separated by commas "
                "(e.g. `{0, 2, 5}`)."
            )
        if int(token) not in U:
            return (
                None,
                f"`{token}` is not in the universal set U = {format_roster(set(U))}.",
            )
        parsed.add(int(token))
    return parsed, None


def venn_svg(n: int, sets: list[set], op_name: str) -> str:
    """The Venn diagram of the sets, with the result of the operation shaded.

    Each atomic region (inside some sets, outside the others) is the universe
    rectangle clipped to the circles it's inside and masked by those it's outside.
    """
    geo = GEOMETRY[n]
    w, h = geo["size"]
    r = geo["radius"]
    names = "ABC"[:n]

    def circle(name: str, attrs: str) -> str:
        x, y = geo["centres"][name]
        return f'<circle cx="{x}" cy="{y}" r="{r}" {attrs}/>'

    defs = [f'<clipPath id="in{name}">{circle(name, "")}</clipPath>' for name in names]
    shading = []
    for i, region in enumerate(product((True, False), repeat=n)):
        # Whether the region is in the result: apply the operation to singletons.
        if 0 not in apply(op_name, n, [{0} if inside else set() for inside in region]):
            continue
        shape = f'<rect width="{w}" height="{h}"/>'
        outside = [name for name, inside in zip(names, region) if not inside]
        if outside:
            defs.append(
                f'<mask id="out{i}" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
                f'<rect width="{w}" height="{h}" fill="white"/>'
                + "".join(circle(name, 'fill="black"') for name in outside)
                + "</mask>"
            )
            shape = f'<rect width="{w}" height="{h}" mask="url(#out{i})"/>'
        for name, inside in zip(names, region):
            if inside:
                shape = f'<g clip-path="url(#in{name})">{shape}</g>'
        shading.append(shape)

    parts = [
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'font-family="Helvetica, Arial, sans-serif" text-anchor="middle" dominant-baseline="central">',
        f"<defs>{''.join(defs)}</defs>",
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="6" fill="white"/>',
        f'<g fill="{ACCENT}" fill-opacity="0.3">{"".join(shading)}</g>',
    ]
    for name in names:
        colour = SET_COLOURS[name]
        x, y = geo["labels"][name]
        parts.append(circle(name, f'fill="none" stroke="{colour}" stroke-width="2.5"'))
        parts.append(
            f'<text x="{x}" y="{y}" font-size="20" font-weight="bold" fill="{colour}">{name}</text>'
        )

    # Elements, written in their region, at most 4 per line.
    for region, (x, y) in geo["spots"].items():
        elements = [str(e) for e in U if tuple(e in s for s in sets[:n]) == region]
        lines = [", ".join(elements[k : k + 4]) for k in range(0, len(elements), 4)]
        for k, line in enumerate(lines):
            dy = (k - (len(lines) - 1) / 2) * 18
            parts.append(
                f'<text x="{x}" y="{y + dy}" font-size="15" font-weight="600" fill="{TEXT}">{line}</text>'
            )

    parts += [
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="6" fill="none" stroke="{GREY}" stroke-width="2"/>',
        f'<text x="{w - 18}" y="22" font-size="17" font-weight="bold" fill="{GREY}">U</text>',
        "</svg>",
    ]
    return "".join(parts)


def show_venn(n: int, sets: list[set], op_name: str) -> None:
    result = apply(op_name, n, sets)
    st.image(
        venn_svg(n, sets, op_name),
        alt=f"Venn diagram of {op_name}, with the result {format_roster(result)} shaded.",
        width="stretch",
    )


def bit_table(n: int, sets: list[set], op_name: str | None = None) -> None:
    """Truth table of membership in the sets, and in the result of the operation if given."""

    def col(s: set, result: bool = False) -> list[str]:
        one = ":primary-background[**1**]" if result else "**1**"
        return [one if x in s else ":gray[0]" for x in U]

    cols = {
        f':color[**{name}**]{{foreground="{SET_COLOURS[name]}"}}': col(s)
        for name, s in zip("ABC"[:n], sets)
    }
    if op_name is not None:
        cols[f"Result: `{OPERATIONS[n][op_name][0]}`"] = col(
            apply(op_name, n, sets), result=True
        )
    table = pd.DataFrame(cols, index=pd.Index([str(x) for x in U], name="Element"))
    st.table(table, alt="Expanded truth table of the sets, one row per element of U")


def random_question(n: int) -> dict:
    return {
        "n": n,
        "op": random.choice(list(OPERATIONS[n])),
        "sets": [set(random.sample(U, k=random.randint(2, 5))) for _ in range(n)],
        "answer": None,  # the student's answer, once checked
    }


# --------------------------------------------------------------------------- #
# State and callbacks                                                         #
# --------------------------------------------------------------------------- #

ss.setdefault("venn_n", 2)
ss.setdefault("venn_A", [0, 1, 2, 3])
ss.setdefault("venn_B", [2, 3, 4, 5])
ss.setdefault("venn_C", [1, 3, 5, 6])
ss.setdefault("venn_score", 0)
ss.setdefault("venn_attempts", 0)
ss.setdefault("venn_quiz", None)
ss.setdefault("venn_error", None)  # invalid roster in the last answer
if ss.venn_quiz is None:
    ss.venn_quiz = random_question(ss.venn_n)


def new_question() -> None:
    ss.venn_quiz = random_question(ss.venn_n)
    ss.venn_answer = ""
    ss.venn_error = None


def check_answer() -> None:
    q = ss.venn_quiz
    answer, ss.venn_error = parse_roster(ss.venn_answer)
    if answer is None:
        return
    q["answer"] = answer
    ss.venn_attempts += 1
    ss.venn_score += int(answer == apply(q["op"], q["n"], q["sets"]))


# --------------------------------------------------------------------------- #
# Page                                                                        #
# --------------------------------------------------------------------------- #

header(
    "Venn diagrams and bit vectors",
    "Set operations on a universe of 8 elements, U = {0, …, 7}, drawn as Venn diagrams "
    "and computed on bit vectors: one bit per element, 1 if it's in the set.",
)

with st.sidebar:
    n = st.segmented_control(
        "Number of sets",
        [2, 3],
        key="venn_n",
        required=True,
        on_change=new_question,
        persist_state="session",
    )
    st.subheader("Sets", anchor=False)
    sets = [
        set(
            st.pills(
                f"Set {name}",
                U,
                selection_mode="multi",
                key=f"venn_{name}",
                persist_state="session",
            )
        )
        for name in "ABC"[:n]
    ]
    op_name = st.selectbox(
        "Operation", list(OPERATIONS[n]), key=f"venn_op{n}", persist_state="session"
    )

tab_explore, tab_quiz = st.tabs([":material/explore: Explore", ":material/quiz: Quiz"])

with tab_explore:
    result = apply(op_name, n, sets)
    bits = "".join("1" if x in result else "0" for x in U)
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.subheader(f"Venn diagram: {op_name}", anchor=False)
        show_venn(n, sets, op_name)
    with right:
        st.subheader("Expanded truth table", anchor=False)
        st.markdown(f"Operation: `{OPERATIONS[n][op_name][0]}`")
        bit_table(n, sets, op_name)
        st.subheader("Result", anchor=False)
        with st.container(horizontal=True):
            st.metric("Cardinality |result|", len(result), border=True)
            st.metric("Decimal value (8 bits)", int(bits, 2), border=True)
        st.markdown(
            f"Roster notation: `{format_roster(result)}`  \nBinary string: `{bits}`"
        )

with tab_quiz:
    q = ss.venn_quiz
    expected = apply(q["op"], q["n"], q["sets"])
    checked = q["answer"] is not None

    top = st.container(horizontal=True, vertical_alignment="bottom")
    top.subheader("Roster notation practice", anchor=False)
    top.metric("Score", f"{ss.venn_score} / {ss.venn_attempts}", width="content")

    st.markdown(
        f"Universal set: `U = {format_roster(set(U))}`  \n"
        + " · ".join(
            f"**{name}** = `{format_roster(s)}`" for name, s in zip("ABC", q["sets"])
        )
    )
    st.info(q["op"], title="Find", icon=":material/help:")

    with st.expander("Hint: the input truth table", icon=":material/lightbulb:"):
        st.markdown(f"Set expression: `{OPERATIONS[q['n']][q['op']][0]}`")
        bit_table(q["n"], q["sets"])

    with st.form("venn_quiz_form", border=False):
        st.text_input(
            "Your answer in roster notation",
            key="venn_answer",
            placeholder="{0, 2, 5}",
            help="Write `{}` or `∅` for the empty set.",
            disabled=checked,
        )
        st.form_submit_button(
            "Check answer",
            icon=":material/check:",
            type="primary",
            on_click=check_answer,
            disabled=checked,
        )
    if ss.venn_error:
        st.warning(ss.venn_error, icon=":material/warning:")

    if checked:
        if q["answer"] == expected:
            st.success(f"The result is `{format_roster(expected)}`.", title="Correct!")
        else:
            details = [
                f"{label}: `{format_roster(s)}`"
                for label, s in (
                    ("Missing", expected - q["answer"]),
                    ("Extra", q["answer"] - expected),
                )
                if s
            ]
            st.error(
                f"You entered `{format_roster(q['answer'])}`, but the correct answer is "
                f"`{format_roster(expected)}`.  \n" + " · ".join(details),
                title="Not quite",
            )
        st.button(
            "Next question",
            icon=":material/arrow_forward:",
            type="primary",
            on_click=new_question,
        )
        st.divider()
        left, right = st.columns([1.1, 1], gap="large")
        with left:
            show_venn(q["n"], q["sets"], q["op"])
        with right:
            st.markdown("Solution truth table:")
            bit_table(q["n"], q["sets"], q["op"])
