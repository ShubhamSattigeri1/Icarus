"""Screenshot capture utilities."""

from pathlib import Path

from playwright.async_api import Page as PlaywrightPage

from agentrx.exceptions import ScreenshotError


async def capture_screenshot(
    page: PlaywrightPage,
    path: Path,
    full_page: bool = True,
) -> Path:
    """
    Capture a screenshot of the page.

    Args:
        page: Playwright page
        path: Output file path
        full_page: Whether to capture full page or just viewport

    Returns:
        Path to the saved screenshot
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        await page.screenshot(
            path=str(path),
            full_page=full_page,
            type="png" if path.suffix.lower() == ".png" else "jpeg",
        )
    except Exception as e:
        raise ScreenshotError(f"Failed to capture screenshot: {e}") from e
    return path


async def capture_element_screenshot(
    page: PlaywrightPage,
    selector: str,
    path: Path,
) -> Path:
    """
    Capture a screenshot of a specific element.

    Args:
        page: Playwright page
        selector: CSS selector for the element
        path: Output file path

    Returns:
        Path to the saved screenshot
    """
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        element = page.locator(selector)
        await element.screenshot(path=str(path))
    except Exception as e:
        raise ScreenshotError(f"Failed to capture element screenshot: {e}") from e
    return path
