import { type ConversationMessage } from "./api";

const HISTORY_KEY = "askmydocs-history";

// A question with its answer; `index` is the question's place in the history.
export type Exchange = {
  index: number;
  question: string;
  answer: ConversationMessage;
};

export function loadHistory(): ConversationMessage[] {
  try {
    const saved = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
    return Array.isArray(saved)
      ? saved
          .filter(
            (item) =>
              item &&
              ["user", "assistant"].includes(item.role) &&
              typeof item.content === "string",
          )
          .slice(-50)
      : [];
  } catch {
    return [];
  }
}

export function saveHistory(history: ConversationMessage[]) {
  try {
    // 本地显示最多保留 50 条；发给后端时还会缩减为最近 12 条。
    localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(-50)));
  } catch {
    /* Storage may be disabled or full; the current conversation still works. */
  }
}

export function toExchanges(history: ConversationMessage[]): Exchange[] {
  return history.flatMap((message, index) => {
    const answer = history[index + 1];
    return message.role === "user" && answer?.role === "assistant"
      ? [{ index, question: message.content, answer }]
      : [];
  });
}
