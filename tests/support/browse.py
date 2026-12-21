"""A spec with one object of each type and its design layer; helpers to build and read its site."""

import html
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

from support.specs import MINIMAL, git_init, marker

VISION_MD = """\
## Demo outcome – zażółć

<!-- origo
id: VISION_DEMO
kind: outcome
status: approved
source: Marcin, *demo*
-->
- first item that wraps
  onto a second line with `code`
- second item

## Invoicing

<!-- origo
id: VISION_OUT_INVOICING
kind: out_of_scope
status: approved
-->
"""

STORIES = """\
- id: STORY_BOOKING
  type: story
  title: Rezerwacja wizyty – zażółć gęślą jaźń
  status: approved
  vision: [VISION_DEMO]
  actor: [ROLE_CLIENT]
  uses_screen: [SCREEN_CALENDAR]
  significance: must
  so_that: I keep my day
  want: to book *a* `slot` _now_ |x| \\ fast
- id: REQ_NO_DOUBLE_BOOKING
  type: req
  title: No double booking
  parent: STORY_BOOKING
  status: approved
  implemented_by: [src/booking.py, src/calendar.py::book]
  description: |
    *bold* `code` _under_ |pipe| \\ backslash
    .. note:: not a directive
    - not a bullet
    1. not a list
    ends in::
  acceptance:
    - given: two clients
      when: both book one slot
      then: the second is refused
  failure_cases:
    - a refused booking is not saved
- id: TEST_DOUBLE_BOOKING
  type: test
  title: Double booking test
  status: approved
  verifies: [REQ_NO_DOUBLE_BOOKING]
"""

QUESTIONS = """\
- id: OQ_PAYMENTS
  type: open_question
  title: 'Pay *now* or `later` _x_ |y| \\ z'
  status: resolved
  resolution: Pay on site.
  alternatives:
    - Pay online
    - Pay by invoice
  rationale: The shop has no card reader yet.
  affects: [STORY_BOOKING, VISION_DEMO]
"""

BROWSE: dict[str, str] = {
    "project.yaml": 'name: "Wizyty – O\'Brien *demo*"\nschema_version: 0\nlanguage: pl\n',
    "vision.md": VISION_MD,
    "roles.yaml": "- id: ROLE_CLIENT\n  type: role\n  title: Klient\n  status: approved\n",
    "screens.yaml": (
        "- id: SCREEN_CALENDAR\n  type: screen\n  title: Kalendarz\n  status: approved\n"
    ),
    "stories/STORY_BOOKING.yaml": STORIES,
    "questions.yaml": QUESTIONS,
}

ARCHITECTURE = """\
- id: ARCH_BOOKING
  type: arch
  title: Booking service
  status: approved
  satisfies: [REQ_NO_DOUBLE_BOOKING]
  uses: [ARCH_CALENDAR]
  location: [src]
  acceptance:
    - given: a slot already booked
      when: the service checks a second booking of it
      then: the service refuses the second booking
  failure_cases:
    - a calendar that cannot be reached blocks every new booking
- id: ARCH_CALENDAR
  type: arch
  title: Calendar service
  status: approved
  satisfies: [REQ_NO_DOUBLE_BOOKING]
  acceptance:
    - given: a slot is asked for
      when: the calendar is read
      then: the calendar answers with the slot's state
  failure_cases:
    - a slot read while the calendar is down gets no answer
"""

UNITS = """\
- id: DESIGN_CALENDAR_SYNC
  type: design
  title: Calendar sync
  status: approved
  part_of: ARCH_BOOKING
- id: DESIGN_SLOT_CHECK
  type: design
  title: Slot check
  status: approved
  part_of: ARCH_BOOKING
"""

BROWSE_DESIGN: dict[str, str] = {
    "docs/design/architecture.yaml": ARCHITECTURE,
    "docs/design/ARCH_BOOKING.yaml": UNITS,
}

