import Link from "next/link";
import { isValidElement, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Highlighted, SourceBlock } from "./Code";
import { MetricTable, columns } from "@/components/ui/MetricTable";
import { loadRuns } from "@/lib/data";
import { Diagram } from "./Diagram";
import { ModuleMap } from "./ModuleMap";
import { ModuleTable } from "./ModuleTable";

/**
 * Renders a documentation page. Four code-fence extensions keep the text tied to the code and the results:
 *   ```source src/teamlab/core/agent.py#Agent.step   the real method, read from the repository
 *   ```diagram layers                                public/diagrams/layers.svg
 *   ```metrics main 2                                the metric table of an experiment and scenario
 *   ```modules map                                   the interactive module map, or `table` for all files
 */
export function Markdown({ content }: { content: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        pre: ({ children }) => <>{children}</>,
        code: ({ node, className, children }) => {
          const text = String(children ?? "");
          const lang = /language-([\w-]+)/.exec(className ?? "")?.[1];
          const meta = (node?.data as { meta?: string } | undefined)?.meta ?? "";
          if (lang === "source") return <SourceBlock spec={meta.trim()} />;
          if (lang === "diagram") return <Diagram name={meta.trim()} />;
          if (lang === "metrics") return <Metrics spec={meta.trim()} />;
          if (lang === "modules") return meta.trim() === "table" ? <ModuleTable /> : <ModuleMap />;
          if (!lang && !text.includes("\n")) return <code>{children}</code>;
          return (
            <div className="sheet my-6 overflow-hidden">
              <Highlighted code={text.replace(/\n$/, "")} lang={lang ?? "text"} />
            </div>
          );
        },
        h2: ({ children }) => <h2 id={slugOf(textOf(children))}>{children}</h2>,
        a: ({ href = "", children }) =>
          href.startsWith("/") ? (
            <Link href={href}>{children}</Link>
          ) : (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          ),
        table: ({ children }) => (
          <div className="sheet my-6 overflow-x-auto">
            <table className="table">{children}</table>
          </div>
        ),
        // A cell that starts with a figure is laid out left-to-right, or its parts would swap places.
        td: ({ children }) =>
          typeof children === "string" && /^[\s\d+\-−–.[(]/.test(children) && !/[آ-ی]/.test(children) ? <td className="n">{children}</td> : <td>{children}</td>,
      }}
    >
      {content}
    </ReactMarkdown>
  );
}

function Metrics({ spec }: { spec: string }) {
  const [experiment, scenario] = spec.split(" ");
  return (
    <div className="sheet my-6">
      <MetricTable columns={columns(loadRuns(experiment), Number(scenario))} change={scenario === "2"} />
    </div>
  );
}

/** The plain text of a heading, also when a part of it is inline code. */
function textOf(node: ReactNode): string {
  if (Array.isArray(node)) return node.map(textOf).join("");
  if (isValidElement<{ children?: ReactNode }>(node)) return textOf(node.props.children);
  return String(node ?? "");
}

export function slugOf(heading: string): string {
  return heading.trim().replace(/[^\p{L}\p{N}]+/gu, "-");
}
