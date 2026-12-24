import { Clock } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "./ui/card";
import { Button } from "./ui/button";
import { type ConversationMessage } from "../api";

type HistoryCardProps = {
  history: ConversationMessage[];
  // The newest exchange is already on screen as the current answer.
  hideLatest: boolean;
  onReset: () => void;
  disabled?: boolean;
};

const HistoryCard = ({
  history,
  hideLatest,
  onReset,
  disabled,
}: HistoryCardProps) => {
  if (!history.length) return null;
  const earlier = hideLatest ? history.slice(0, -2) : history;
  return (
    <Card className="border-pink-100/70 bg-white/90 shadow-xl shadow-pink-100/40 backdrop-blur">
      <CardHeader className="flex-row flex-wrap items-center justify-between gap-3 space-y-0 p-5 lg:p-6">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-amber-100">
            <Clock aria-hidden className="h-4 w-4 text-amber-700" />
          </span>
          <CardTitle className="text-xl text-slate-800">
            Conversation History
          </CardTitle>
        </div>
        {/* 清空的是对话历史，上传的文档仍留在当前会话。 */}
        <Button
          onClick={onReset}
          disabled={disabled}
          variant="outline"
          className="rounded-full border-pink-200 bg-white/80 text-pink-700 hover:bg-pink-50"
          size="sm"
        >
          New conversation / Clear history
        </Button>
      </CardHeader>
      {!!earlier.length && (
        <CardContent className="space-y-3 px-5 pb-5 lg:px-6 lg:pb-6">
          {earlier.map((msg, index) => (
            <div
              key={index}
              className={`rounded-xl border p-3 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "border-cyan-100 bg-cyan-50/80"
                  : "border-amber-100 bg-amber-50/80"
              }`}
            >
              <strong className="text-slate-800">
                {msg.role === "user" ? "You" : "AskMyDocs"}:
              </strong>
              <p className="mt-1 whitespace-pre-line break-words text-slate-700">
                {msg.content}
              </p>
            </div>
          ))}
        </CardContent>
      )}
    </Card>
  );
};

export default HistoryCard;
