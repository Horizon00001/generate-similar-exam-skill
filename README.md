# Generate Similar Exam Skill

This is an opencode/Claude-style skill for generating a new similar exam from a user-provided original exam paper.

It is designed for workflows like:

- Recognize an original exam from Word, PDF, image, Markdown, or text.
- Extract a structured recognition result.
- Build an exam blueprint.
- Generate a new similar but non-duplicated paper.
- Generate answers and explanations.
- Export the new paper to PDF.

## Files

- `SKILL.md`: skill instructions and trigger rules.
- `templates/recognized_original.schema.json`: recognition JSON schema.
- `templates/blueprint.template.md`: blueprint template.
- `templates/new_exam.template.md`: new exam template.
- `templates/answer_key.template.md`: answer key template.
- `scripts/render_markdown_it.mjs`: Markdown-to-HTML renderer powered by `markdown-it`.
- `scripts/export_exam_pdf.py`: Markdown-to-PDF helper with multiple backends and ReportLab fallback.

## Install For opencode

opencode automatically scans external skills under:

```text
~/.claude/skills/<skill-name>/SKILL.md
```

### Linux, macOS, or WSL

```bash
git clone https://github.com/Horizon00001/generate-similar-exam-skill.git
cd generate-similar-exam-skill
./install.sh
```

### Windows PowerShell

```powershell
git clone https://github.com/Horizon00001/generate-similar-exam-skill.git
cd generate-similar-exam-skill
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

After installation, restart opencode. Skills are loaded when opencode starts and are not hot-reloaded.

## Manual Install

Copy this repository folder to:

```text
~/.claude/skills/generate-similar-exam/
```

Then install Node dependencies inside that folder:

```bash
npm install
```

Restart opencode after installing.

## Usage

Start a new opencode session after installation, then ask something like:

```text
我发你一份卷子，你模仿生成一份新卷，要 PDF 和答案解析。
```

or:

```text
根据这个 Word/PDF 原卷仿一份类似试卷，输出 new_exam.pdf。
```

Expected outputs:

- `recognized_original.json`
- `blueprint.md`
- `new_exam.md`
- `new_exam.html`
- `new_exam.pdf`
- `new_exam_answer_key.md`

## PDF Export

The PDF helper first renders Markdown to HTML with `markdown-it`, then tries these PDF backends:

1. pandoc
2. WeasyPrint
3. wkhtmltopdf
4. Chromium/Chrome
5. LibreOffice
6. ReportLab fallback

Example:

```bash
python scripts/export_exam_pdf.py new_exam.md -o new_exam.pdf
```

HTML-only render:

```bash
node scripts/render_markdown_it.mjs new_exam.md --output new_exam.html
```

## Requirements

- opencode with external skill scanning enabled.
- Node.js and npm for `markdown-it` rendering.
- Python 3 for the PDF helper.
- Optional: `reportlab` Python package for fallback PDF generation.

Install optional Python fallback:

```bash
python -m pip install reportlab
```

## Notes

- The skill imitates structure, style, score design, knowledge coverage, and difficulty.
- It should not copy original wording or only replace numbers mechanically.
- If the source file is incomplete, the final response should disclose what was recognized and what was missing.
