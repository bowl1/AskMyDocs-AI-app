import { useEffect, useRef } from "react";
import { type Source, type SourceSelection } from "../api";

type EvidencePanelProps = {
  sources: Source[];
  selection: SourceSelection | null;
  onSelect: (selection: SourceSelection) => void;
  hasResponse: boolean;
  busy: boolean;
};

const sheet = "rounded-xl border border-blue-100 bg-blue-50/60 p-4";

// Shown before the first answer so the empty screen explains what citations do.
const Example = () => (
  <>
    <h2 className="text-xl font-bold leading-snug text-slate-800">
      Click a citation to read the page behind it
    </h2>
    <figure className="mt-4">
      <div className={sheet}>
        <p className="text-sm leading-relaxed text-slate-800">
          The controller must respond within one month of receiving the request.{" "}
          <span className="rounded-md bg-blue-600 px-1.5 text-[13px] font-semibold text-white">
            C1
          </span>
        </p>
      </div>
      <div aria-hidden className="ml-8 h-6 w-0.5 bg-blue-300" />
      <div className={sheet}>
        <p className="text-sm font-semibold text-slate-800">Article 12</p>
        <p className="mt-1 text-sm leading-relaxed text-slate-700">
          3. The controller shall provide information on action taken on a
          request under Articles 15 to 22 to the data subject{" "}
          <span className="box-decoration-clone bg-amber-200/80 px-0.5 text-slate-900">
            without undue delay and in any event within one month of receipt of
            the request.
          </span>
        </p>
      </div>
      <figcaption className="mt-3 text-[13px] text-slate-600">
        Illustration using the GDPR sample PDF.
      </figcaption>
    </figure>
  </>
);

// Splits a passage into plain and highlighted runs; overlapping quotes merge.
function highlight(text: string, quotes: string[]) {
  const ranges = quotes
    .map((quote) => ({ start: text.indexOf(quote), length: quote.length }))
    .filter(({ start, length }) => start >= 0 && length > 0)
    .sort((a, b) => a.start - b.start);
  const runs: { text: string; marked: boolean }[] = [];
  let at = 0;
  for (const { start, length } of ranges) {
    const end = start + length;
    if (end <= at) continue;
    if (start > at) runs.push({ text: text.slice(at, start), marked: false });
    runs.push({ text: text.slice(Math.max(at, start), end), marked: true });
    at = end;
  }
  runs.push({ text: text.slice(at), marked: false });
  return runs;
}

export default function EvidencePanel({
  sources,
  selection,
  onSelect,
  hasResponse,
  busy,
}: EvidencePanelProps) {
  const selected =
    sources.find((source) => source.id === selection?.id) ?? sources[0];
  const claim = selection?.claim ?? null;
  const runs = selected
    ? highlight(
        selected.text,
        (selected.quotes ?? [])
          .filter((quote) => claim === null || quote.claim === claim)
          .map((quote) => quote.text),
      )
    : [];
  const container = useRef<HTMLElement>(null);
  const passage = useRef<HTMLDivElement>(null);
  // Each click creates a new selection, so reopening a source scrolls again.
  useEffect(() => {
    const aside = container.current;
    if (!selection || !aside || !passage.current) return;
    // Keyboard and small-screen users land on the passage.
    passage.current.focus({ preventScroll: true });
    const target = passage.current.querySelector("mark") ?? passage.current;
    if (getComputedStyle(aside).overflowY === "auto") {
      // Wide layout: scroll only the panel, so the answer stays in place.
      const offset =
        target.getBoundingClientRect().top - aside.getBoundingClientRect().top;
      aside.scrollTo({ top: aside.scrollTop + offset - 180 });
    } else target.scrollIntoView({ block: "center" });
  }, [selection]);
  return (
    <aside
      ref={container}
      aria-label="Sources"
      className="min-w-0 rounded-2xl border border-blue-100/70 bg-white/90 p-5 shadow-xl shadow-blue-100/40 backdrop-blur lg:col-start-2 xl:sticky xl:top-6 xl:col-start-auto xl:max-h-[calc(100vh-3rem)] xl:self-start xl:overflow-y-auto"
    >
      {selected ? (
        <>
          <h2 className="text-xl font-bold text-slate-800">Sources</h2>
          <div className="mt-4 flex flex-wrap gap-2">
            {sources.map((source) => (
              <button
                key={source.id}
                type="button"
                aria-pressed={selected.id === source.id}
                title={source.source}
                className="min-h-10 rounded-lg border border-blue-200 px-3 text-sm font-semibold text-blue-800 transition hover:bg-blue-50 aria-pressed:border-blue-600 aria-pressed:bg-blue-600 aria-pressed:text-white"
                onClick={() => onSelect({ id: source.id, claim: null })}
              >
                {source.id} · page {source.page}
              </button>
            ))}
          </div>
          <div
            ref={passage}
            role="region"
            tabIndex={-1}
            aria-label={`Source ${selected.id} passage`}
            className={`${sheet} mt-4 scroll-mt-32 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400`}
          >
            <p className="flex items-baseline justify-between gap-4 border-b border-blue-100 pb-2 text-sm">
              <span className="min-w-0 break-words font-semibold">
                {selected.source}
              </span>
              <span className="shrink-0 text-slate-600">
                page {selected.page}
              </span>
            </p>
            {runs.some((run) => run.marked) && (
              <p className="mt-3 text-[13px] text-slate-600">
                Highlighted:{" "}
                {claim === null
                  ? "text supporting the claims that cite this source"
                  : "text supporting the claim you selected"}
              </p>
            )}
            <blockquote className="mt-3 whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-700">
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
        </>
      ) : hasResponse || busy ? (
        <>
          <h2 className="text-xl font-bold text-slate-800">Sources</h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-600">
            {busy
              ? "Cited passages will appear here as they are checked."
              : "This response has no page citations. Ask a specific question to see the passages behind an answer."}
          </p>
        </>
      ) : (
        <Example />
      )}
    </aside>
  );
}
