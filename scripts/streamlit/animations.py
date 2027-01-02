"""Rendered Manim scenes, shown as video pages of the app.

No Streamlit here: this module is also used by build_stlite.py.

- Locally, the scenes of the scripts in manim/ are found on disk, where Manim
  rendered them (media/videos/<script>/<quality>/<Scene>.mp4).
- In the static (stlite) version, Python runs in the browser and can't see these
  files: build_stlite.py copies the videos next to the web page and lists them in
  animations.json, and the app gives their URLs to the video player.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

# Navigation section of each Manim script (others go to a separate section).
SECTIONS = {
    "clock": "3 · Number theory",
    "euclid_tiling": "3 · Number theory",
}
TITLES = {
    "Clock": "Clock arithmetic (animation)",
    "EuclidTilingCoprime": "Euclid's algorithm, coprime case (animation)",
    "EuclidBezout": "Bézout coefficients (animation)",
    "EuclidBezoutCoprime": "Bézout coefficients and inverses (animation)",
}
MANIFEST = "animations.json"  # list of the videos of the static version
SITE_INFO = "site.json"  # written by the web page: {"base": URL of the page's folder}


@dataclass(frozen=True)
class Animation:
    script: str  # stem of the Manim script, e.g. "euclid_tiling"
    scene: str  # scene class, e.g. "EuclidBezout"
    video: str  # local path, or URL in the static version

    @property
    def title(self) -> str:
        return TITLES.get(self.scene, re.sub(r"(?<!^)(?=[A-Z])", " ", self.scene).capitalize())

    @property
    def section(self) -> str:
        return SECTIONS.get(self.script, "Animations")

    @property
    def slug(self) -> str:
        return f"{self.script}_{self.scene}".lower()


def find_rendered(here: Path) -> list[Animation]:
    """Scenes of the scripts in here/manim/ rendered on disk, in their best quality.

    Manim writes to media/videos/<script>/<quality>/<Scene>.mp4, relative to where
    it was run: from scripts/ or from scripts/manim/.
    """
    manim_dir = here / "manim"
    media_dirs = [here / "media" / "videos", manim_dir / "media" / "videos"]
    best: dict[tuple[str, str], tuple[tuple[int, float], Path]] = {}
    for script in sorted(manim_dir.glob("*.py")):
        for media in media_dirs:
            for video in (media / script.stem).glob("*/*.mp4"):
                match = re.match(r"(\d+)p", video.parent.name)
                rank = (int(match.group(1)) if match else 0, video.stat().st_mtime)
                key = (script.stem, video.stem)
                if key not in best or rank > best[key][0]:
                    best[key] = (rank, video)
    return [Animation(script, scene, str(video)) for (script, scene), (_, video) in sorted(best.items())]


def site_base(here: Path) -> str:
    """URL of the folder of the static web page (with a trailing slash)."""
    return json.loads((here / SITE_INFO).read_text())["base"]


def from_manifest(here: Path) -> list[Animation]:
    """The videos of the static version, with their URLs."""
    path = here / MANIFEST
    if not path.exists():
        return []
    base = site_base(here)
    return [Animation(a["script"], a["scene"], base + a["file"]) for a in json.loads(path.read_text())]
