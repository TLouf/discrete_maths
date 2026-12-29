"""Helpers shared by the pages of the discrete maths app (see app.py).

- colours, so that every page uses the same palette;
- Graphviz: building DOT sources with the common style, and rendering them;
- small UI building blocks that several pages use (page header, example picker,
  notes, "predict first" toggle).
"""

from __future__ import annotations

import hashlib
import html
import json
import subprocess
import sys
from collections.abc import Callable, Iterable

import streamlit as st

# True in the static version of the app, where Python runs in the browser (stlite/Pyodide).
IN_BROWSER = sys.platform == "emscripten"

# --------------------------------------------------------------------------- #
# Colours                                                                     #
# --------------------------------------------------------------------------- #

ACCENT = "#3366cc"  # also the theme's primaryColor (.streamlit/config.toml)
ACCENT_LIGHT = "#e8eef9"
TEXT = "#1a1a1a"
GREY = "#7a8699"  # default edges
LIGHT_GREY = "#eeeeee"

# Highlights: what to look at (amber/orange), what's wrong (red), what's new/right (green).
AMBER = "#f9ab00"
ORANGE = "#e8710a"
RED = "#d93025"
GREEN = "#188038"
VIOLET = "#8e24aa"  # a third, neutral highlight (e.g. the third set of a Venn diagram)
WHITE = "#ffffff"

# Light fills for groups of elements (classes, components, …).
PASTELS = [
    "#cfe2ff", "#ffe0b2", "#d4edda", "#f8d7da", "#e2d9f3", "#fff3cd",
    "#d1ecf1", "#fde2f3", "#e6f4d7", "#ffd8cc", "#dcdcf5", "#f0e6d2",
]


def pastel(i: int) -> str:
    return PASTELS[i % len(PASTELS)]


# --------------------------------------------------------------------------- #
# Graphviz                                                                    #
# --------------------------------------------------------------------------- #


def dot_quote(s: str) -> str:
    """A string as a quoted DOT identifier."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def dot_document(
    body: Iterable[str],
    *,
    directed: bool = True,
    graph: str = "",
    node: str = "",
    edge: str = "",
) -> str:
    """A complete DOT source with the common style.

    `body` holds node and edge statements; `graph`, `node` and `edge` are extra
    attributes, which override the defaults.
    """

    def attrs(default: str, extra: str) -> str:
        return ", ".join(x for x in (default, extra) if x)

    lines = [
        "digraph G {" if directed else "graph G {",
        f'  graph [{attrs("bgcolor=transparent", graph)}];',
        "  node ["
        + attrs(
            f'shape=circle, style=filled, fillcolor="{ACCENT_LIGHT}", color="{ACCENT}", '
            f'fontcolor="{TEXT}", fontname="Helvetica", fontsize=12, margin=0.02',
            node,
        )
        + "];",
        "  edge ["
        + attrs(
            f'color="{GREY}", arrowsize=0.7, penwidth=1.3, fontname="Helvetica", '
            f'fontsize=10, fontcolor="{ACCENT}"',
            edge,
        )
        + "];",
    ]
    lines += [f"  {statement}" for statement in body]
    lines.append("}")
    return "\n".join(lines)


@st.cache_data(max_entries=256)
def render_svg(dot: str, engine: str = "dot") -> str | None:
    """Lay out a DOT source with the local Graphviz binaries.

    Returns None if Graphviz isn't installed or fails.
    """
    if IN_BROWSER:  # no external programs in the browser
        return None
    try:
        result = subprocess.run(
            [engine, "-Tsvg"], input=dot, capture_output=True, text=True, timeout=10, check=True
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout


# Graphviz compiled to WebAssembly, for the static (stlite) version of the app.
VIZ_JS = "https://cdn.jsdelivr.net/npm/@viz-js/viz@3/lib/viz-standalone.js"


def show_graph_in_browser(dot: str, *, alt: str, engine: str) -> None:
    """Lay out and draw a DOT source in the browser, with Viz.js.

    Each new DOT source gets a new element, so the drawing always follows changes.
    """
    uid = "graph-" + hashlib.sha1(f"{engine}\n{dot}".encode()).hexdigest()[:12]
    dot_js = json.dumps(dot).replace("</", "<\\/")  # safe inside <script>
    st.html(
        f"""
