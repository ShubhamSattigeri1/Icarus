"""HTML report renderer using Jinja2."""

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from agentrx import __version__
from agentrx.config import PROJECT_URL, get_settings
from agentrx.recon.models import ReconReport


class HTMLRenderer:
    """Renders reconnaissance reports as HTML."""

    def __init__(self, template_dir: Path | None = None):
        get_settings()
        self.template_dir = template_dir or (Path(__file__).parent / "templates")
        self.template_dir.mkdir(parents=True, exist_ok=True)

        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

        self._ensure_default_template()

    def _ensure_default_template(self) -> None:
        """Create default template if it doesn't exist."""
        template_path = self.template_dir / "report.html"
        if not template_path.exists():
            template_path.write_text(DEFAULT_TEMPLATE, encoding="utf-8")

    def render(self, report: ReconReport, output_path: Path | None = None) -> Path:
        """
        Render report to HTML file.

        Args:
            report: The ReconReport to render
            output_path: Optional custom output path

        Returns:
            Path to the generated HTML file
        """
        if output_path is None:
            settings = get_settings()
            timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
            safe_url = "".join(c if c.isalnum() else "_" for c in report.base_url)[:50]
            filename = f"recon_{safe_url}_{timestamp}.html"
            output_path = settings.output_dir / "reports" / filename

        output_path.parent.mkdir(parents=True, exist_ok=True)

        template = self.env.get_template("report.html")
        html = template.render(
            report=report,
            generated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
            version=__version__,
            project_url=PROJECT_URL,
        )

        with output_path.open("w", encoding="utf-8") as f:
            f.write(html)

        return output_path


