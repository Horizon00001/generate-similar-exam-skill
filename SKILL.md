---
name: generate-similar-exam
description: Use when the user sends/uploads/provides an original exam paper image, PDF, Word file, or text and wants it recognized, imitated, and turned into a new similar exam with answers and a PDF export.
---

# Generate Similar Exam

Use this skill when the user sends an existing exam paper and wants a new paper that imitates the original paper's structure and style. Typical Chinese triggers include 我发卷子你模仿, 发你一张卷子仿一套, 原卷识别, 识别试卷, 仿卷, 生成类似试卷, 根据原试卷出新卷, 提取出题蓝图, 试卷 PDF, 答案解析.

## Bundled Files

Use these files when producing saved outputs:

- `templates/recognized_original.schema.json`: JSON schema for the recognized source paper.
- `templates/blueprint.template.md`: blueprint Markdown template.
- `templates/new_exam.template.md`: student-facing new paper template.
- `templates/answer_key.template.md`: answer key and explanation template.
- `scripts/render_markdown_it.mjs`: markdown-it renderer for clean exam HTML.
- `scripts/export_exam_pdf.py`: Markdown-to-PDF export helper.
- `package.json`: Node dependency declaration for `markdown-it`.

Relative paths are resolved from this skill directory.

## When to Use

- The user provides, uploads, or says they will send an original exam paper as image, scanned PDF, searchable PDF, Word file, Markdown, or plain text.
- The user wants a new similar exam based on that source paper.
- The user wants the original paper recognized first, then imitated.
- The user asks for PDF output of the new paper.

## When Not to Use

- The user only asks for a normal exam from a topic, textbook chapter, or syllabus without providing a source paper.
- The user asks for OCR only and does not want a new similar paper.
- The user asks for a simple homework answer or explanation rather than a full exam imitation workflow.

## Core Goal

Turn the user-provided original paper into three reliable layers, then export a usable new paper:

1. Original recognition result: structured JSON of the source paper.
2. Exam blueprint: question types, score rules, knowledge points, difficulty, and style.
3. New similar paper: original questions with answers, explanations, and PDF output.

The new paper should imitate the original paper's structure, style, score design, knowledge coverage, and difficulty. It must not copy the original questions or only replace numbers mechanically.

## Input Handling

First identify the input type of the paper the user sent:

- Text, Markdown, or copied exam content: parse directly.
- Searchable PDF: extract text from the PDF before using OCR.
- Scanned PDF or images: use OCR when available, then ask for manual confirmation if key content is unclear.
- Word documents: extract text if tooling is available; otherwise ask the user to provide PDF/text.
- Mixed math, tables, diagrams, or formulas: preserve placeholders and explicitly mark uncertain recognition.

If the user has not sent the paper yet, ask them to upload or paste it first. If OCR or PDF extraction tools are missing, explain the limitation and continue from the best available text instead of pretending recognition is perfect.

## Workflow

1. Collect source material and determine subject, grade, exam name, total score, and time limit when visible.
2. Extract or recognize the original paper text.
3. Split the paper into sections, question numbers, stems, options, blanks, diagrams, score values, answers, and explanations when present.
4. Produce a structured JSON recognition result.
5. Build the exam blueprint from the recognized paper.
6. Generate a new paper from the blueprint, keeping question type count, score distribution, knowledge coverage, and difficulty close to the source.
7. Generate an answer key and concise explanations for every new question.
8. Run a quality check for format completeness, duplicated wording, missing answers, inconsistent scores, and obvious answer errors.
9. Export the final new paper to PDF whenever file output is requested or feasible.

## Recognition JSON Schema

Use this shape unless the user requests another format:

Bundled schema file: `templates/recognized_original.schema.json`.

```json
{
  "title": "string",
  "subject": "string or null",
  "grade": "string or null",
  "time_limit": "string or null",
  "total_score": "number or null",
  "sections": [
    {
      "name": "选择题",
      "question_type": "single_choice",
      "score_per_question": 2,
      "questions": [
        {
          "number": "1",
          "stem": "题干",
          "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
          "answer": "C or null",
          "explanation": "string or null",
          "score": 2,
          "knowledge_points": ["知识点"],
          "difficulty": "easy | medium | hard",
          "recognition_notes": "OCR 不确定内容或 null"
        }
      ]
    }
  ]
}
```

## Blueprint Requirements

The blueprint must summarize:

- Section names and order.
- Question type count.
- Score per question and total score.
- Knowledge point distribution.
- Difficulty distribution.
- Common question patterns and constraints.
- Formula, diagram, reading passage, table, or scenario requirements.
- Any OCR uncertainties that affect generation.

