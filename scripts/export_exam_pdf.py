#!/usr/bin/env python3
"""Export an exam Markdown file to PDF.

The script writes an HTML sidecar first with markdown-it when available, then
tries several local PDF backends: pandoc, WeasyPrint, wkhtmltopdf,
Chromium/Chrome, LibreOffice, and ReportLab.
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
from pathlib import Path


DEFAULT_CSS = """
@page {
  size: A4;
  margin: 18mm 16mm;
}
body {
  color: #111;
  font-family: "Noto Sans CJK SC", "Source Han Sans SC", "Microsoft YaHei", "SimSun", sans-serif;
  font-size: 11pt;
  line-height: 1.62;
}
h1 {
  text-align: center;
  font-size: 20pt;
  margin: 0 0 14mm;
}
h2 {
  border-bottom: 1px solid #222;
  font-size: 15pt;
  margin-top: 10mm;
  padding-bottom: 2mm;
}
h3 {
  font-size: 13pt;
  margin-top: 7mm;
}
p {
  margin: 0 0 3.8mm;
}
ul,
ol {
  margin-top: 0;
  padding-left: 7mm;
}
li {
  margin-bottom: 2.6mm;
}
table {
  border-collapse: collapse;
  margin: 5mm 0;
  width: 100%;
}
th,
td {
  border: 1px solid #777;
  padding: 2mm 2.5mm;
  vertical-align: top;
}
th {
  background: #f1f3f5;
}
code,
pre {
  font-family: "Noto Sans Mono CJK SC", "Consolas", monospace;
}
pre {
  background: #f6f8fa;
  border: 1px solid #ddd;
  overflow-wrap: anywhere;
  padding: 3mm;
  white-space: pre-wrap;
}
blockquote {
  border-left: 3px solid #bbb;
  color: #333;
  margin-left: 0;
  padding-left: 4mm;
}
.meta {
  color: #555;
  font-size: 10pt;
  text-align: center;
}
""".strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert an exam Markdown file to PDF with markdown-it and a Chinese-friendly fallback."
    )
    parser.add_argument("source", nargs="?", help="Input Markdown file, for example new_exam.md")
    parser.add_argument("--input", dest="source_opt", help="Input Markdown file")
    parser.add_argument("-o", "--output", help="Output PDF path. Defaults to INPUT with .pdf suffix")
    parser.add_argument("--html-output", help="HTML sidecar path. Defaults to OUTPUT with .html suffix")
    parser.add_argument("--title", help="PDF/HTML title. Defaults to title in frontmatter or file stem")
    parser.add_argument("--css", help="Optional CSS file appended after the default print CSS")
    parser.add_argument(
        "--method",
        choices=["auto", "pandoc", "weasyprint", "wkhtmltopdf", "chromium", "libreoffice", "reportlab", "html-only"],
        default="auto",
        help="Conversion backend to use. Default: auto",
    )
    parser.add_argument("--timeout", type=int, default=120, help="Command timeout in seconds")
    return parser.parse_args()


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text

    metadata: dict[str, str] = {}
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            body = "\n".join(lines[index + 1 :]).lstrip("\n")
            for raw_line in lines[1:index]:
                key, sep, value = raw_line.partition(":")
                if sep:
                    metadata[key.strip()] = value.strip().strip('"\'')
            return metadata, body

    return {}, text


def inline_markdown(value: str) -> str:
    escaped = html.escape(value)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    return escaped


def parse_table(lines: list[str], start: int) -> tuple[str, int] | None:
    if start + 1 >= len(lines):
        return None
    if "|" not in lines[start]:
        return None
    separator = lines[start + 1].strip()
    if not re.match(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$", separator):
        return None

    def cells(raw: str) -> list[str]:
        cleaned = raw.strip().strip("|")
        return [inline_markdown(cell.strip()) for cell in cleaned.split("|")]

    header = cells(lines[start])
    index = start + 2
    rows: list[list[str]] = []
    while index < len(lines) and "|" in lines[index] and lines[index].strip():
        rows.append(cells(lines[index]))
        index += 1

    header_html = "".join(f"<th>{cell}</th>" for cell in header)
    row_html = []
    for row in rows:
        row_html.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>")

    table_html = "<table><thead><tr>" + header_html + "</tr></thead><tbody>" + "".join(row_html) + "</tbody></table>"
    return table_html, index


def fallback_markdown_to_html(text: str) -> str:
    lines = text.splitlines()
    output: list[str] = []
    in_code = False
    code_lines: list[str] = []
    list_type: str | None = None
    index = 0

    def close_list() -> None:
        nonlocal list_type
        if list_type:
            output.append(f"</{list_type}>")
            list_type = None

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code:
                output.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
                code_lines = []
                in_code = False
            else:
                close_list()
                in_code = True
            index += 1
            continue

        if in_code:
            code_lines.append(line)
            index += 1
            continue

        if not stripped:
            close_list()
            index += 1
            continue

        table = parse_table(lines, index)
        if table:
            close_list()
            table_html, index = table
            output.append(table_html)
            continue

        heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading:
            close_list()
            level = len(heading.group(1))
            output.append(f"<h{level}>{inline_markdown(heading.group(2))}</h{level}>")
            index += 1
            continue

        unordered = re.match(r"^[-*+]\s+(.+)$", stripped)
        if unordered:
            if list_type != "ul":
                close_list()
                list_type = "ul"
                output.append("<ul>")
            output.append(f"<li>{inline_markdown(unordered.group(1))}</li>")
            index += 1
            continue

        ordered = re.match(r"^\d+[.)]\s+(.+)$", stripped)
        if ordered:
            if list_type != "ol":
                close_list()
                list_type = "ol"
                output.append("<ol>")
            output.append(f"<li>{inline_markdown(ordered.group(1))}</li>")
            index += 1
            continue

        if stripped.startswith(">"):
            close_list()
            output.append(f"<blockquote>{inline_markdown(stripped.lstrip('>').strip())}</blockquote>")
            index += 1
            continue

        close_list()
        output.append(f"<p>{inline_markdown(stripped)}</p>")
        index += 1

    close_list()
    if in_code:
        output.append("<pre><code>" + html.escape("\n".join(code_lines)) + "</code></pre>")
    return "\n".join(output)


def markdown_to_html(text: str) -> str:
    try:
        import markdown  # type: ignore
    except Exception:
        return fallback_markdown_to_html(text)

    return markdown.markdown(text, extensions=["extra", "tables", "fenced_code", "sane_lists"])


def build_html(title: str, body_markdown: str, extra_css: str) -> str:
    body_html = markdown_to_html(body_markdown)
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="zh-CN">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f"<title>{html.escape(title)}</title>",
            "<style>",
            DEFAULT_CSS,
            extra_css,
            "</style>",
            "</head>",
            "<body>",
            body_html,
            "</body>",
            "</html>",
            "",
        ]
    )


def run_command(args: list[str], timeout: int) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            args,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return False, f"{args[0]} not found"
    except subprocess.TimeoutExpired:
        return False, f"{args[0]} timed out after {timeout}s"

    if completed.returncode == 0:
        return True, completed.stdout.strip() or completed.stderr.strip() or "ok"
    detail = completed.stderr.strip() or completed.stdout.strip() or f"exit code {completed.returncode}"
    return False, detail


def html_exists(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


def try_markdown_it_html(
    markdown_path: Path,
    html_path: Path,
    title: str,
    css_path: Path | None,
    timeout: int,
) -> tuple[bool, str]:
    script_path = Path(__file__).with_name("render_markdown_it.mjs")
    if not script_path.exists():
        return False, "render_markdown_it.mjs not found"
    if not shutil.which("node"):
        return False, "node not found"

    command = [
        "node",
        str(script_path),
        str(markdown_path),
        "--output",
        str(html_path),
        "--title",
        title,
    ]
    if css_path:
        command.extend(["--css", str(css_path)])

    ok, detail = run_command(command, timeout)
    if ok and html_exists(html_path):
        return True, detail or "markdown-it"
    return False, detail


def pdf_exists(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


def plain_markdown_inline(value: str) -> str:
    cleaned = re.sub(r"`([^`]+)`", r"\1", value)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", cleaned)
    return html.escape(cleaned).replace("\n", "<br/>")


def parse_markdown_table(lines: list[str], start: int) -> tuple[list[list[str]], int] | None:
    if start + 1 >= len(lines) or "|" not in lines[start]:
        return None
    separator = lines[start + 1].strip()
    if not re.match(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$", separator):
        return None

    def cells(raw: str) -> list[str]:
        return [cell.strip() for cell in raw.strip().strip("|").split("|")]

    rows = [cells(lines[start])]
    index = start + 2
    while index < len(lines) and "|" in lines[index] and lines[index].strip():
        rows.append(cells(lines[index]))
        index += 1

    width = max(len(row) for row in rows)
    normalized = [row + [""] * (width - len(row)) for row in rows]
    return normalized, index


def try_pandoc(markdown_path: Path, pdf_path: Path, title: str, timeout: int) -> tuple[bool, str]:
    if not shutil.which("pandoc"):
        return False, "pandoc not found"

    commands = [
        [
            "pandoc",
            str(markdown_path),
            "-o",
            str(pdf_path),
            "--metadata",
            f"title={title}",
            "--pdf-engine=xelatex",
            "-V",
            "CJKmainfont=Noto Sans CJK SC",
            "-V",
            "geometry:margin=18mm",
        ],
        [
            "pandoc",
            str(markdown_path),
            "-o",
            str(pdf_path),
            "--metadata",
            f"title={title}",
            "-V",
            "geometry:margin=18mm",
        ],
    ]
    errors = []
    for command in commands:
        ok, detail = run_command(command, timeout)
        if ok and pdf_exists(pdf_path):
            return True, "pandoc"
        errors.append(detail)
    return False, "; ".join(errors)


def try_weasyprint(html_path: Path, pdf_path: Path) -> tuple[bool, str]:
    try:
        from weasyprint import HTML  # type: ignore
    except Exception as exc:
        return False, f"WeasyPrint not available: {exc}"

    try:
        HTML(filename=str(html_path)).write_pdf(str(pdf_path))
    except Exception as exc:
        return False, str(exc)

    return (True, "weasyprint") if pdf_exists(pdf_path) else (False, "WeasyPrint produced no PDF")


def try_wkhtmltopdf(html_path: Path, pdf_path: Path, timeout: int) -> tuple[bool, str]:
    if not shutil.which("wkhtmltopdf"):
        return False, "wkhtmltopdf not found"
    ok, detail = run_command(["wkhtmltopdf", "--encoding", "utf-8", str(html_path), str(pdf_path)], timeout)
    return (True, "wkhtmltopdf") if ok and pdf_exists(pdf_path) else (False, detail)


def try_chromium(html_path: Path, pdf_path: Path, timeout: int) -> tuple[bool, str]:
    for candidate in ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "microsoft-edge", "msedge"]:
        executable = shutil.which(candidate)
        if not executable:
            continue
        ok, detail = run_command(
            [
                executable,
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                f"--print-to-pdf={pdf_path}",
                html_path.resolve().as_uri(),
            ],
            timeout,
        )
        if ok and pdf_exists(pdf_path):
            return True, candidate
        return False, detail
    return False, "Chromium/Chrome not found"


def try_libreoffice(html_path: Path, pdf_path: Path, timeout: int) -> tuple[bool, str]:
    executable = shutil.which("libreoffice") or shutil.which("soffice")
    if not executable:
        return False, "LibreOffice not found"

    outdir = pdf_path.parent
    produced = outdir / f"{html_path.stem}.pdf"
    ok, detail = run_command(
        [executable, "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(html_path)],
        timeout,
    )
    if ok and pdf_exists(produced):
        if produced.resolve() != pdf_path.resolve():
            produced.replace(pdf_path)
        return True, "libreoffice"
    return False, detail


def try_reportlab(body_markdown: str, pdf_path: Path, title: str) -> tuple[bool, str]:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except Exception as exc:
        return False, f"ReportLab not available: {exc}"

    try:
        try:
            pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        except Exception:
            pass

        base_font = "STSong-Light"
        normal = ParagraphStyle(
            "ExamNormal",
            fontName=base_font,
            fontSize=11,
            leading=18,
            spaceAfter=5,
        )
        title_style = ParagraphStyle(
            "ExamTitle",
            parent=normal,
            alignment=TA_CENTER,
            fontSize=20,
            leading=28,
            spaceAfter=18,
        )
        h2_style = ParagraphStyle(
            "ExamH2",
            parent=normal,
            fontSize=15,
            leading=22,
            spaceBefore=12,
            spaceAfter=8,
        )
        h3_style = ParagraphStyle(
            "ExamH3",
            parent=normal,
            fontSize=13,
            leading=20,
            spaceBefore=8,
            spaceAfter=6,
        )
        list_style = ParagraphStyle(
            "ExamList",
            parent=normal,
            leftIndent=8 * mm,
            firstLineIndent=-4 * mm,
        )
        code_style = ParagraphStyle(
            "ExamCode",
            parent=normal,
            fontName=base_font,
            fontSize=9,
            leading=14,
            backColor=colors.whitesmoke,
            borderColor=colors.lightgrey,
            borderWidth=0.5,
            borderPadding=5,
        )
        cell_style = ParagraphStyle(
            "ExamTableCell",
            parent=normal,
            fontSize=9,
            leading=13,
            spaceAfter=0,
        )

        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=title,
        )

        lines = body_markdown.splitlines()
        story = []
        first_content = next((line.strip() for line in lines if line.strip()), "")
        if not first_content.startswith("#"):
            story.append(Paragraph(plain_markdown_inline(title), title_style))

        index = 0
        in_code = False
        code_lines: list[str] = []
        while index < len(lines):
            line = lines[index]
            stripped = line.strip()

            if stripped.startswith("```"):
                if in_code:
                    story.append(Paragraph(plain_markdown_inline("\n".join(code_lines)), code_style))
                    code_lines = []
                    in_code = False
                else:
                    in_code = True
                index += 1
                continue

            if in_code:
                code_lines.append(line)
                index += 1
                continue

            if not stripped:
                story.append(Spacer(1, 2.2 * mm))
                index += 1
                continue

            table = parse_markdown_table(lines, index)
            if table:
                rows, index = table
                table_data = [
                    [Paragraph(plain_markdown_inline(cell), cell_style) for cell in row]
                    for row in rows
                ]
                col_width = doc.width / max(1, len(table_data[0]))
                reportlab_table = Table(table_data, colWidths=[col_width] * len(table_data[0]), repeatRows=1)
                reportlab_table.setStyle(
                    TableStyle(
                        [
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 5),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                        ]
                    )
                )
                story.append(reportlab_table)
                story.append(Spacer(1, 4 * mm))
                continue

            heading = re.match(r"^(#{1,6})\s+(.+)$", stripped)
            if heading:
                level = len(heading.group(1))
                style = title_style if level == 1 else h2_style if level == 2 else h3_style
                story.append(Paragraph(plain_markdown_inline(heading.group(2)), style))
                index += 1
                continue

            unordered = re.match(r"^[-*+]\s+(.+)$", stripped)
            if unordered:
                story.append(Paragraph("• " + plain_markdown_inline(unordered.group(1)), list_style))
                index += 1
                continue

            ordered = re.match(r"^(\d+[.)])\s+(.+)$", stripped)
            if ordered:
                story.append(Paragraph(f"{ordered.group(1)} {plain_markdown_inline(ordered.group(2))}", list_style))
                index += 1
                continue

            if stripped.startswith(">"):
                story.append(Paragraph(plain_markdown_inline(stripped.lstrip(">").strip()), list_style))
                index += 1
                continue

            story.append(Paragraph(plain_markdown_inline(stripped), normal))
            index += 1

        if in_code:
            story.append(Paragraph(plain_markdown_inline("\n".join(code_lines)), code_style))

        doc.build(story)
    except Exception as exc:
        return False, str(exc)

    return (True, "reportlab") if pdf_exists(pdf_path) else (False, "ReportLab produced no PDF")


def convert_pdf(method: str, markdown_path: Path, html_path: Path, pdf_path: Path, title: str, body_markdown: str, timeout: int) -> tuple[bool, str, list[str]]:
    attempts = {
        "pandoc": lambda: try_pandoc(markdown_path, pdf_path, title, timeout),
        "weasyprint": lambda: try_weasyprint(html_path, pdf_path),
        "wkhtmltopdf": lambda: try_wkhtmltopdf(html_path, pdf_path, timeout),
        "chromium": lambda: try_chromium(html_path, pdf_path, timeout),
        "libreoffice": lambda: try_libreoffice(html_path, pdf_path, timeout),
        "reportlab": lambda: try_reportlab(body_markdown, pdf_path, title),
    }
    order = ["pandoc", "weasyprint", "wkhtmltopdf", "chromium", "libreoffice", "reportlab"] if method == "auto" else [method]
    errors: list[str] = []

    for name in order:
        ok, detail = attempts[name]()
        if ok:
            return True, detail, errors
        errors.append(f"{name}: {detail}")

    return False, "no backend succeeded", errors


def main() -> int:
    args = parse_args()
    source_value = args.source_opt or args.source
    if not source_value:
        raise SystemExit("error: provide an input Markdown file")

    markdown_path = Path(source_value).expanduser().resolve()
    if not markdown_path.exists():
        raise SystemExit(f"error: input file does not exist: {markdown_path}")

    pdf_path = Path(args.output).expanduser().resolve() if args.output else markdown_path.with_suffix(".pdf")
    html_path = Path(args.html_output).expanduser().resolve() if args.html_output else pdf_path.with_suffix(".html")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    raw_text = markdown_path.read_text(encoding="utf-8")
    metadata, body_markdown = split_frontmatter(raw_text)
    title = args.title or metadata.get("title") or markdown_path.stem.replace("_", " ")
    css_path = Path(args.css).expanduser().resolve() if args.css else None
    html_ok, html_detail = try_markdown_it_html(markdown_path, html_path, title, css_path, args.timeout)
    if html_ok:
        print(f"HTML saved: {html_path} (markdown-it)")
    else:
        extra_css = css_path.read_text(encoding="utf-8") if css_path else ""
        html_path.write_text(build_html(title, body_markdown, extra_css), encoding="utf-8")
        print(f"HTML saved: {html_path} (python fallback)")
        print(f"markdown-it unavailable: {html_detail}", file=sys.stderr)

    if args.method == "html-only":
        print("PDF skipped because --method html-only was used")
        return 0

    ok, backend, errors = convert_pdf(args.method, markdown_path, html_path, pdf_path, title, body_markdown, args.timeout)
    if ok:
        print(f"PDF saved: {pdf_path} ({backend})")
        return 0

    print("PDF export failed. HTML source was kept for manual conversion.", file=sys.stderr)
    for error in errors:
        print(f"- {error}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
