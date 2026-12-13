# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Execute every ```python block of docs/reading-guide/80-library-api.md in order."""

import pathlib
import re
import warnings

warnings.filterwarnings("ignore")

DOC = pathlib.Path(__file__).parents[1] / "docs" / "reading-guide" / "80-library-api.md"


def test_api_doc_examples_run():
    blocks = re.findall(r"```python\n(.*?)```", DOC.read_text(), re.S)
    assert len(blocks) >= 6
    ns: dict = {}
    for b in blocks:
        exec(compile(b, str(DOC), "exec"), ns)  # noqa: S102 - our own documentation
    assert ns["fc"].events
    assert "## Placements" in ns["text"]
    assert ns["r"] and ns["reloc_angles"]
    assert ns["vchart"].d1_chart.planets
    assert ns["events_caps"]
