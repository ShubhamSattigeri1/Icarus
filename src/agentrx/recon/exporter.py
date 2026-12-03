"""JSON export for reconnaissance reports."""

import json
from datetime import UTC, datetime
from pathlib import Path

from agentrx.config import get_settings

from .models import ReconReport


def export_json(report: ReconReport, output_path: Path | None = None) -> Path:
    """
    Export a reconnaissance report to JSON.

    Args:
        report: The ReconReport to export
        output_path: Optional custom output path

    Returns:
        Path to the exported JSON file
    """
    settings = get_settings()

    if output_path is None:
        timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        safe_url = "".join(c if c.isalnum() else "_" for c in report.base_url)[:50]
        filename = f"recon_{safe_url}_{timestamp}.json"
        output_path = settings.output_dir / "reports" / filename

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert to dict with proper serialization
    data = report.model_dump(mode="json")

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    return output_path
