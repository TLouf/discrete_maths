"""Tower of Hanoi: play, collect your move counts, and guess how they grow.

Page of app.py, meant to be played before recurrence relations. Students solve
the puzzle for a few numbers of disks, then predict the number of moves for 10
disks. The page then reveals the recurrence a_n = 2 a_{n-1} + 1 behind it, and
can play the optimal solution step by step, showing the subproblems.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from common import ACCENT, GREEN, GREY, TEXT, header, pastel, stepper

MAX_DISKS = 8
PEGS = "ABC"
PREDICT_N = 10

Move = tuple[int, int, int, list[str]]  # (from peg, to peg, disk, what is being done)


# --------------------------------------------------------------------------- #
# Puzzle                                                                      #
# --------------------------------------------------------------------------- #


def solution(n: int, src: int = 0, dst: int = 2, via: int = 1, goals: list[str] | None = None) -> list[Move]:
    """The optimal moves, each with the stack of subproblems it belongs to."""
    if n == 0:
        return []
    here = [*(goals or []), f"move {n} disk{'s' if n > 1 else ''} from {PEGS[src]} to {PEGS[dst]}"]
    return (
        solution(n - 1, src, via, dst, here)
        + [(src, dst, n, here)]
        + solution(n - 1, via, dst, src, here)
    )


def start(n: int) -> list[list[int]]:
    return [list(range(n, 0, -1)), [], []]  # each peg from bottom to top


def towers_svg(pegs: list[list[int]], n: int, held: int | None = None, held_from: int | None = None) -> str:
    disk_h, gap = 22, 4
    width, base = 660, 70 + n * (disk_h + gap) + 30
    height = base + 40
    peg_x = [120, 330, 540]
    max_w, min_w = 180, 40

    def disk_rect(size: int, cx: float, y: float) -> str:
        w = min_w + (max_w - min_w) * (size - 1) / max(n - 1, 1)
        return (
            f'<rect x="{cx - w / 2:.1f}" y="{y:.1f}" width="{w:.1f}" height="{disk_h}" rx="6" '
            f'fill="{pastel(size - 1)}" stroke="{ACCENT}" stroke-width="1.5"/>'
            f'<text x="{cx}" y="{y + disk_h / 2 + 5:.1f}" text-anchor="middle" font-size="13" '
            f'font-weight="bold" fill="{TEXT}">{size}</text>'
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
        'font-family="Helvetica, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="white"/>',
        f'<rect x="20" y="{base}" width="{width - 40}" height="8" rx="3" fill="{GREY}"/>',
    ]
    for p, cx in enumerate(peg_x):
        top = base - n * (disk_h + gap) - 20
        parts.append(f'<rect x="{cx - 4}" y="{top}" width="8" height="{base - top}" rx="3" fill="{GREY}"/>')
        parts.append(
            f'<text x="{cx}" y="{base + 30}" text-anchor="middle" font-size="16" font-weight="bold" '
            f'fill="{GREEN if p == 2 else TEXT}">{PEGS[p]}{" (goal)" if p == 2 else ""}</text>'
        )
        for level, size in enumerate(pegs[p]):
            parts.append(disk_rect(size, cx, base - (level + 1) * (disk_h + gap)))
    if held is not None and held_from is not None:  # the disk in hand floats above its peg
        parts.append(disk_rect(held, peg_x[held_from], 12))
    parts.append("</svg>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
# State                                                                       #
# --------------------------------------------------------------------------- #

ss = st.session_state
ss.setdefault("hanoi_n", 3)
ss.setdefault("hanoi_mode", "Play")
ss.setdefault("hanoi_records", {})  # number of disks -> fewest moves achieved
ss.setdefault("hanoi_revealed", False)


def reset() -> None:
    ss.hanoi_pegs = start(ss.hanoi_n)
    ss.hanoi_hold = None  # peg whose top disk is in hand
    ss.hanoi_moves = 0
    ss.hanoi_msg = None


def click_peg(p: int) -> None:
    pegs, hold = ss.hanoi_pegs, ss.hanoi_hold
    if hold is None:
        if not pegs[p]:
            ss.hanoi_msg = ("warning", f"Peg {PEGS[p]} is empty: pick up a disk from another peg.")
        else:
            ss.hanoi_hold, ss.hanoi_msg = p, None
        return
    if p == hold:  # put it back
        ss.hanoi_hold, ss.hanoi_msg = None, None
        return
    disk = pegs[hold][-1]
    if pegs[p] and pegs[p][-1] < disk:
        ss.hanoi_msg = ("error", f"Disk {disk} can't go on top of the smaller disk {pegs[p][-1]}.")
        return
    pegs[p].append(pegs[hold].pop())
    ss.hanoi_hold = None
    ss.hanoi_moves += 1
    ss.hanoi_msg = None
    n = ss.hanoi_n
    if len(pegs[2]) == n:
        best = ss.hanoi_records.get(n)
        if best is None or ss.hanoi_moves < best:
            ss.hanoi_records = {**ss.hanoi_records, n: ss.hanoi_moves}


def check_prediction() -> None:
    ss.hanoi_revealed = True


if "hanoi_pegs" not in ss or sum(map(len, ss.hanoi_pegs)) != ss.hanoi_n:
    reset()

# --------------------------------------------------------------------------- #
# Sidebar                                                                     #
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("Puzzle")
    st.slider("Number of disks", 1, MAX_DISKS, key="hanoi_n", on_change=reset, persist_state="session")
    st.segmented_control("Mode", ["Play", "Watch the solution"], key="hanoi_mode", persist_state="session")
    st.button("Start again", icon=":material/restart_alt:", on_click=reset, key="hanoi_reset", width="stretch")

n: int = ss.hanoi_n

header(
    "Tower of Hanoi",
    "Move the whole tower from peg **A** to peg **C**. Only one disk moves at a time, taking the "
    "top disk of a peg, and a disk can never sit on a smaller one. How few moves do you need?",
)

# --------------------------------------------------------------------------- #
# Play                                                                        #
# --------------------------------------------------------------------------- #

if ss.hanoi_mode != "Watch the solution":
    pegs, hold = ss.hanoi_pegs, ss.hanoi_hold
    won = len(pegs[2]) == n
    game_col, side_col = st.columns([3, 2], gap="large")

    with game_col:
        shown = [list(p) for p in pegs]
        held = shown[hold].pop() if hold is not None else None
        st.image(towers_svg(shown, n, held, hold), alt=f"Tower of Hanoi with {n} disks")
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            for p in range(3):
                if hold is None:
                    label, icon = f"Pick up from {PEGS[p]}", ":material/arrow_upward:"
                elif hold == p:
                    label, icon = f"Put back on {PEGS[p]}", ":material/undo:"
                else:
                    label, icon = f"Drop on {PEGS[p]}", ":material/arrow_downward:"
                st.button(
                    label, key=f"hanoi_peg_{p}", icon=icon, on_click=click_peg, args=(p,),
                    disabled=won, type="primary" if hold is not None and hold != p else "secondary",
                )
        if ss.hanoi_msg:
            kind, text = ss.hanoi_msg
            getattr(st, kind)(text)
        if won:
            minimum = 2**n - 1
            if ss.hanoi_moves == minimum:
                st.success(f"Solved in {ss.hanoi_moves} moves: that's the minimum!", icon=":material/celebration:")
            else:
                st.success(f"Solved in {ss.hanoi_moves} moves. Can you do it in fewer?", icon=":material/check_circle:")

    with side_col:
        st.metric("Moves", ss.hanoi_moves, border=True)
        st.markdown("**Your records**")
        records = ss.hanoi_records
        st.dataframe(
            pd.DataFrame(
                [{"Disks": k, "Fewest moves": str(records.get(k, "–"))} for k in range(1, MAX_DISKS + 1)]
            ),
            hide_index=True,
            alt="Fewest moves achieved for each number of disks",
        )

    # ----- Find the pattern ----------------------------------------------------- #
    st.divider()
    st.subheader("Find the pattern")
    if len(records) < 3:
        st.caption(
            "Solve the puzzle with at least three different numbers of disks (say 1, 2, 3 and 4), "
            "doing as few moves as you can, and look at your records."
        )
    else:
        with st.container(horizontal=True, vertical_alignment="bottom"):
            st.number_input(
                f"How many moves are needed, at least, with {PREDICT_N} disks?",
                min_value=0, step=1, key="hanoi_guess", persist_state="session", width=360,
            )
            st.button("Check", type="primary", key="hanoi_check", on_click=check_prediction)
        if ss.hanoi_revealed:
            answer = 2**PREDICT_N - 1
            guess = ss.get("hanoi_guess")
            if guess == answer:
                st.success(f"Yes: {answer} moves!", icon=":material/celebration:")
            else:
                st.info(f"The minimum is {answer} moves.", icon=":material/info:")
            st.markdown(
                "**Why?** To move n disks from A to C, the largest disk must move at some point, and it can "
                "only go onto an empty peg. So the n − 1 smaller disks must first be piled up on B, then the "
                "largest disk moves to C, then the n − 1 disks move from B onto it. Writing aₙ for the "
                "minimal number of moves:"
            )
            st.latex(r"a_n = 2\,a_{n-1} + 1, \qquad a_1 = 1 \qquad\text{(or } a_0 = 0\text{)}")
            st.markdown(
                "Its terms are 1, 3, 7, 15, 31, …: one less than a power of 2, so aₙ = 2ⁿ − 1. "
                f"With 64 disks, as in the legend, that's {2**64 - 1:,} moves: at one move per second, "
                "about 585 billion years."
            )
            st.page_link(
                "app_pages/recurrence.py",
                label="Unroll this recurrence (choose the “Tower of Hanoi” example)",
                icon=":material/repeat:",
            )
            st.caption("Watch the optimal solution with the “Watch the solution” mode in the sidebar.")

# --------------------------------------------------------------------------- #
# Watch the solution                                                          #
# --------------------------------------------------------------------------- #

else:
    moves = solution(n)
    k = stepper(
        "Moves shown",
        key=f"hanoi_watch_{n}",
        maximum=len(moves),
        next_label="Next move",
        help=f"The optimal solution takes 2^{n} − 1 = {len(moves)} moves.",
    )
    pegs = start(n)
    for src, dst, _, _ in moves[:k]:
        pegs[dst].append(pegs[src].pop())

    tower_col, info_col = st.columns([3, 2], gap="large")
    with tower_col:
        st.image(towers_svg(pegs, n), alt=f"Tower of Hanoi with {n} disks after {k} moves of the optimal solution")
    with info_col:
        if k == 0:
            st.markdown(f"The goal: **move {n} disk{'s' if n > 1 else ''} from A to C**.")
        else:
            src, dst, disk, goals = moves[k - 1]
            st.markdown(f"**Move {k}:** disk {disk} from {PEGS[src]} to {PEGS[dst]}.")
            st.markdown("It is part of:")
            st.markdown("\n".join(f"{'  ' * i}- {goal}" for i, goal in enumerate(goals)))
            st.caption(
                "Each goal of moving several disks splits into: move all but the largest out of the way, "
                "move the largest, move the others back on top of it. That's the recurrence."
            )
