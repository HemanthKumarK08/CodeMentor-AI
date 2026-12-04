import re
import html
from typing import Dict, Any


class DocumentationExporter:
    """Formats and exports generated documentation into Markdown and sanitized HTML."""

    @classmethod
    def export_markdown(cls, title: str, content: str) -> Dict[str, Any]:
        """Prepares a downloadable Markdown artifact."""
        clean_title = re.sub(r"[^\w\-_\. ]", "_", title).strip().replace(" ", "_")
        filename = f"{clean_title}.md"
        return {
            "format": "markdown",
            "filename": filename,
            "content": content,
            "mime_type": "text/markdown",
        }

    @classmethod
    def export_html(cls, title: str, content: str) -> Dict[str, Any]:
        """Converts Markdown to a standalone, sanitized HTML document with dark-theme styling."""
        clean_title = re.sub(r"[^\w\-_\. ]", "_", title).strip().replace(" ", "_")
        filename = f"{clean_title}.html"

        # Sanitize raw script or iframe tags from content before rendering
        sanitized_content = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", content, flags=re.DOTALL | re.IGNORECASE)
        sanitized_content = re.sub(r"<\s*iframe[^>]*>.*?<\s*/\s*iframe\s*>", "", sanitized_content, flags=re.DOTALL | re.IGNORECASE)
        sanitized_content = re.sub(r"javascript:\s*", "", sanitized_content, flags=re.IGNORECASE)

        # Basic markdown line processing for HTML wrapper
        html_body_lines = []
        in_code_block = False
        for line in sanitized_content.splitlines():
            if line.startswith("```"):
                if in_code_block:
                    html_body_lines.append("</code></pre>")
                    in_code_block = False
                else:
                    lang = line[3:].strip()
                    html_body_lines.append(f'<pre><code class="language-{html.escape(lang)}">')
                    in_code_block = True
            elif in_code_block:
                html_body_lines.append(html.escape(line))
            elif line.startswith("# "):
                html_body_lines.append(f"<h1>{html.escape(line[2:])}</h1>")
            elif line.startswith("## "):
                html_body_lines.append(f"<h2>{html.escape(line[3:])}</h2>")
            elif line.startswith("### "):
                html_body_lines.append(f"<h3>{html.escape(line[4:])}</h3>")
            elif line.startswith("- "):
                html_body_lines.append(f"<li>{html.escape(line[2:])}</li>")
            elif not line.strip():
                html_body_lines.append("<br/>")
            else:
                html_body_lines.append(f"<p>{html.escape(line)}</p>")

        if in_code_block:
            html_body_lines.append("</code></pre>")

        body_html = "\n".join(html_body_lines)

        full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — CodeMentor AI</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      line-height: 1.6;
      color: #e2e8f0;
      background-color: #0f172a;
      max-width: 900px;
      margin: 0 auto;
      padding: 2rem 1.5rem;
    }}
    h1, h2, h3, h4 {{ color: #38bdf8; margin-top: 1.5rem; }}
    h1 {{ border-bottom: 1px solid #334155; padding-bottom: 0.5rem; }}
    pre {{ background: #1e293b; padding: 1rem; border-radius: 8px; overflow-x: auto; border: 1px solid #334155; }}
    code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 0.9em; }}
    p code {{ background: #1e293b; padding: 0.2rem 0.4rem; border-radius: 4px; color: #f43f5e; }}
    table {{ width: 100%; border-collapse: collapse; margin: 1rem 0; }}
    th, td {{ border: 1px solid #334155; padding: 0.5rem 0.75rem; text-align: left; }}
    th {{ background: #1e293b; color: #38bdf8; }}
    li {{ margin-left: 1.5rem; }}
  </style>
</head>
<body>
  {body_html}
</body>
</html>"""

        return {
            "format": "html",
            "filename": filename,
            "content": full_html,
            "mime_type": "text/html",
        }
