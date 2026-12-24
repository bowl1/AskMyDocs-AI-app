import { Button } from "./ui/button";
import { type Source, type SourceSelection } from "../api";

type ResponseSectionProps = {
  question: string;
  response: string;
  copied: boolean;
  onCopy: () => void;
  sources: Source[];
  selected: SourceSelection | null;
  onOpenSource: (selection: SourceSelection) => void;
};

export default function ResponseSection({
  question,
  response,
  copied,
  onCopy,
  sources,
  selected,
  onOpenSource,
}: ResponseSectionProps) {
  if (!response) return null;
  const parts = response.split(/(\[C\d+\])/g);
  // Every claim ends with one run of citations, so a new run is a new claim.
  const startsRun = parts.map(
    (part, index) => index % 2 === 1 && !!parts[index - 1].trim(),
  );
  const claimOf = parts.map(
    (_, index) => startsRun.slice(0, index + 1).filter(Boolean).length - 1,
  );
  return (
    <section
      aria-label="Answer"
      className="rounded-xl border border-blue-200 bg-blue-50/50 p-5"
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="min-w-0 break-words text-lg font-bold leading-snug text-slate-900">
          {question}
        </h2>
        <Button
          variant="outline"
          size="sm"
          onClick={onCopy}
          className="shrink-0"
        >
          {copied ? "Copied!" : "Copy"}
        </Button>
      </div>
      <div
        className="mt-3 max-w-[70ch] whitespace-pre-line break-words text-base leading-[1.75] text-slate-900"
        data-testid="main-reply"
      >
        {parts.map((part, index) => {
          const id = /^\[(C\d+)\]$/.exec(part)?.[1];
          const active =
            !!id && selected?.id === id && selected.claim === claimOf[index];
          return id && sources.some((source) => source.id === id) ? (
            <button
              key={index}
              type="button"
              aria-pressed={active}
              className="mx-0.5 rounded-md bg-blue-600 px-1.5 text-sm font-semibold leading-6 text-white transition hover:bg-blue-700 aria-pressed:bg-amber-200 aria-pressed:text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600"
              aria-label={`Open source ${id}`}
              onClick={() => onOpenSource({ id, claim: claimOf[index] })}
            >
              {id}
            </button>
          ) : (
            <span key={index}>{part}</span>
          );
        })}
      </div>
    </section>
  );
}
