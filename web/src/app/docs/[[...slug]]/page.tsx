import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Markdown, slugOf } from "@/components/docs/Markdown";
import { DOC_PAGES } from "@/lib/docPages";
import { headingsOf, readDoc } from "@/lib/docs";

type Props = { params: Promise<{ slug?: string[] }> };

export function generateStaticParams() {
  return DOC_PAGES.map((p) => ({ slug: p.slug ? [p.slug] : [] }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const slug = (await params).slug?.[0] ?? "";
  return { title: DOC_PAGES.find((p) => p.slug === slug)?.title };
}

export default async function DocumentationPage({ params }: Props) {
  const slug = (await params).slug?.[0] ?? "";
  const index = DOC_PAGES.findIndex((p) => p.slug === slug);
  const content = readDoc(slug);
  if (index < 0 || content === null) notFound();
  const headings = headingsOf(content);
  return (
    <div className="sheet px-5 py-6 md:px-9 md:py-8">
      <article className="docs mx-auto max-w-[940px]">
        {headings.length > 2 && (
          <details className="mb-6 rounded-[10px] bg-raised px-4 py-2 text-[14.5px] leading-7">
            <summary className="cursor-pointer font-medium">در این صفحه</summary>
            <ul>
              {headings.map((h) => (
                <li key={h}>
                  <a href={`#${slugOf(h)}`}>{h}</a>
                </li>
              ))}
            </ul>
          </details>
        )}
        <Markdown content={content} />
        <nav className="mt-14 grid grid-cols-2 gap-4 border-t border-border pt-5 text-[15px] leading-7" aria-label="صفحهٔ قبل و بعد">
          <Neighbour page={DOC_PAGES[index - 1]} label="قبلی" />
          <Neighbour page={DOC_PAGES[index + 1]} label="بعدی" end />
        </nav>
      </article>
    </div>
  );
}

function Neighbour({ page, label, end = false }: { page?: (typeof DOC_PAGES)[number]; label: string; end?: boolean }) {
  if (!page) return <span />;
  return (
    <Link href={page.slug ? `/docs/${page.slug}/` : "/docs/"} className={`!no-underline ${end ? "text-end" : ""}`}>
      <span className="block text-[13px] text-muted">{label}</span>
      <span className="font-medium">{page.title}</span>
    </Link>
  );
}