MINIMAL_ACTOR = {
    **MINIMAL,
    "stories/STORY_A.yaml": MINIMAL["stories/STORY_A.yaml"].replace(
        "  vision: [VISION_X]\n", "  vision: [VISION_X]\n  actor: [ROLE_USER]\n"
    ),
}

HEADER = re.compile(
    r"^(vision|role|story|screen|req|test|open_question|arch|design): .+ "
    r"(VISION|ROLE|STORY|SCREEN|REQ|TEST|OQ|ARCH|DESIGN)_[A-Z0-9_]+$"
)


def write_browse(root: Path) -> Path:
    """Write BROWSE under root/spec, BROWSE_DESIGN and the two cited code files under root.

    Make root a repository; src/calendar.py implements DESIGN_CALENDAR_SYNC, and
    tests/test_booking.py verifies REQ_NO_DOUBLE_BOOKING (line 1) and DESIGN_CALENDAR_SYNC
    (line 2). Return the spec dir.
    """
    git_init(root)
    spec_dir = root / "spec"
    files = {**{f"spec/{name}": text for name, text in BROWSE.items()}, **BROWSE_DESIGN}
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for code in ("src/booking.py", "src/calendar.py"):
        (root / code).parent.mkdir(parents=True, exist_ok=True)
        (root / code).write_text("", encoding="utf-8")
    (root / "src/calendar.py").write_text(
        "# " + marker("implements", "DESIGN_CALENDAR_SYNC") + "\n", encoding="utf-8"
    )
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests/test_booking.py").write_text(
        "# " + marker("verifies", "REQ_NO_DOUBLE_BOOKING") + "\n"
        "# " + marker("verifies", "DESIGN_CALENDAR_SYNC") + "\n",
        encoding="utf-8",
    )
    return spec_dir


def sphinx_build(src: Path, out: Path) -> subprocess.CompletedProcess[str]:
    """Build the project in a subprocess, so no Sphinx-Needs state carries over."""
    command = [sys.executable, "-m", "sphinx", "-W", "-b", "html", "-q", str(src), str(out)]
    return subprocess.run(command, capture_output=True, text=True)


def site_text(out: Path, page: str = "index.html") -> str:
    """The text of a page: tags removed, entities decoded, blank lines collapsed."""
    raw = (out / page).read_text(encoding="utf-8")
    lines = [line.rstrip() for line in html.unescape(re.sub(r"<[^>]+>", "", raw)).splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines))


class _Tables(HTMLParser):
    """Collect every table of a page as its caption and its rows of cell texts."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[tuple[str, list[list[str]]]] = []
        self._caption: str | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self.tables.append(("", []))
        elif tag == "caption":
            self._caption = ""
        elif tag == "tr" and self.tables:
            self.tables[-1][1].append([])
        elif tag in ("th", "td") and self.tables and self.tables[-1][1]:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "caption" and self._caption is not None:
            text = " ".join(self._caption.split()).removesuffix("¶").strip()  # the permalink
            self.tables[-1] = (text, self.tables[-1][1])
            self._caption = None
        elif tag in ("th", "td") and self._cell is not None:
            self.tables[-1][1][-1].append(" ".join("".join(self._cell).split()))
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._caption is not None:
            self._caption += data
        elif self._cell is not None:
            self._cell.append(data)


def table_rows(out: Path, page: str, caption: str) -> list[list[str]]:
    """The cell texts of the table with this caption, header row first."""
    parser = _Tables()
    parser.feed((out / page).read_text(encoding="utf-8"))
    return next(rows for text, rows in parser.tables if text == caption)


def need_block(text: str, nid: str) -> str:
    """The text from the header line that ends in ` <nid>` up to the next header line."""
    block: list[str] = []
    inside = False
    for line in text.splitlines():
        if HEADER.match(line):
            if inside:
                break
            inside = line.endswith(f" {nid}")
        if inside:
            block.append(line)
    return "\n".join(block)