Example blueprint format:

Bundled template file: `templates/blueprint.template.md`.

```markdown
## 出题蓝图

总分：100 分
题型：选择题 10 道，每题 2 分；填空题 6 道，每题 3 分；解答题 4 道，共 62 分。
知识点：函数约 30%，几何约 25%，概率统计约 15%，综合应用约 30%。
难度：简单 30%，中等 50%，较难 20%。
命题风格：重视基础概念判断、计算准确性和综合应用。
```

## Generation Rules

- Keep the same section order, question count, score structure, and approximate difficulty.
- Keep the same subject and grade level unless the user asks to change them.
- Generate new questions that test similar knowledge points and methods.
- Do not copy original wording, passages, contexts, numbers, option order, or diagrams directly.
- Do not create questions that require unavailable diagrams unless a clear textual diagram can be included.
- For math/science questions, prefer values that make answers clean and verifiable.
- For language or reading questions, create a new passage instead of reusing the source passage.
- For politics/history/geography, avoid unsupported factual claims; use conservative, textbook-style wording.
- Mark any generated question that needs human review if the source OCR was uncertain.

## Required Output

When completing the task, provide or save these outputs:

1. `recognized_original.json`: structured recognition result of the original paper.
2. `blueprint.md`: exam blueprint extracted from the original paper.
3. `new_exam.md`: clean student-facing new paper.
4. `new_exam_answer_key.md`: answers and concise explanations.
5. `new_exam.pdf`: PDF version of the new paper.

If the user only wants a chat response, still include clear sections for 原卷识别摘要, 出题蓝图, 新试卷, 答案解析, PDF 导出状态.

Use `templates/new_exam.template.md` for `new_exam.md` and `templates/answer_key.template.md` for `new_exam_answer_key.md` when writing files.

## PDF Export Rules

PDF output is required by default for this workflow.

Preferred PDF export flow:

1. Write the new paper as Markdown or HTML first.
2. Render Markdown to HTML with bundled `markdown-it` tooling.
3. Prefer the bundled helper script: `scripts/export_exam_pdf.py new_exam.md -o new_exam.pdf`.
4. The helper then converts HTML to PDF using available local tools.
5. Save the PDF next to the generated source files unless the user gives an output directory.
6. Report the exact saved path.

Manual command shape:

```bash
python /home/default/.claude/skills/generate-similar-exam/scripts/export_exam_pdf.py \
  new_exam.md \
  -o new_exam.pdf
```

Manual HTML-only render with markdown-it:

```bash
node /home/default/.claude/skills/generate-similar-exam/scripts/render_markdown_it.mjs \
  new_exam.md \
  --output new_exam.html
```

The helper writes an HTML sidecar first with markdown-it, then tries local PDF backends in this order: pandoc, WeasyPrint, wkhtmltopdf, Chromium/Chrome, LibreOffice, ReportLab. If `markdown-it` dependencies are missing, run `npm install` from `/home/default/.claude/skills/generate-similar-exam/`; the Python helper will still fall back to its built-in Markdown renderer. ReportLab is the final fallback for producing a basic PDF when HTML-to-PDF tools are unavailable.

If no PDF conversion tool is available:

- Save `new_exam.md` or `new_exam.html`.
- State that PDF generation could not be completed because the conversion tool is missing.
- Suggest the narrowest next command/tool needed to create the PDF.

For Chinese exam papers, ensure the PDF source uses UTF-8 and a Chinese-capable font when possible.

## Quality Checklist

Before final response, check:

- Total score equals the blueprint.
- Every question has a number and score.
- Every choice question has options and one correct answer unless the source uses multiple choice.
- Every generated question has an answer.
- Explanations are present unless the user asks for answer-only.
- The new paper does not copy source wording too closely.
- PDF file exists if PDF export was attempted.
- Any OCR uncertainty is disclosed.

## Final Response Style

Respond in beginner-friendly Chinese. Keep the final message concise but include:

- 已完成哪些文件。
- PDF 保存路径。
- 是否有识别不确定或需要人工校对的地方。
- 如果 PDF 没生成，说明原因和下一步。

Example final response:

```markdown
主人，已完成原卷识别、出题蓝图、新试卷和答案解析。

文件：
- `recognized_original.json`
- `blueprint.md`
- `new_exam.md`
- `new_exam_answer_key.md`
- `new_exam.pdf`

PDF 已保存到：`/path/to/new_exam.pdf`

有 2 处 OCR 识别不确定，已在 JSON 的 `recognition_notes` 标出，建议你最后人工看一眼。
```
