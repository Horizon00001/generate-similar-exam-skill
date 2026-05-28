#!/usr/bin/env node
import fs from "node:fs/promises";
import path from "node:path";
import MarkdownIt from "markdown-it";

const DEFAULT_CSS = `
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
`.trim();

function usage() {
  return `Usage: render_markdown_it.mjs <input.md> --output <output.html> [--title TITLE] [--css CSS] [--body-only]\n\nRender exam Markdown to HTML with markdown-it.`;
}

function parseArgs(argv) {
  const options = {
    positional: [],
    input: null,
    output: null,
    title: null,
    css: null,
    bodyOnly: false,
    help: false,
  };

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === "-h" || arg === "--help") {
      options.help = true;
    } else if (arg === "--input") {
      options.input = argv[++index];
    } else if (arg === "-o" || arg === "--output") {
      options.output = argv[++index];
    } else if (arg === "--title") {
      options.title = argv[++index];
    } else if (arg === "--css") {
      options.css = argv[++index];
    } else if (arg === "--body-only") {
      options.bodyOnly = true;
    } else if (arg.startsWith("-")) {
      throw new Error(`Unknown option: ${arg}`);
    } else {
      options.positional.push(arg);
    }
  }

  return options;
}

function splitFrontmatter(text) {
  const lines = text.split(/\r?\n/);
  if (lines[0]?.trim() !== "---") {
    return [{}, text];
  }

  const metadata = {};
  for (let index = 1; index < lines.length; index += 1) {
    if (lines[index].trim() === "---") {
      for (const rawLine of lines.slice(1, index)) {
        const separator = rawLine.indexOf(":");
        if (separator === -1) continue;
        const key = rawLine.slice(0, separator).trim();
        const value = rawLine.slice(separator + 1).trim().replace(/^['"]|['"]$/g, "");
        metadata[key] = value;
      }
      return [metadata, lines.slice(index + 1).join("\n").replace(/^\n+/, "")];
    }
  }

  return [{}, text];
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function buildHtml(title, bodyHtml, extraCss) {
  return [
    "<!doctype html>",
    '<html lang="zh-CN">',
    "<head>",
    '<meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    `<title>${escapeHtml(title)}</title>`,
    "<style>",
    DEFAULT_CSS,
    extraCss,
    "</style>",
    "</head>",
    "<body>",
    bodyHtml,
    "</body>",
    "</html>",
    "",
  ].join("\n");
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    console.log(usage());
    return;
  }

  const source = args.input || args.positional[0];
  if (!source) {
    throw new Error("Input Markdown file is required");
  }

  const rawText = await fs.readFile(source, "utf8");
  const [metadata, bodyMarkdown] = splitFrontmatter(rawText);
  const title = args.title || metadata.title || path.basename(source, path.extname(source)).replaceAll("_", " ");
  const extraCss = args.css ? await fs.readFile(args.css, "utf8") : "";

  const markdown = new MarkdownIt({
    html: true,
    linkify: true,
    typographer: false,
    breaks: false,
  });
  const bodyHtml = markdown.render(bodyMarkdown);
  const result = args.bodyOnly ? bodyHtml : buildHtml(title, bodyHtml, extraCss);

  if (args.output) {
    await fs.mkdir(path.dirname(path.resolve(args.output)), { recursive: true });
    await fs.writeFile(args.output, result, "utf8");
    console.log(`HTML saved: ${path.resolve(args.output)}`);
  } else {
    process.stdout.write(result);
  }
}

main().catch((error) => {
  console.error(error.message || error);
  process.exit(1);
});
