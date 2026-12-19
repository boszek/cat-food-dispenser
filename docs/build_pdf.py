#!/usr/bin/env python3
"""
Convert ASSEMBLY_INSTRUCTIONS.md into a styled, print-ready A4 PDF
(ASSEMBLY_INSTRUCTIONS.pdf) using local headless Google Chrome.

Zero external Python dependencies required (standard library only).
"""

import html
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD_PATH = os.path.join(ROOT, "ASSEMBLY_INSTRUCTIONS.md")
HTML_PATH = os.path.join(ROOT, "docs", "assembly_instructions.html")
PDF_PATH = os.path.join(ROOT, "ASSEMBLY_INSTRUCTIONS.pdf")


def inline_format(text: str) -> str:
    """Convert inline markdown (code, bold, italic, links) to HTML."""
    # Protect inline code first
    code_slots = []

    def _save_code(m):
        code_slots.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{len(code_slots) - 1}\x00"

    text = re.sub(r"`([^`]+)`", _save_code, text)
    text = html.escape(text)
    # Links [label](url)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        r'<a href="\2">\1</a>',
        text,
    )
    # Bold + italic
    text = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", text)
    # Bold
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)

    for idx, snippet in enumerate(code_slots):
        text = text.replace(f"\x00CODE{idx}\x00", snippet)
    return text


def resolve_asset_uri(src: str) -> str:
    abs_path = os.path.abspath(os.path.join(ROOT, src))
    return "file://" + abs_path