<div id="{uid}" role="img" aria-label="{html.escape(alt)}"></div>
<script>
(() => {{
  window.vizReady ??= new Promise((resolve, reject) => {{
    const s = document.createElement("script");
    s.src = "{VIZ_JS}";
    s.onload = () => Viz.instance().then(resolve, reject);
    s.onerror = reject;
    document.head.appendChild(s);
  }});
  window.vizReady.then((viz) => {{
    const el = document.getElementById("{uid}");
    if (!el) return;
    const svg = viz.renderSVGElement({dot_js}, {{ engine: "{engine}" }});
    svg.style.maxWidth = "100%";
    svg.style.height = "auto";
    el.replaceChildren(svg);
  }});
}})();
</script>
""",
        unsafe_allow_javascript=True,
    )


def show_graph(dot: str, *, alt: str, engine: str = "dot") -> None:
    """Display a DOT source, rendered locally if possible.

    Streamlit's own st.graphviz_chart doesn't always redraw when its source
    changes, so it's only used as a fallback when Graphviz isn't installed.
    """
    if IN_BROWSER:
        show_graph_in_browser(dot, alt=alt, engine=engine)
        return
    svg = render_svg(dot, engine)
    if svg is not None:
        st.image(svg, alt=alt)
    else:
        st.graphviz_chart(dot, alt=alt)
        st.caption(
            "Install Graphviz (`micromamba install -n discrete_maths graphviz`) "
            "if this drawing doesn't update after a change."
        )


# --------------------------------------------------------------------------- #
# UI building blocks                                                          #
# --------------------------------------------------------------------------- #


def header(title: str, intro: str | None = None) -> None:
    """Page title, with an optional one-paragraph introduction."""
    st.title(title, anchor=False)
    if intro:
        st.markdown(intro)


def note(text: str | None) -> None:
    """A highlighted remark, e.g. about the example currently loaded."""
    if text:
        st.info(text, icon=":material/lightbulb:")


def preset_picker(
    options: Iterable[str],
    *,
    key: str,
    on_load: Callable[[], None],
    label: str = "Example",
    disabled: bool = False,
):
    """Example selector with a Load button.

    Returns the button row, so that pages can append their own buttons to it.
    """
    st.selectbox(label, list(options), key=key, disabled=disabled, persist_state="session")
    row = st.container(horizontal=True)
    row.button(
        "Load",
        key=f"{key}_load",
        icon=":material/download:",
        type="primary",
        on_click=on_load,
        disabled=disabled,
    )
    return row


def stepper(label: str, *, key: str, maximum: int, next_label: str, help: str | None = None) -> int:
    """A 0..maximum slider with a big "next" button beside it, to reveal something step by step.

    At the last step, the button becomes "Start again" and goes back to 0.
    """
    st.session_state.setdefault(key, 0)
    if st.session_state[key] > maximum:  # e.g. fewer steps since the last visit
        st.session_state[key] = maximum

    def advance() -> None:
        st.session_state[key] = st.session_state[key] + 1 if st.session_state[key] < maximum else 0

    slider_col, button_col = st.columns([5, 1], vertical_alignment="bottom")
    with slider_col:
        value = st.slider(
            label, 0, max(maximum, 1), key=key, help=help, persist_state="session",
            disabled=maximum == 0,
        )
    with button_col:
        done = value >= maximum
        st.button(
            "Start again" if done else next_label,
            key=f"{key}_next",
            icon=":material/replay:" if done else ":material/play_arrow:",
            type="primary",
            width="stretch",
            on_click=advance,
        )
    return min(value, maximum)


def predict_toggle(key: str, help: str) -> bool:
    """The "Predict first" switch, which hides answers until students have guessed."""
    return st.toggle("Predict first", key=key, help=help, persist_state="session")
