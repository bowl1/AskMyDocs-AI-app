import { type Exchange } from "../history";

type HistoryCardProps = {
  exchanges: Exchange[];
  onOpen: (exchange: Exchange) => void;
  disabled: boolean;
};

const HistoryCard = ({ exchanges, onOpen, disabled }: HistoryCardProps) => {
  if (!exchanges.length) return null;
  return (
    <section aria-label="Conversation history">
      <h2 className="px-3 text-sm font-bold text-slate-900">
        Other questions in this conversation
      </h2>
      <ul className="mt-2">
        {exchanges.map((exchange) => (
          <li key={exchange.index}>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onOpen(exchange)}
              className="block w-full rounded-xl px-3 py-2.5 text-left transition hover:bg-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 disabled:opacity-60"
            >
              <span className="block break-words text-[15px] font-medium text-slate-900">
                {exchange.question}
              </span>
              <span className="mt-0.5 block truncate text-sm text-slate-600">
                {exchange.answer.content.replace(/\s*\[C\d+\]/g, "")}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
};

export default HistoryCard;
