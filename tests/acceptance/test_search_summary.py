from __future__ import annotations

from typing import TYPE_CHECKING, Literal

import pytest
from playwright.sync_api import expect

if TYPE_CHECKING:
    from collections.abc import Callable

    from acceptance.built_sites import BuiltSite
    from playwright.sync_api import Browser


@pytest.mark.browser
@pytest.mark.parametrize("theme", ["maatlog-base", "maatlog-default"])
@pytest.mark.parametrize("color_scheme", ["light", "dark"])
def test_search_shows_matching_passage(
    built_site: Callable[..., BuiltSite],
    shared_browser: Browser,
    theme: str,
    color_scheme: Literal["light", "dark"],
) -> None:
    base_url = built_site(theme=theme).base_url
    query = "parity"
    with shared_browser.new_context(color_scheme=color_scheme) as context:
        page = context.new_page()
        post = context.new_page()
        page.goto(f"{base_url}search.html?q={query}")
        results = page.locator("#search-results")
        expect(results.locator("li > a")).to_have_count(2)

        # Both posts have the same title. Each link gets its own asynchronous summary.
        for path in ("posts/rst-post.html", "posts/md-post.html"):
            post.goto(base_url + path)
            passage = post.locator(".maatlog-post-body p").filter(has_text=query).inner_text()
            summary = results.locator(f'a[href="{path}"] + .context')
            expect(summary).to_be_visible()
            expect(summary).to_contain_text(passage)

            match = summary.locator(".highlighted")
            expect(match).to_have_text(query)
            expect(match).to_be_visible()
            for prop in ("background-color", "color", "font-weight"):
                surrounding = summary.evaluate("(el, prop) => getComputedStyle(el).getPropertyValue(prop)", prop)
                expect(match).not_to_have_css(prop, surrounding)

            # The snippets reach the end of these short posts, just before the navigation.
            older = post.locator(".maatlog-nav-older")
            expect(older).to_be_visible()
            assert older.inner_text().split()[0] not in summary.inner_text()
