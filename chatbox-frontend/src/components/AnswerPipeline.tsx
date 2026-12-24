import { Check, PenLine, Search, ShieldCheck } from "lucide-react";

const steps = [
  {
    icon: Search,
    title: "Find passages",
    text: "Searches your PDFs by meaning and by keyword",
  },
  {
    icon: PenLine,
    title: "Draft claims",
    text: "The model writes claims, each with a citation",
  },
  {
    icon: ShieldCheck,
    title: "Check every claim",
    text: "A second model call and code checks remove unsupported claims",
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

type AnswerPipelineProps = {
  // A backend phase, "done" after a finished answer, or "" when idle.
  phase: string;
  checkedClaims: number;
  citedPassages: number;
};

export default function AnswerPipeline({
  phase,
  checkedClaims,
  citedPassages,
}: AnswerPipelineProps) {
  const done = phase === "done";
  const current = done ? steps.length : (phaseStep[phase] ?? -1);
  return (
    <section aria-label="How answers are made">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 className="text-base font-bold text-slate-800">
          How the AI builds each answer
        </h2>
        {done && (
          <p className="text-sm font-semibold text-blue-700">
            {checkedClaims
              ? `${checkedClaims} checked ${checkedClaims === 1 ? "claim" : "claims"} from ${citedPassages} ${citedPassages === 1 ? "passage" : "passages"}`
              : "No claim passed the check"}
          </p>
        )}
      </div>
      <ol className="mt-3 grid gap-2 sm:grid-cols-3">
        {steps.map(({ icon: Icon, title, text }, index) => {
          const active = index === current;
          const complete = index < current;
          return (
            <li
              key={title}
              aria-current={active ? "step" : undefined}
              className={`flex gap-3 rounded-xl border p-3 transition-colors sm:flex-col sm:gap-2 ${
                active
                  ? "border-blue-600 bg-blue-600"
                  : complete
                    ? "border-blue-200 bg-blue-50"
                    : "border-blue-100 bg-white"
              }`}
            >
              <span
                className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
                  active
                    ? "bg-white text-blue-700 motion-safe:animate-pulse"
                    : complete
                      ? "bg-blue-600 text-white"
                      : "bg-blue-50 text-blue-700"
                }`}
              >
                {complete ? (
                  <Check aria-hidden className="h-4 w-4" />
                ) : (
                  <Icon aria-hidden className="h-4 w-4" />
                )}
              </span>
              <div>
                <h3
                  className={`text-sm font-bold ${active ? "text-white" : "text-slate-800"}`}
                >
                  {title}
                </h3>
                <p
                  className={`mt-0.5 text-[13px] leading-snug ${active ? "text-blue-50" : "text-slate-600"}`}
                >
                  {text}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
