"""Browser regression for figures placed in table cells (Issue #36)."""

from __future__ import annotations

from io import BytesIO
from typing import TYPE_CHECKING, TypedDict, cast

import pytest
from conftest import ProjectFactory
from PIL import Image

if TYPE_CHECKING:
    from playwright.sync_api import Browser

# Sub-pixel layout noise only.
TOLERANCE_PX = 1.5

PAGE_RST = """Figures
=======

.. list-table::
   :widths: 1 9

   * - .. figure:: /pic.png
     - .. figure:: /pic.png
          :align: center
          :figwidth: 50%
"""

# 列幅を固定して左の列を狭くし、サイト側で figure の位置を決める利用者の CSS。
SITE_CSS = """
.maatlog-layout-main .maatlog-table-wrapper > table.docutils { table-layout: fixed; width: 100%; }
figure.align-center { margin-inline: auto; }
"""


class Box(TypedDict):
    left: float
    width: float


class CellFigure(TypedDict):
    cell: Box
    figure: Box
    image: Box


_MEASURE_JS = """(cells) => cells.map((cell) => {
  const box = (element) => {
    const rect = element.getBoundingClientRect();
    return { left: rect.left, width: rect.width };
  };
  const style = getComputedStyle(cell);
  const outer = box(cell);
  const paddingLeft = parseFloat(style.paddingLeft);
  return {
    cell: {
      left: outer.left + paddingLeft,
      width: outer.width - paddingLeft - parseFloat(style.paddingRight),
    },
    figure: box(cell.querySelector("figure")),
    image: box(cell.querySelector("img")),
  };
})"""


def _picture() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (900, 600), "steelblue").save(buffer, "PNG")
    return buffer.getvalue()


def _center(box: Box) -> float:
    return box["left"] + box["width"] / 2


@pytest.mark.browser
def test_figures_in_table_cells_use_the_cell_width(make_project: ProjectFactory, shared_browser: Browser) -> None:
    """A narrow cell still shows its image, and the site's own figure placement keeps winning."""
    result = make_project(
        files={"figures.rst": PAGE_RST, "pic.png": _picture(), "_static/site.css": SITE_CSS},
        config={"html_static_path": ["_static"], "html_css_files": ["site.css"]},
        theme="maatlog-default",
    ).build()
    page = shared_browser.new_page(viewport={"width": 1280, "height": 900})
    try:
        page.goto(result.path("figures.html").resolve().as_uri(), wait_until="load")
        narrow, centered = cast(list[CellFigure], page.locator("table.docutils td").evaluate_all(_MEASURE_JS))
    finally:
        page.close()

    # 狭い列: 画像がセルの内側の幅いっぱいに表示される（余白が残ると幅 0 になる）。
    assert narrow["cell"]["width"] > 0, narrow
    assert abs(narrow["image"]["width"] - narrow["cell"]["width"]) <= TOLERANCE_PX, narrow
    # 広い列: サイトの CSS で中央に寄せた figure は中央のまま。
    assert centered["figure"]["width"] < centered["cell"]["width"] * 0.75, centered
    assert abs(_center(centered["figure"]) - _center(centered["cell"])) <= TOLERANCE_PX, centered
