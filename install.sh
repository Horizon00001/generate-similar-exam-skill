#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${HOME}/.claude/skills/generate-similar-exam"

mkdir -p "$(dirname "${TARGET_DIR}")"

if [ -d "${TARGET_DIR}" ]; then
  BACKUP_DIR="${TARGET_DIR}.backup.$(date +%Y%m%d%H%M%S)"
  mv "${TARGET_DIR}" "${BACKUP_DIR}"
  echo "Existing skill backed up to: ${BACKUP_DIR}"
fi

mkdir -p "${TARGET_DIR}"
cp -R "${SOURCE_DIR}/SKILL.md" "${TARGET_DIR}/"
cp -R "${SOURCE_DIR}/templates" "${TARGET_DIR}/"
cp -R "${SOURCE_DIR}/scripts" "${TARGET_DIR}/"
cp -R "${SOURCE_DIR}/package.json" "${TARGET_DIR}/"
if [ -f "${SOURCE_DIR}/package-lock.json" ]; then
  cp -R "${SOURCE_DIR}/package-lock.json" "${TARGET_DIR}/"
fi

if command -v npm >/dev/null 2>&1; then
  (cd "${TARGET_DIR}" && npm install)
else
  echo "npm was not found. Install Node.js/npm, then run: cd ${TARGET_DIR} && npm install"
fi

chmod +x "${TARGET_DIR}/scripts/export_exam_pdf.py" "${TARGET_DIR}/scripts/render_markdown_it.mjs" || true

echo "Installed generate-similar-exam skill to: ${TARGET_DIR}"
echo "Restart opencode for the skill to take effect."
