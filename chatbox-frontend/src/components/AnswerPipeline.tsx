import { Check, PenLine, Search, ShieldCheck } from "lucide-react";

const steps = [
  {
    icon: Search,
    title: "Find passages",
    text: "Searches your PDFs by meaning and by keyword.",
  },
  {
    icon: PenLine,
    title: "Draft claims",
    text: "Writes short claims, each tied to a passage.",
  },
  {
    icon: ShieldCheck,
    title: "Check every claim",
    text: "Checks each claim again and drops unsupported ones.",
  },
];

// Backend phases mapped to the step they belong to. Summaries use other phases.
const phaseStep: Record<string, number> = {
  understanding: 0,
  searching: 0,
  searching_more: 0,
  drafting: 1,
  checking: 2,
};

const plural = (count: number, word: string) =>
  `${count} ${word}${count === 1 ? "" : "s"}`;

export function PipelineIntro() {
  return (
    <section aria-label="How answers are made" className="mt-12">
      <ol className="grid gap-6 sm:grid-cols-3">
        {steps.map(({ icon: Icon, title, text }) => (
          <li key={title}>
            <Icon aria-hidden className="h-5 w-5 text-blue-600" />
            <h3 className="mt-2 text-sm font-semibold text-slate-900">
              {title}
            </h3>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">
              {text}
            </p>
          </li>
        ))}
      </ol>
    </section>
  );
}

type PipelineProgressProps = {
  // A backend phase, or "done" after a finished answer.
  phase: string;
  checkedClaims: number;
  citedPassages: number;
};

export function PipelineProgress({
  phase,
  checkedClaims,
  citedPassages,
}: PipelineProgressProps) {
  if (phase === "done")
    return (
      <div>
        <p className="flex items-center gap-2 text-sm font-medium text-blue-700">
          <ShieldCheck aria-hidden className="h-4 w-4 shrink-0" />
          {checkedClaims
            ? `${plural(checkedClaims, "claim")} checked against ${plural(citedPassages, "passage")}`
            : "No claim passed the check"}
        </p>
        <p className="mt-1 text-[13px] text-slate-600">
          Matches what your PDF says, not whether the PDF is right.
        </p>
      </div>
    );
  const current = phaseStep[phase] ?? -1;
  if (current < 0) return null;
  return (
    <ol className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
      {steps.map(({ icon: Icon, title }, index) => (
        <li
          key={title}
          aria-current={index === current ? "step" : undefined}
          className={`flex items-center gap-1.5 ${
            index === current
              ? "font-semibold text-blue-700"
              : index < current
                ? "text-slate-700"
                : "text-slate-500"
          }`}
        >
          {index < current ? (
            <Check aria-hidden className="h-4 w-4 text-blue-600" />
          ) : (
            <Icon
              aria-hidden
              className={`h-4 w-4 ${index === current ? "motion-safe:animate-pulse" : ""}`}
            />
          )}
          {title}
        </li>
      ))}
    </ol>
  );
}
