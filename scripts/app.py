"""Interactive visualisations for the discrete mathematics course.

Run from the repository root with:

    streamlit run scripts/app.py

Each page lives in app_pages/, and shared helpers in common.py. Every rendered
scene of the Manim scripts in manim/ also gets its own page, with its video. The graph-theory
tools are standalone web pages instead: open graph/graph_editor.html or
graph/centrality.html in a browser.
"""

import re
from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="Discrete maths", page_icon=":material/school:", layout="wide"
)

# --------------------------------------------------------------------------- #
# Manim animations                                                            #
# --------------------------------------------------------------------------- #

HERE = Path(__file__).parent
MANIM_DIR = HERE / "manim"
# Manim writes to media/videos/<script>/<quality>/<Scene>.mp4, relative to where it
# was run: from scripts/ or from scripts/manim/.
MEDIA_DIRS = [HERE / "media" / "videos", MANIM_DIR / "media" / "videos"]

# Navigation section of each Manim script (others go to a separate section).
ANIMATION_SECTIONS = {
    "clock": "3 · Number theory",
    "euclid_tiling": "3 · Number theory",
}
ANIMATION_TITLES = {
    "Clock": "Clock arithmetic (animation)",
    "EuclidTilingCoprime": "Euclid's algorithm, coprime case (animation)",
    "EuclidBezout": "Bézout coefficients (animation)",
    "EuclidBezoutCoprime": "Bézout coefficients and inverses (animation)",
}


def video_page(path: Path):
    def page() -> None:
        st.video(str(path))

    return page


def animation_pages() -> dict[str, list]:
    """One page per rendered scene of the scripts in manim/, in its best available quality."""
    best: dict[tuple[str, str], tuple[tuple[int, float], Path]] = {}
    for script in sorted(MANIM_DIR.glob("*.py")):
        for media in MEDIA_DIRS:
            for video in (media / script.stem).glob("*/*.mp4"):
                match = re.match(r"(\d+)p", video.parent.name)
                rank = (int(match.group(1)) if match else 0, video.stat().st_mtime)
                key = (script.stem, video.stem)
                if key not in best or rank > best[key][0]:
                    best[key] = (rank, video)

    sections: dict[str, list] = {}
    for (stem, scene), (_, video) in sorted(best.items()):
        title = ANIMATION_TITLES.get(
            scene, re.sub(r"(?<!^)(?=[A-Z])", " ", scene).capitalize()
        )
        sections.setdefault(ANIMATION_SECTIONS.get(stem, "Animations"), []).append(
            st.Page(
                video_page(video),
                title=title,
                icon=":material/movie:",
                url_path=f"{stem}_{scene}".lower(),
                help=f"Manim animation {scene}, from manim/{stem}.py.",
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
            help="Set operations drawn as Venn diagrams and computed on bit vectors, with a quiz.",
        ),
    ],
    "2 · Relations": [
        st.Page(
            "app_pages/relations.py",
            title="Relation sandbox",
            icon=":material/hub:",
            help="Build a relation in its adjacency matrix and check its properties, closures and powers.",
        ),
        st.Page(
            "app_pages/hidden_rule.py",
            title="Guess the hidden rule",
            icon=":material/psychology:",
            help="Sort numbers into equivalence classes to discover a hidden relation.",
        ),
        st.Page(
            "app_pages/hasse.py",
            title="Hasse diagrams",
            icon=":material/account_tree:",
            help="Simplify the graph of a partial order step by step into its Hasse diagram, and find extremal elements.",
        ),
    ],
    "3 · Number theory": [],
    "4 · Counting": [
        st.Page(
            "app_pages/counting_tree.py",
            title="Counting with decision trees",
            icon=":material/schema:",
            help="Product, sum and division rules on decision trees, built one decision at a time.",
        ),
    ],
    "5 · Sequences": [
        st.Page(
            "app_pages/recurrence.py",
            title="Recurrence unroller",
            icon=":material/repeat:",
            help="Compute the terms of a linear recurrence, unroll it by substitution, and count the calls of a naive recursion.",
        ),
    ],
}

# Animations go after the interactive pages of their section.
for section, videos in animation_pages().items():
    pages.setdefault(section, []).extend(videos)

page = st.navigation(pages)
st.sidebar.caption(
    "Graph theory: open `graph/graph_editor.html` and `graph/centrality.html` in a web browser."
)
page.run()
