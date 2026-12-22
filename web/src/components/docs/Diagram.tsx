import { readFileSync } from "node:fs";
import path from "node:path";

/** An inlined SVG from public/diagrams, so that it uses the site's fonts and follows the theme. */
export function Diagram({ name }: { name: string }) {
  const svg = readFileSync(path.join(process.cwd(), "public", "diagrams", `${name}.svg`), "utf-8");
  return (
    <figure className="diagram">
      <div dir="ltr" className="diagram-canvas" dangerouslySetInnerHTML={{ __html: svg }} />
    </figure>
  );
}
