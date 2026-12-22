import { codeToHtml } from "shiki";
import { locateSymbol, readSource } from "@/lib/docs";

const LANGUAGES: Record<string, string> = { py: "python", ts: "tsx", tsx: "tsx", yaml: "yaml", yml: "yaml", json: "json", md: "markdown", ps1: "powershell" };

export async function Highlighted({ code, lang, start }: { code: string; lang: string; start?: number }) {
  const themes = { light: "github-light-high-contrast", dark: "github-dark" };
  const html = await codeToHtml(code, { lang, themes, defaultColor: false }).catch(() => codeToHtml(code, { lang: "text", themes, defaultColor: false }));
  return (
    <div
      dir="ltr"
      className="shiki-wrap overflow-x-auto text-[13px] leading-[1.7]"
      style={start !== undefined ? ({ "--start": start - 1 } as React.CSSProperties) : undefined}
      data-numbered={start !== undefined ? "" : undefined}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

export function languageOf(file: string): string {
  return LANGUAGES[file.split(".").pop() ?? ""] ?? "text";
}

/** `file#Class.method`, `file#symbol`, `file:from-to` or `file`: the real code, read from the repository. */
export async function SourceBlock({ spec }: { spec: string }) {
  const [file, symbol] = spec.split("#");
  const [name, range] = file.split(":");
  const lines = symbol ? locateSymbol(name, symbol) : range ? { from: Number(range.split("-")[0]), to: Number(range.split("-")[1]) } : undefined;
  const source = lines === null ? null : readSource(name, lines?.from, lines?.to);
  if (!source) throw new Error(`Documentation points at missing code: ${spec}`);
  return (
    <figure className="sheet my-6 overflow-hidden">
      <figcaption dir="ltr" className="border-b border-border bg-raised px-4 py-1.5 font-mono text-[12.5px] text-muted">
        {name}
        {symbol && <span className="text-ink"> · {symbol}</span>}
      </figcaption>
      <Highlighted code={source.code} lang={languageOf(name)} start={source.start} />
    </figure>
  );
}