def markdown_to_html(md_text: str) -> str:
    lines = md_text.splitlines()
    out = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Blank line
        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", stripped):
            out.append("<hr/>")
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            cls = f' class="lang-{html.escape(lang)}"' if lang else ""
            out.append(f"<pre><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        # Headings
        hm = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            title = hm.group(2).strip()
            # Force clean page break before major sections (Section 4, 5, 7)
            cls = ""
            if lvl == 2 and any(title.startswith(p) for p in ("4. ", "5. ", "7. ")):
                cls = ' class="page-break"'
            out.append(f"<h{lvl}{cls}>{inline_format(title)}</h{lvl}>")
            i += 1
            continue

        # Standalone image ![alt](src)
        im = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if im:
            alt, src = im.group(1), im.group(2)
            uri = resolve_asset_uri(src)
            is_svg = src.lower().endswith(".svg")
            fig_cls = "figure svg-fig" if is_svg else "figure photo-fig"
            out.append(
                f'<figure class="{fig_cls}">'
                f'<img src="{uri}" alt="{html.escape(alt)}"/>'
                f"<figcaption>{html.escape(alt)}</figcaption>"
                f"</figure>"
            )
            i += 1
            continue

        # Blockquote / GitHub Alert callout
        if stripped.startswith(">"):
            bq_lines = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            alert_type = "note"
            alert_title = None
            if bq_lines:
                am = re.match(r"^\[!(CAUTION|WARNING|IMPORTANT|TIP|NOTE)\]\s*(.*)$", bq_lines[0])
                if am:
                    alert_type = am.group(1).lower()
                    alert_title = am.group(2).strip() or am.group(1).title()
                    bq_lines = bq_lines[1:]
            # Render inner blockquote paragraphs/lists cleanly
            inner_html = markdown_to_html("\n".join(bq_lines))
            hdr = f'<div class="callout-title">{html.escape(alert_title)}</div>' if alert_title else ""
            out.append(f'<div class="callout callout-{alert_type}">{hdr}{inner_html}</div>')
            continue

        # Markdown Table
        if "|" in stripped and i + 1 < n and re.match(r"^\|?[\s:\-|]+\|?$", lines[i + 1].strip()):
            header_cells = [c.strip() for c in stripped.strip("|").split("|")]
            align_raw = [c.strip() for c in lines[i + 1].strip().strip("|").split("|")]
            aligns = []
            for a in align_raw:
                if a.startswith(":") and a.endswith(":"):
                    aligns.append("center")
                elif a.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            i += 2
            rows = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1

            ths = "".join(
                f'<th style="text-align:{aligns[idx] if idx < len(aligns) else "left"}">{inline_format(c)}</th>'
                for idx, c in enumerate(header_cells)
            )
            body_rows = []
            for r in rows:
                tds = "".join(
                    f'<td style="text-align:{aligns[idx] if idx < len(aligns) else "left"}">{inline_format(c)}</td>'
                    for idx, c in enumerate(r)
                )
                body_rows.append(f"<tr>{tds}</tr>")
            out.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>")
            continue

        # Checklist (- [ ] ...)
        if re.match(r"^-\s+\[[ xX]\]\s+", stripped):
            items = []
            while i < n and re.match(r"^-\s+\[[ xX]\]\s+", lines[i].strip()):
                m = re.match(r"^-\s+\[([ xX])\]\s+(.*)$", lines[i].strip())
                checked = " checked" if m.group(1).lower() == "x" else ""
                items.append(
                    f'<li class="chk"><span class="box{checked}">☐</span><div>{inline_format(m.group(2))}</div></li>'
                )
                i += 1
            out.append(f'<ul class="checklist">{"".join(items)}</ul>')
            continue

        # Unordered list (supports 1-level nested bullets)
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < n and (re.match(r"^\s*[-*]\s+", lines[i])):
                raw = lines[i]
                indent = len(raw) - len(raw.lstrip(" "))
                text = re.sub(r"^\s*[-*]\s+", "", raw)
                if indent >= 2 and items:
                    items[-1] = items[-1][:-5] + f'<ul class="sublist"><li>{inline_format(text)}</li></ul></li>'
                else:
                    items.append(f"<li>{inline_format(text)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        # Ordered list (supports nested bullets and indented fenced code blocks beneath numbered steps)
        if re.match(r"^\d+\.\s+", stripped):
            start_num = int(re.match(r"^(\d+)\.\s+", stripped).group(1))
            items = []
            while i < n:
                raw = lines[i]
                st = raw.strip()
                if re.match(r"^\d+\.\s+", st):
                    text = re.sub(r"^\d+\.\s+", "", st)
                    items.append(f"<li>{inline_format(text)}</li>")
                    i += 1
                elif re.match(r"^\s{2,}[-*]\s+", raw) and items:
                    sub = re.sub(r"^\s*[-*]\s+", "", raw)
                    if items[-1].endswith("</ul></li>"):
                        items[-1] = items[-1][:-10] + f"<li>{inline_format(sub)}</li></ul></li>"
                    else:
                        items[-1] = items[-1][:-5] + f'<ul class="sublist"><li>{inline_format(sub)}</li></ul></li>'
                    i += 1
                elif re.match(r"^\s{2,}```", raw) and items:
                    lang = st[3:].strip()
                    code_lines = []
                    i += 1
                    while i < n and not lines[i].strip().startswith("```"):
                        # Strip up to 3 leading spaces of list indentation
                        code_lines.append(re.sub(r"^ {1,3}", "", lines[i]))
                        i += 1
                    i += 1
                    cls = f' class="lang-{html.escape(lang)}"' if lang else ""
                    block = f"<pre><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>"
                    items[-1] = items[-1][:-5] + block + "</li>"
                else:
                    break
            start_attr = f' start="{start_num}"' if start_num != 1 else ""
            out.append(f"<ol{start_attr}>{''.join(items)}</ol>")
            continue

        # Paragraph
        para = [stripped]
        i += 1
        while i < n and lines[i].strip() and not re.match(
            r"^(#{1,4}\s|```|>|\||-{3,}$|!\[|[-*]\s|\d+\.\s)", lines[i].strip()
        ):
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline_format(' '.join(para))}</p>")

    return "\n".join(out)


CSS = """
@page {
  size: A4 portrait;
  margin: 14mm 14mm 16mm 14mm;
  @top-left { content: ""; }
  @top-center { content: ""; }
  @top-right { content: ""; }
  @bottom-right {
    content: "Page " counter(page) " of " counter(pages);
    font-size: 8.5pt;
    color: #64748b;
  }
  @bottom-left {
    content: "Outdoor Automatic Cat Food Dispenser (v2) — Assembly & Electronics Guide";
    font-size: 8.5pt;
    color: #64748b;
  }
}

* { box-sizing: border-box; }
body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;
  font-size: 9.4pt;
  line-height: 1.46;
  color: #1e293b;
  margin: 0;
  padding: 0;
}

h1 {
  font-size: 19pt;
  font-weight: 800;
  color: #0f172a;
  margin: 0 0 10px 0;
  padding-bottom: 8px;
  border-bottom: 3px solid #0f172a;
  letter-spacing: -0.02em;
}
h2 {
  font-size: 13.5pt;
  font-weight: 700;
  color: #0f172a;
  margin: 18px 0 8px 0;
  padding-bottom: 4px;
  border-bottom: 1.5px solid #cbd5e1;
  page-break-after: avoid;
  break-after: avoid;
}
h2.page-break {
  page-break-before: always;
  break-before: page;
  margin-top: 0;
}
h3 {
  font-size: 11pt;
  font-weight: 700;
  color: #0f4c5c;
  margin: 14px 0 6px 0;
  page-break-after: avoid;
  break-after: avoid;
}
h4 {
  font-size: 9.8pt;
  font-weight: 700;
  color: #334155;
  margin: 10px 0 4px 0;
  page-break-after: avoid;
  break-after: avoid;
}

p { margin: 5px 0 7px 0; }
hr { border: none; border-top: 1px solid #e2e8f0; margin: 12px 0; }

a { color: #2563eb; text-decoration: none; }

code {
  font-family: 'JetBrains Mono', 'Fira Code', 'DejaVu Sans Mono', monospace;
  font-size: 8.4pt;
  background: #f1f5f9;
  color: #0f172a;
  padding: 1px 4px;
  border-radius: 3px;
  border: 0.5px solid #e2e8f0;
}
pre {
  background: #0f172a;
  color: #e2e8f0;
  padding: 9px 12px;
  border-radius: 6px;
  overflow-x: auto;
  margin: 7px 0 10px 0;
  page-break-inside: avoid;
  break-inside: avoid;
}
pre code {
  background: transparent;
  color: #f8fafc;
  border: none;
  padding: 0;
  font-size: 8.2pt;
  line-height: 1.45;
}

ul, ol { margin: 4px 0 8px 0; padding-left: 20px; }
li { margin: 3px 0; }
ul.sublist { margin: 2px 0 4px 0; padding-left: 16px; }

ul.checklist { list-style: none; padding-left: 0; }
ul.checklist li.chk {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin: 5px 0;
  padding: 5px 8px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 5px;
  page-break-inside: avoid;
  break-inside: avoid;
}
ul.checklist .box {
  font-size: 11pt;
  line-height: 1.2;
  color: #0f766e;
  font-weight: 700;
}

table {
  width: 100%;
  border-collapse: collapse;
  margin: 7px 0 11px 0;
  font-size: 8.2pt;
  line-height: 1.35;
}
thead { display: table-header-group; }
tr { page-break-inside: avoid; break-inside: avoid; }
th {
  background: #1e293b;
  color: #ffffff;
  font-weight: 600;
  padding: 5px 6px;
  border: 1px solid #1e293b;
}
td {
  padding: 4.5px 6px;
  border: 1px solid #cbd5e1;
  vertical-align: top;
}
tbody tr:nth-child(even) { background: #f8fafc; }

.callout {
  padding: 8px 11px;
  margin: 8px 0 11px 0;
  border-radius: 6px;
  border-left: 4px solid #64748b;
  background: #f8fafc;
  page-break-inside: avoid;
  break-inside: avoid;
}
.callout-title {
  font-weight: 700;
  font-size: 9.2pt;
  margin-bottom: 4px;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.callout-caution { border-left-color: #dc2626; background: #fef2f2; }
.callout-caution .callout-title { color: #991b1b; }
.callout-warning { border-left-color: #d97706; background: #fffbeb; }
.callout-warning .callout-title { color: #92400e; }
.callout-important { border-left-color: #2563eb; background: #eff6ff; }
.callout-important .callout-title { color: #1e40af; }
.callout-tip { border-left-color: #059669; background: #ecfdf5; }
.callout-tip .callout-title { color: #065f46; }
.callout-note { border-left-color: #475569; background: #f1f5f9; }
.callout p:last-child, .callout ul:last-child, .callout ol:last-child { margin-bottom: 0; }

.figure {
  margin: 8px 0 11px 0;
  text-align: center;
  page-break-inside: avoid;
  break-inside: avoid;
}
.figure img {
  max-width: 100%;
  height: auto;
  border-radius: 6px;
  border: 1px solid #cbd5e1;
}
.photo-fig img {
  max-height: 270px;
  object-fit: contain;
  background: #f1f5f9;
}
.svg-fig img {
  width: 100%;
  max-height: 460px;
  border: none;
}
.figure figcaption {
  font-size: 8.2pt;
  color: #475569;
  margin-top: 4px;
  font-style: italic;
}
"""


def main():
    with open(MD_PATH, "r", encoding="utf-8") as f:
        md = f.read()

    body = markdown_to_html(md)
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Cat Food Dispenser v2 — Assembly &amp; Electronics Guide</title>
  <style>{CSS}</style>
</head>
<body>
{body}
</body>
</html>
"""
    os.makedirs(os.path.dirname(HTML_PATH), exist_ok=True)
    with open(HTML_PATH, "w", encoding="utf-8") as f:
        f.write(full_html)

    cmd = [
        "google-chrome",
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--print-to-pdf-no-header",
        f"--print-to-pdf={PDF_PATH}",
        "file://" + HTML_PATH,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print("Chrome PDF generation failed:", res.stderr, file=sys.stderr)
        sys.exit(res.returncode)

    size_kb = os.path.getsize(PDF_PATH) / 1024.0
    print(f"Generated PDF: {PDF_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
