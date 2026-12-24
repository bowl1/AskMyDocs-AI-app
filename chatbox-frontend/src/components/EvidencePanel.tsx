import { useEffect, useRef } from "react";
import { type Source, type SourceSelection } from "../api";

type EvidencePanelProps = {
  // Undefined when a saved answer predates stored passages.
  sources: Source[] | undefined;
  selection: SourceSelection | null;
  onSelect: (selection: SourceSelection) => void;
  busy: boolean;
};

// PDF text breaks at the page's line width. Join those wraps for reading, but
// keep short lines, list items and table rows. Same length, so offsets hold.
function reflow(text: string) {
  const lines = text.split("\n");
  return lines
    .map((line, index) => {
      if (index === lines.length - 1) return line;
      const content = line.trimEnd();
      const wrapped =
        content.length >= 60 &&
        !/[.:;]$/.test(content) &&
        !line.includes(" | ") &&
        !/^\s*(\(\w{1,3}\)|\d+\.|[•–])\s/.test(lines[index + 1]);
      if (!wrapped) return `${line}\n`;
      return `${line}${content.endsWith("-") ? "\u200b" : " "}`;
    })
    .join("");
}

// Splits a passage into plain and highlighted runs; overlapping quotes merge.
function highlight(text: string, quotes: string[]) {
  const ranges = quotes
    .map((quote) => ({ start: text.indexOf(quote), length: quote.length }))
    .filter(({ start, length }) => start >= 0 && length > 0)
    .sort((a, b) => a.start - b.start);
  const shown = reflow(text);
  const runs: { text: string; marked: boolean }[] = [];
  let at = 0;
  for (const { start, length } of ranges) {
    const end = start + length;
    if (end <= at) continue;
    if (start > at) runs.push({ text: shown.slice(at, start), marked: false });
    runs.push({ text: shown.slice(Math.max(at, start), end), marked: true });
    at = end;
  }
  runs.push({ text: shown.slice(at), marked: false });
  return runs;
}

export default function EvidencePanel({
  sources,
  selection,
  onSelect,
  busy,
}: EvidencePanelProps) {
  const selected =
    sources?.find((source) => source.id === selection?.id) ?? sources?.[0];
  const claim = selection?.claim ?? null;
  const runs = selected
    ? highlight(
        selected.text,
        (selected.quotes ?? [])
          .filter((quote) => claim === null || quote.claim === claim)
          .map((quote) => quote.text),
      )
    : [];
  const container = useRef<HTMLDivElement>(null);
  const passage = useRef<HTMLDivElement>(null);
  // Each click creates a new selection, so reopening a source scrolls again.
  useEffect(() => {
    const scroller = container.current;
    if (!selection || !scroller || !passage.current) return;
    // Keyboard and small-screen users land on the passage.
    passage.current.focus({ preventScroll: true });
    const target = passage.current.querySelector("mark") ?? passage.current;
    if (getComputedStyle(scroller).overflowY === "auto") {
      // Wide layout: scroll only the panel, so the answer stays in place.
      const offset =
        target.getBoundingClientRect().top -
        scroller.getBoundingClientRect().top;
      scroller.scrollTo({ top: scroller.scrollTop + offset - 72 });
    } else target.scrollIntoView({ block: "center" });
  }, [selection]);
  return (
    <aside
      aria-label="Sources"
      className="min-w-0 rounded-2xl bg-white p-6 shadow-lg shadow-blue-100/60 lg:col-start-2 xl:sticky xl:top-6 xl:col-start-auto xl:flex xl:max-h-[calc(100vh-3rem)] xl:flex-col xl:self-start"
    >
      {sources && selected ? (
        <>
          <h2 className="text-base font-bold text-slate-900">Sources</h2>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {sources.map((source) => (
              <button
                key={source.id}
                type="button"
                aria-pressed={selected.id === source.id}
                title={source.source}
                className="min-h-9 rounded-full bg-blue-50 px-3 text-[13px] font-semibold text-blue-800 transition hover:bg-blue-100 aria-pressed:bg-blue-600 aria-pressed:text-white"
                onClick={() => onSelect({ id: source.id, claim: null })}
              >
                {source.id} · page {source.page}
              </button>
            ))}
          </div>
          <div
            ref={container}
            className="-mx-2 mt-4 px-2 xl:min-h-0 xl:overflow-y-auto"
          >
            <div
              ref={passage}
              role="region"
              tabIndex={-1}
              aria-label={`Source ${selected.id} passage`}
              className="focus:outline-none"
            >
              <p className="flex items-baseline justify-between gap-4 text-[13px]">
                <span className="min-w-0 break-words font-semibold">
                  {selected.source}
                </span>
                <span className="shrink-0 text-slate-600">
                  page {selected.page}
                </span>
              </p>
              <blockquote className="mt-3 whitespace-pre-line break-words text-[15px] leading-[1.7] text-slate-700">
                {runs.map((run, index) =>
                  run.marked ? (
                    <mark
                      key={index}
                      className="box-decoration-clone bg-amber-200/80 px-0.5 text-slate-900"
                    >
                      {run.text}
                    </mark>
                  ) : (
                    run.text
                  ),
                )}
              </blockquote>
            </div>
          </div>
        </>
      ) : (
        <>
          <h2 className="text-base font-bold text-slate-900">Sources</h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600">
            {busy
              ? "Cited passages will appear here as they are checked."
              : sources
                ? "This response has no page citations."
                : "The passages for this older answer were not saved. Ask again to see them."}
          </p>
        </>
      )}
    </aside>
  );
}
