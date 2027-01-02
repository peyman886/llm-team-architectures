import catalogue from "@/content/modules.json";

/** The modules of `src/teamlab`, written by `scripts/build_diagrams.py` from the real imports. */
export type Layer = { id: string; tone: string; title: string; question: string };
export type Module = { name: string; layer: string; role: string; does: string; symbols: string; page: string; file: string; lines: number; uses: string[] };

export const LAYERS: Layer[] = catalogue.layers;
export const MODULES: Module[] = catalogue.modules;

const TONES: Record<string, [fill: string, line: string]> = {
  a: ["var(--note-a)", "var(--arch-a)"],
  b: ["var(--note-b)", "var(--arch-b)"],
  c: ["var(--note-c)", "var(--arch-c)"],
  d: ["var(--note-d)", "var(--arch-d)"],
  warn: ["var(--warn-bg)", "var(--slot-4)"],
  grey: ["var(--raised)", "var(--arch-neutral)"],
};

/** Background and line colour of a layer, the same as in the figures. */
export function toneOf(layer: string): [fill: string, line: string] {
  return TONES[LAYERS.find((l) => l.id === layer)!.tone];
}

/** The file name without its folder: `core.agent` becomes `agent`, a package becomes `__init__`. */
export function shortName(module: Module): string {
  return module.file.split("/").pop()!.replace(".py", "");
}
