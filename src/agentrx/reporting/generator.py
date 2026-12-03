"""Report generator - orchestrates HTML and JSON rendering."""

from pathlib import Path

from agentrx.config import AgentRXSettings
from agentrx.recon.models import ReconReport

from .html.renderer import HTMLRenderer
from .json.renderer import JSONRenderer


class ReportGenerator:
    """Generates reconnaissance reports in multiple formats."""

    def __init__(self, settings: AgentRXSettings):
        self.settings = settings
        self.html_renderer = HTMLRenderer()
        self.json_renderer = JSONRenderer()

    async def generate(
        self,
        report: ReconReport,
        output_format: str = "both",
    ) -> dict[str, Path]:
        """
        Generate reports in specified format(s).

        Args:
            report: The ReconReport to generate
            output_format: "json", "html", or "both"

        Returns:
            Dictionary mapping format to output path
        """
        paths = {}

        if output_format in ("json", "both"):
            paths["json"] = self.json_renderer.render(report)

        if output_format in ("html", "both"):
            paths["html"] = self.html_renderer.render(report)

        return paths
