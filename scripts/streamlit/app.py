"""Interactive visualisations for the discrete mathematics course.

Run from the repository root with:

    streamlit run scripts/app.py

Each page lives in app_pages/, and shared helpers in common.py. Every rendered
scene of the Manim scripts in manim/ also gets its own page, with its video
(see animations.py). The graph-theory tools are standalone web pages instead:
graph/graph_editor.html, graph/centrality.html and graph/fog_route.html.

build_stlite.py turns this app into a static web page, where Python runs in the
browser (stlite).
"""

import sys
from pathlib import Path

import streamlit as st

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))  # so that the pages find common.py, wherever this runs

from animations import Animation, find_rendered, from_manifest, site_base  # noqa: E402
from common import IN_BROWSER  # noqa: E402

st.set_page_config(
    page_title="Discrete maths", page_icon=":material/school:", layout="wide"
)

# --------------------------------------------------------------------------- #
# Manim animations                                                            #
# --------------------------------------------------------------------------- #


def video_page(animation: Animation):
    def page() -> None:
        st.video(animation.video)

    return page


def animation_pages() -> dict[str, list]:
    """One page per rendered scene of the scripts in manim/."""
    sections: dict[str, list] = {}
    for animation in from_manifest(HERE) if IN_BROWSER else find_rendered(HERE):
        sections.setdefault(animation.section, []).append(
            st.Page(
                video_page(animation),
                title=animation.title,
                icon=":material/movie:",
                url_path=animation.slug,
            )
        )
    return sections


# --------------------------------------------------------------------------- #
# Interactive pages                                                           #
# --------------------------------------------------------------------------- #

pages = {
    "1 · Sets": [
        st.Page(
            "app_pages/venn.py",
            title="Venn diagrams and bit vectors",
            icon=":material/join_inner:",
        ),
    ],
    "2 · Relations": [
        st.Page(
            "app_pages/relations.py",
            title="Relation sandbox",
            icon=":material/hub:",
        ),
        st.Page(
            "app_pages/hidden_rule.py",
            title="Guess the hidden rule",
            icon=":material/psychology:",
        ),
        st.Page(
            "app_pages/hasse.py",
            title="Hasse diagrams",
            icon=":material/account_tree:",
        ),
    ],
    "3 · Number theory": [
        st.Page(
            "app_pages/water_jugs.py",
            title="Water jugs",
            icon=":material/water_drop:",
        ),
    ],
    "4 · Counting": [
        st.Page(
            "app_pages/counting_tree.py",
            title="Counting with decision trees",
            icon=":material/schema:",
        ),
    ],
    "5 · Sequences": [
        st.Page(
            "app_pages/hanoi.py",
            title="Tower of Hanoi",
            icon=":material/stacks:",
        ),
    ],
}

# Animations go after the interactive pages of their section.
for section, videos in animation_pages().items():
    break
    pages.setdefault(section, []).extend(videos)

page = st.navigation(pages)
if IN_BROWSER:
    base = site_base(HERE)
    st.sidebar.caption(
        f"Graph theory: [graph editor]({base}graph/graph_editor.html) · "
        f"[centralities]({base}graph/centrality.html) · "
        f"[shortest route in the fog]({base}graph/fog_route.html)"
    )
else:
    st.sidebar.caption(
        "Graph theory: open `graph/graph_editor.html`, `graph/centrality.html` and "
        "`graph/fog_route.html` in a web browser."
    )
page.run()
