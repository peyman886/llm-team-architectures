import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { ROOT } from "./data";

const CONTENT = path.join(process.cwd(), "src", "content", "docs");

export function readDoc(slug: string): string | null {
  const file = path.join(CONTENT, `${slug || "index"}.md`);
  return existsSync(file) ? readFileSync(file, "utf-8") : null;
}

/** Second-level headings of a page, for the table of contents. */
export function headingsOf(content: string): string[] {
  return [...content.replace(/```[\s\S]*?```/g, "").matchAll(/^## (.+)$/gm)].map((m) => m[1].replaceAll("`", "").trim());
}

/** Lines `from`..`to` (1-based, inclusive) of a repository file; the whole file when omitted. */
export function readSource(file: string, from = 1, to?: number): { code: string; start: number } | null {
  const resolved = path.resolve(ROOT, file);
  if (!resolved.startsWith(ROOT) || !existsSync(resolved)) return null;
  const lines = readFileSync(resolved, "utf-8").replace(/\r\n/g, "\n").split("\n");
  return { code: lines.slice(from - 1, to).join("\n").trimEnd(), start: from };
}

/** Line range of a Python `def`/`class`, also nested (`Agent.step`), including its decorators. */
export function locateSymbol(file: string, symbol: string): { from: number; to: number } | null {
  const source = readSource(file);
  if (!source) return null;
  const lines = source.code.split("\n");
  let from = 0;
  let to = lines.length;
  for (const name of symbol.split(".")) {
    const head = lines.findIndex((line, i) => i >= from && i < to && new RegExp(`^\\s*(async\\s+)?(def|class)\\s+${name}\\b`).test(line));
    if (head < 0) return null;
    const indent = indentOf(lines[head]);
    let end = head + 1;
    while (end < to && (!lines[end].trim() || indentOf(lines[end]) > indent || /^\s*\)/.test(lines[end]))) end++;
    from = head;
    to = end;
  }
  while (from > 0 && lines[from - 1].trimStart().startsWith("@")) from--;
  while (to > from + 1 && !lines[to - 1].trim()) to--;
  return { from: from + 1, to };
}

function indentOf(line: string): number {
  return line.length - line.trimStart().length;
}
