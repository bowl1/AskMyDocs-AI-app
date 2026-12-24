import { ChevronRight } from "lucide-react";
import { type ConversationMessage } from "../api";

type HistoryCardProps = {
  history: ConversationMessage[];
  // The newest exchange is already on screen as the current answer.
  hideLatest: boolean;
};

const HistoryCard = ({ history, hideLatest }: HistoryCardProps) => {
  const earlier = hideLatest ? history.slice(0, -2) : history;
  if (!earlier.length) return null;
  return (
    // Folded away while a current answer is on screen, open after a reload.
    <details open={!hideLatest} className="group px-1">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 text-sm font-semibold text-slate-700 hover:text-blue-700 [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden
          className="h-4 w-4 transition-transform group-open:rotate-90"
        />
        Earlier in this conversation
      </summary>
      <div className="mt-4 space-y-5 pl-[22px]">
        {earlier.map((msg, index) => (
          <div key={index}>
            <span className="sr-only">
              {msg.role === "user" ? "You" : "AskMyDocs"}:
            </span>
            <p
              className={`whitespace-pre-line break-words text-[15px] leading-relaxed ${
                msg.role === "user"
                  ? "font-semibold text-slate-900"
                  : "-mt-3 text-slate-600"
              }`}
            >
              {msg.content}
            </p>
          </div>
        ))}
      </div>
    </details>
  );
};

export default HistoryCard;