DEFAULT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AgentRTX Reconnaissance Report - {{ report.base_url }}</title>
    <style>
        * { box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; max-width: 1200px; margin: 0 auto; padding: 20px; background: #f5f5f5; }
        .container { background: white; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); overflow: hidden; }
        header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; }
        h1 { margin: 0; font-size: 2em; }
        .meta { opacity: 0.9; margin-top: 10px; font-size: 0.95em; }
        .section { padding: 25px; border-bottom: 1px solid #eee; }
        .section:last-child { border-bottom: none; }
        h2 { margin-top: 0; color: #667eea; font-size: 1.5em; }
        .summary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 15px; }
        .stat-card { background: #f8f9fa; border-radius: 6px; padding: 20px; text-align: center; }
        .stat-value { font-size: 2.5em; font-weight: bold; color: #667eea; }
        .stat-label { color: #666; font-size: 0.9em; margin-top: 5px; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }
        th { background: #f8f9fa; font-weight: 600; color: #555; }
        tr:hover { background: #f8f9fa; }
        .badge { display: inline-block; padding: 3px 8px; border-radius: 12px; font-size: 0.75em; font-weight: 600; }
        .badge-error { background: #fee; color: #c00; }
        .badge-warning { background: #ffeeba; color: #856404; }
        .badge-success { background: #d4edda; color: #155724; }
        .badge-info { background: #cce5ff; color: #004085; }
        .screenshot { max-width: 100%; border-radius: 4px; border: 1px solid #ddd; margin-top: 10px; }
        .element-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 10px; }
        .element-card { background: #f8f9fa; border-radius: 4px; padding: 12px; font-size: 0.85em; }
        .element-type { background: #667eea; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; }
        .url { font-family: monospace; font-size: 0.9em; color: #667eea; word-break: break-all; }
        .error-text { color: #c00; font-family: monospace; font-size: 0.85em; }
        .route-failed { background: #fff8f8; }
        .route-failed td { border-color: #ffcccc; }
        .collapsible { cursor: pointer; }
        .collapsible + .content { display: none; }
        .collapsible.open + .content { display: block; }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🔍 AgentRTX Reconnaissance Report</h1>
            <div class="meta">
                <strong>Target:</strong> <a href="{{ report.base_url }}" target="_blank" style="color: #fff;">{{ report.base_url }}</a><br>
                <strong>Generated:</strong> {{ generated_at }}<br>
                <strong>Duration:</strong> {{ "%.2f"|format(report.duration_seconds) }}s<br>
                <strong>Routes Discovered:</strong> {{ report.summary.total_routes }}
            </div>
        </header>

        <div class="section">
            <h2>📊 Summary</h2>
            <div class="summary-grid">
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.total_routes }}</div>
                    <div class="stat-label">Routes</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.successful_routes }}</div>
                    <div class="stat-label">Successful</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.timeout_routes }}</div>
                    <div class="stat-label">Timeouts</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.failed_routes }}</div>
                    <div class="stat-label">Failed</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.skipped_routes }}</div>
                    <div class="stat-label">Skipped</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.total_elements }}</div>
                    <div class="stat-label">Elements</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.total_forms }}</div>
                    <div class="stat-label">Forms</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.total_inputs }}</div>
                    <div class="stat-label">Inputs</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.total_console_errors }}</div>
                    <div class="stat-label">Console Errors</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.total_failed_requests }}</div>
                    <div class="stat-label">Failed Requests</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value">{{ report.summary.max_depth_reached }}</div>
                    <div class="stat-label">Max Depth</div>
                </div>
            </div>
        </div>

        <div class="section">
            <h2>🗺️ Discovered Routes</h2>
            <table>
                <thead>
                    <tr>
                        <th>Depth</th>
                        <th>URL</th>
                        <th>Title</th>
                        <th>Elements</th>
                        <th>Forms</th>
                        <th>Status</th>
                        <th>Errors</th>
                        <th>Failed Reqs</th>
                    </tr>
                </thead>
                <tbody>
                    {% for route in report.routes %}
                    <tr class="{{ 'route-failed' if route.status != 'success' else '' }}">
                        <td><span class="badge badge-info">{{ route.depth }}</span></td>
                        <td class="url">{{ route.url }}</td>
                        <td>{{ route.title or '—' }}</td>
                        <td>{{ route.elements|length }}</td>
                        <td>{{ route.forms|length }}</td>
                        <td>
                            <span class="badge badge-{{ 'success' if route.status == 'success' else 'error' if route.status == 'failed' else 'warning' if route.status == 'timeout' else 'info' }}">
                                {{ route.status }}
                            </span>
                        </td>
                        <td><span class="badge badge-error">{{ route.console_errors|length }}</span></td>
                        <td><span class="badge badge-warning">{{ route.failed_requests|length }}</span></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        {% for route in report.routes %}
        <div class="section">
            <h2 class="collapsible open" onclick="this.classList.toggle('open'); this.nextElementSibling.classList.toggle('open');">
                📄 {{ route.url }} {% if route.title %}({{ route.title }}){% endif %}
            </h2>
            <div class="content open">
                <p><strong>Depth:</strong> {{ route.depth }} | <strong>Parent:</strong> {{ route.parent_url or '—' }}</p>

                {% if route.screenshot %}
                <img src="{{ route.screenshot }}" alt="Screenshot of {{ route.url }}" class="screenshot">
                {% endif %}

                {% if route.headings %}
                <h3>Headings</h3>
                <ul>
                    {% for h in route.headings %}
                    <li><strong>H{{ h.level }}:</strong> {{ h.text }}</li>
                    {% endfor %}
                </ul>
                {% endif %}

                {% if route.forms %}
                <h3>Forms ({{ route.forms|length }})</h3>
                {% for form in route.forms %}
                <div style="margin-bottom: 15px; padding: 10px; background: #f8f9fa; border-radius: 4px;">
                    <p><strong>Action:</strong> <span class="url">{{ form.action or 'current page' }}</span> | <strong>Method:</strong> {{ form.method }}</p>
                    {% if form.inputs %}
                    <table>
                        <thead><tr><th>Name</th><th>Type</th><th>Required</th><th>Placeholder</th></tr></thead>
                        <tbody>
                            {% for inp in form.inputs %}
                            <tr>
                                <td>{{ inp.name or '—' }}</td>
                                <td><span class="badge badge-info">{{ inp.type }}</span></td>
                                <td>{% if inp.required %}<span class="badge badge-error">Required</span>{% else %}Optional{% endif %}</td>
                                <td>{{ inp.placeholder or '—' }}</td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                    {% endif %}
                </div>
                {% endfor %}
                {% endif %}

                {% if route.elements %}
                <h3>Interactive Elements ({{ route.elements|length }})</h3>
                <div class="element-list">
                    {% for elem in route.elements %}
                    <div class="element-card">
                        <span class="element-type">{{ elem.type }}</span> <strong>{{ elem.tag }}</strong>
                        {% if elem.text %}<br><small>{{ elem.text|truncate(50) }}</small>{% endif %}
                        <br><small class="url">{{ elem.selector }}</small>
                    </div>
                    {% endfor %}
                </div>
                {% endif %}

                {% if route.console_errors %}
                <h3>Console Errors ({{ route.console_errors|length }})</h3>
                <ul>
                    {% for err in route.console_errors %}
                    <li><span class="badge badge-error">{{ err.type }}</span> <span class="error-text">{{ err.text }}</span> {% if err.location %}<small>@ {{ err.location }}</small>{% endif %}</li>
                    {% endfor %}
                </ul>
                {% endif %}

                {% if route.failed_requests %}
                <h3>Failed Requests ({{ route.failed_requests|length }})</h3>
                <ul>
                    {% for req in route.failed_requests %}
                    <li><strong>{{ req.method }}</strong> <span class="url">{{ req.url }}</span> {% if req.status %}<span class="badge badge-error">{{ req.status }}</span>{% endif %} <span class="error-text">{{ req.error }}</span></li>
                    {% endfor %}
                </ul>
                {% endif %}
            </div>
        </div>
        {% endfor %}

        <div class="footer">
            Generated by <a href="{{ project_url }}" target="_blank">AgentRTX</a> v{{ version }} on {{ generated_at }}
        </div>
    </div>

    <script>
        document.querySelectorAll('.collapsible').forEach(btn => {
            btn.addEventListener('click', () => {
                btn.classList.toggle('open');
                const content = btn.nextElementSibling;
                content.classList.toggle('open');
            });
        });
    </script>
</body>
</html>
"""
