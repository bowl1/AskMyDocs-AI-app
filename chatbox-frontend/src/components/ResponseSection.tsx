import { useEffect, useRef, useState } from "react";
import { Button } from "./ui/button";
import { type Source } from "../api";

type ResponseSectionProps = {
  response: string;
  copied: boolean;
  onCopy: () => void;
  sources: Source[];
};

export default function ResponseSection({
  response,
  copied,
  onCopy,
  sources,
}: ResponseSectionProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  const selected = sources.find((source) => source.id === selectedId);
  useEffect(() => {
    if (selected) panel.current?.focus({ preventScroll: true });
  }, [selected]);
  if (!response) return null;
  return (
    <section className="space-y-3" aria-label="Answer and sources">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-slate-800">Answer</h2>
        <Button variant="ghost" size="sm" onClick={onCopy}>
          {copied ? "Copied!" : "Copy"}
        </Button>
      </div>
      <div
        className="whitespace-pre-line rounded-xl border border-slate-200 bg-slate-50 p-4 text-base leading-relaxed text-slate-900"
        data-testid="main-reply"
      >
        {response.split(/(\[C\d+\])/g).map((part, index) => {
          const id = /^\[(C\d+)\]$/.exec(part)?.[1];
          return id && sources.some((source) => source.id === id) ? (
            <button
              key={index}
              type="button"
              className="mx-1 rounded bg-blue-100 px-1 text-blue-800 underline focus:outline-2"
              aria-label={`Open source ${id}`}
              onClick={() => setSelectedId(id)}
            >
              {part}
            </button>
          ) : (
            <span key={index}>{part}</span>
          );
        })}
      </div>
      {!!sources.length && (
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-700">
          <h3 className="font-semibold">
            Sources · click a citation to inspect the passage
          </h3>
          <div className="flex flex-wrap gap-2">
            {sources.map((source) => (
              <button
                key={source.id}
                type="button"
                aria-pressed={selectedId === source.id}
                className="rounded border border-blue-200 px-3 py-2 text-left hover:bg-blue-50 aria-pressed:bg-blue-100"
                onClick={() =>
                  setSelectedId(selectedId === source.id ? null : source.id)
                }
              >
                [{source.id}] {source.source} · page {source.page}
              </button>
            ))}
          </div>
          {selected && (
            <div
              ref={panel}
              role="region"
              tabIndex={-1}
              aria-label={`Source ${selected.id} passage`}
              className="rounded-lg bg-blue-50 p-3 focus:outline-2 focus:outline-blue-400"
            >
              <p className="mb-2 font-semibold">
                {selected.source} · page {selected.page}
              </p>
              <blockquote className="max-h-80 overflow-y-auto whitespace-pre-wrap border-l-2 border-blue-300 pl-3">
                {selected.text}
              </blockquote>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
