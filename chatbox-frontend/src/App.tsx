import React, { useState, useEffect, useRef } from "react";
import { ArrowUp, Plus, Square, Trash2 } from "lucide-react";
import {
  toneOptions,
  languageOptions,
  CustomSelect,
} from "./components/option";
import { Button } from "./components/ui/button";
import { Textarea } from "./components/ui/textarea";
import {
  streamAnswer,
  getSamplePdf,
  SAMPLE_NAME,
  SAMPLE_URL,
  type StreamEvent,
  uploadPdf,
  deleteDocument,
  listDocuments,
  SessionExpiredError,
  type StoredDocument,
  type ConversationMessage,
  type Source,
  type SourceSelection,
} from "./api";
import UploadCard from "./components/UploadCard";
import ResponseSection from "./components/ResponseSection";
import { PipelineIntro, PipelineProgress } from "./components/AnswerPipeline";
import EvidencePanel from "./components/EvidencePanel";
import HistoryCard from "./components/HistoryCard";
import {
  type Exchange,
  loadHistory,
  saveHistory,
  toExchanges,
} from "./history";

const Home = () => {
  const controller = useRef<AbortController | null>(null);
  // Reopen the latest answer after a reload.
  const [restored] = useState(() => toExchanges(loadHistory()).at(-1));
  // Which exchange is on screen; null while a new answer is being written.
  const [shown, setShown] = useState<number | null>(restored?.index ?? null);
  const [status, setStatus] = useState("");
  const [uploadPercent, setUploadPercent] = useState<number | null>(null);
  // Drives the pipeline steps; only real backend events advance it.
  const [phase, setPhase] = useState(restored ? "done" : "");
  const [checkedClaims, setCheckedClaims] = useState(
    restored?.answer.checkedClaims ?? 0,
  );
  const onEvent = (event: StreamEvent) => {
    if (event.kind === "claim") {
      setCheckedClaims((count) => count + 1);
      setResponse((previous) =>
        previous ? `${previous}\n\n${event.data.text}` : event.data.text,
      );
      // A later claim may cite a known source; keep the passage, add its quotes.
      setSources((previous) => {
        const merged = [...(previous ?? [])];
        for (const source of event.data.sources) {
          const at = merged.findIndex((item) => item.id === source.id);
          if (at < 0) merged.push(source);
          else
            merged[at] = {
              ...merged[at],
              quotes: [...(merged[at].quotes ?? []), ...(source.quotes ?? [])],
            };
        }
        return merged;
      });
    } else {
      setPhase(event.data.phase);
      const messages: Record<string, string> = {
        understanding: "Understanding your question…",
        searching: "Finding relevant passages…",
        drafting: "Preparing an answer…",
        checking: "Checking the answer against the PDF…",
        searching_more: "Looking for missing information…",
        summarizing: "Reading document sections…",
        combining: "Combining section summaries…",
      };
      setStatus(
        `${messages[event.data.phase] || "Working…"}${event.data.total ? ` ${event.data.current}/${event.data.total}` : ""}`,
      );
    }
  };
  const [intent, setIntent] = useState<string>("");
  const [style, setStyle] = useState<string>("Formal");
  const [language, setLanguage] = useState<string>("English");
  const [response, setResponse] = useState<string>(
    restored?.answer.content ?? "",
  );
  const [loading, setLoading] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  // Undefined when an older saved answer has no stored passages.
  const [sources, setSources] = useState<Source[] | undefined>(
    restored ? restored.answer.sources : [],
  );
  const [selectedSource, setSelectedSource] = useState<SourceSelection | null>(
    null,
  );
  const [asked, setAsked] = useState(restored?.question ?? "");
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadMsg, setUploadMsg] = useState<string>("");
  // 历史仅在当前浏览器恢复；匿名令牌由 API 模块独立保存。
  const [history, setHistory] = useState<ConversationMessage[]>(loadHistory);
  const [documents, setDocuments] = useState<StoredDocument[]>([]);
  // 空选择表示当前会话全部文档，非空时限制问答和摘要范围。
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [errorMessage, setErrorMessage] = useState("");
  const [summarizing, setSummarizing] = useState<boolean>(false);
  // 操作期间禁用范围切换和删除，减少请求与界面文档状态不一致。
  const busy = loading || uploading || summarizing;
  const reportError = (error: unknown) => {
    // 过期后同时清除旧历史和证据，避免它们出现在新会话的界面里。
    if (error instanceof SessionExpiredError) {
      setHistory([]);
      setDocuments([]);
      setSelectedIds([]);
      setSources([]);
      setResponse("");
      localStorage.removeItem("askmydocs-history");
    }
    setErrorMessage(error instanceof Error ? error.message : "Request failed.");
  };
  const refreshDocuments = async () => {
    const result = await listDocuments();
    setDocuments(result.documents);
    // 刷新文档列表时剔除已经不存在的选择项。
    setSelectedIds((prev) =>
      prev.filter((id) => result.documents.some((doc) => doc.id === id)),
    );
  };
  useEffect(() => {
    refreshDocuments().catch(reportError);
  }, []);
  useEffect(() => saveHistory(history), [history]);
  // 开启新对话只清空消息和答案，不删除该匿名会话上传的文档。
  const resetConversation = () => {
    setHistory([]);
    setResponse("");
    setSources([]);
    setErrorMessage("");
    setStatus("");
    setPhase("");
    setShown(null);
  };
  const removeDocument = async (id: string) => {
    setUploading(true);
    setErrorMessage("");
    try {
      await deleteDocument(id);
      await refreshDocuments();
      resetConversation();
    } catch (error) {
      reportError(error);
    } finally {
      setUploading(false);
    }
  };

  // Abort closes the stream; the backend checks cancellation between provider calls.
  const runAnswer = async (summary: boolean) => {
    if (busy || (!summary && !intent.trim())) return;
    const question = intent;
    const active = new AbortController();
    let claims = 0;
    controller.current = active;
    (summary ? setSummarizing : setLoading)(true);
    setErrorMessage("");
    setResponse("");
    setSources([]);
    // Citation ids restart at C1 for every answer.
    setSelectedSource(null);
    setPhase("");
    setCheckedClaims(0);
    setShown(null);
    setAsked(summary ? "Summarize PDFs" : question);
    setStatus("Starting…");
    try {
      const result = await streamAnswer(
        summary ? "/summarize/stream" : "/write/stream",
        {
          intent: question,
          style,
          language,
          history,
          document_ids: selectedIds,
        },
        (event) => {
          if (event.kind === "claim") claims += 1;
          onEvent(event);
        },
        active.signal,
      );
      active.signal.throwIfAborted();
      setResponse(result.reply);
      setSources(result.sources || []);
      setPhase("done");
      // The question now heads the answer; a failed one stays for retrying.
      if (!summary) setIntent("");
      setStatus(
        summary
          ? `Summary complete: ${result.covered_chunks} document sections covered.`
          : "Answer complete.",
      );
      setShown(history.length);
      setHistory([
        ...history,
        { role: "user", content: summary ? "Summarize PDFs" : question },
        {
          role: "assistant",
          content: result.reply,
          sources: result.sources || [],
          checkedClaims: claims,
        },
      ]);
    } catch (error: unknown) {
      setPhase("");
      if (active.signal.aborted)
        setStatus(
          "Stopped. Any checked passages already received remain visible.",
        );
      else {
        reportError(error);
        setStatus("");
      }
    } finally {
      controller.current = null;
      setLoading(false);
      setSummarizing(false);
    }
  };
  const handleSubmit = () => runAnswer(false);
  const handleSummarize = () => runAnswer(true);
  const handleCopy = async () => {
    if (!response) return;
    try {
      await navigator.clipboard.writeText(response);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setErrorMessage(
        "Could not copy. Select the answer text and copy it manually.",
      );
    }
  };

  const handleUpload = async (file: File) => {
    setUploading(true);
    setErrorMessage("");
    setUploadMsg("");
    setUploadPercent(0);
    try {
      const res = await uploadPdf(file, setUploadPercent);
      setUploadMsg(
        `${res.duplicate ? "Already indexed" : "Upload complete"}: ${res.name}`,
      );
      await refreshDocuments();
      resetConversation();
    } catch (error: any) {
      console.error("Upload failed:", error);
      setUploadMsg(`Upload failed: ${error.message}`);
      reportError(error);
    } finally {
      setUploading(false);
      setUploadPercent(null);
    }
  };
  const trySample = async () => {
    setUploading(true);
    try {
      const file = await getSamplePdf();
      await handleUpload(file);
    } catch (error) {
      reportError(error);
    } finally {
      setUploading(false);
    }
  };

  const answering = loading || summarizing;
  const openExchange = ({ index, question, answer }: Exchange) => {
    setShown(index);
    setAsked(question);
    setResponse(answer.content);
    setSources(answer.sources);
    setCheckedClaims(answer.checkedClaims ?? 0);
    setSelectedSource(null);
    setPhase("done");
    setStatus("");
    setErrorMessage("");
    window.scrollTo({ top: 0 });
  };
  const otherExchanges = toExchanges(history)
    .filter((exchange) => exchange.index !== shown)
    .reverse();
  const showSources = answering || !!response;
  // The welcome screen gives way as soon as there is a conversation.
  const welcome = !showSources && !history.length;
  const selectStyle =
    "h-9 w-auto gap-1 border-0 bg-transparent px-2 text-sm text-slate-700 shadow-none hover:bg-blue-50";

  return (
    <div className="mx-auto min-h-screen max-w-[1400px] px-4 py-6 sm:px-6">
      <header className="flex min-h-12 items-center justify-between gap-4">
        <h1 className="heading-caveat text-4xl font-black leading-none text-blue-700">
          AskMyDocs
        </h1>
        {!!history.length && (
          <Button
            variant="ghost"
            size="sm"
            disabled={busy}
            onClick={resetConversation}
            className="text-blue-700 shadow-none hover:bg-white"
          >
            <Plus aria-hidden className="mr-1.5 h-4 w-4" />
            New conversation
          </Button>
        )}
      </header>
      <div
        className={`mt-6 grid gap-8 lg:grid-cols-[230px_minmax(0,1fr)] ${showSources ? "xl:grid-cols-[230px_minmax(0,1fr)_380px]" : ""}`}
      >
        <aside
          aria-label="Documents"
          className="min-w-0 space-y-4 lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)] lg:self-start lg:overflow-y-auto"
        >
          <h2 className="text-sm font-bold text-slate-900">Documents</h2>
          {!!documents.length && (
            <ul className="space-y-1">
              {documents.map((doc) => (
                <li key={doc.id} className="flex items-start gap-1 text-sm">
                  <label className="flex min-w-0 flex-1 items-start gap-2 py-1.5 leading-snug">
                    {/* Choosing a scope only matters with several documents. */}
                    {documents.length > 1 && (
                      <input
                        type="checkbox"
                        className="mt-0.5 h-4 w-4 shrink-0 accent-blue-600"
                        checked={selectedIds.includes(doc.id)}
                        disabled={busy}
                        onChange={(event) => {
                          setSelectedIds((prev) =>
                            event.target.checked
                              ? [...prev, doc.id]
                              : prev.filter((id) => id !== doc.id),
                          );
                          resetConversation();
                        }}
                      />
                    )}
                    <span className="min-w-0 break-words">
                      {/* Uploaded PDFs are not kept, so only the sample can be opened. */}
                      {doc.name === SAMPLE_NAME ? (
                        <a
                          href={SAMPLE_URL}
                          target="_blank"
                          rel="noreferrer"
                          title="Preview PDF in a new tab"
                          className="font-medium text-blue-700 underline underline-offset-2 hover:text-blue-900"
                        >
                          {doc.name}
                        </a>
                      ) : (
                        <span className="font-medium text-slate-900">
                          {doc.name}
                        </span>
                      )}{" "}
                      <span className="whitespace-nowrap text-[13px] text-slate-600">
                        ({doc.chunks} chunks)
                      </span>
                      {!!doc.ocr_pages?.length && (
                        <span className="mt-1 block text-[13px] text-slate-600">
                          {doc.ocr_pages.length === 1
                            ? "1 scanned page was"
                            : `${doc.ocr_pages.length} scanned pages were`}{" "}
                          read with OCR. Check names and numbers against the
                          original.
                        </span>
                      )}
                      {!!doc.flagged_pages?.length && (
                        <span className="mt-1 block text-[13px] text-amber-800">
                          Page {doc.flagged_pages.join(", ")} has text that
                          looks like instructions to an AI. It is left out of
                          answers; check whether you trust this file.
                        </span>
                      )}
                    </span>
                  </label>
                  <button
                    type="button"
                    aria-label={`Delete ${doc.name}`}
                    title="Delete"
                    disabled={busy}
                    onClick={() => removeDocument(doc.id)}
                    className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-slate-500 transition hover:bg-white hover:text-red-700 disabled:opacity-50"
                  >
                    <Trash2 aria-hidden className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <UploadCard
            onUpload={handleUpload}
            progress={uploadPercent}
            disabled={busy}
            uploadMsg={uploadMsg}
          />
          {!documents.length && (
            <div className="flex items-center gap-1">
              <Button
                variant="ghost"
                size="sm"
                disabled={busy}
                onClick={trySample}
                className="-ml-3 text-blue-700 shadow-none hover:bg-white"
              >
                Try sample PDF
              </Button>
              <a
                href={SAMPLE_URL}
                target="_blank"
                rel="noreferrer"
                aria-label="Preview sample PDF in a new tab"
                className="rounded px-2 py-1 text-[13px] text-slate-600 underline underline-offset-2 hover:text-slate-900"
              >
                Preview
              </a>
            </div>
          )}
          <details className="text-[13px] leading-relaxed text-slate-600">
            <summary className="cursor-pointer hover:text-slate-900">
              Privacy and limits
            </summary>
            <p className="mt-2">
              Private anonymous session, expires after 24 hours. Up to 5 PDFs of
              100 pages each and 30 operations. Summaries cover up to 80 text
              chunks.
            </p>
            <p className="mt-2">
              Relevant passages are sent to DeepSeek. Emails, phone numbers,
              card numbers and common ID numbers are replaced first; names and
              addresses are not.
            </p>
          </details>
        </aside>

        <main
          className={`min-w-0 space-y-6 ${showSources ? "" : "mx-auto w-full max-w-3xl"} ${welcome ? "lg:pt-16" : ""}`}
        >
          {welcome && (
            <h2 className="text-balance text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
              Ask your PDFs, see the source
            </h2>
          )}
          <div>
            <div className="rounded-2xl bg-white shadow-lg shadow-blue-100/60 ring-1 ring-blue-100 transition focus-within:ring-2 focus-within:ring-blue-400">
              <Textarea
                aria-label="Question"
                disabled={busy}
                rows={2}
                placeholder="Ask a question about your PDF"
                value={intent}
                onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) =>
                  setIntent(e.target.value)
                }
                className="min-h-[84px] resize-none border-0 bg-transparent px-5 pt-4 shadow-none focus-visible:ring-0"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 px-3 pb-3">
                <div className="flex items-center">
                  <CustomSelect
                    label="Tone"
                    options={toneOptions}
                    value={
                      toneOptions.find((option) => option.value === style) ||
                      null
                    }
                    onChange={(option) => option && setStyle(option.value)}
                    className={selectStyle}
                  />
                  <CustomSelect
                    label="Language"
                    options={languageOptions}
                    value={
                      languageOptions.find(
                        (option) => option.value === language,
                      ) || null
                    }
                    onChange={(option) => option && setLanguage(option.value)}
                    className={selectStyle}
                  />
                </div>
                {answering ? (
                  <Button
                    variant="secondary"
                    onClick={() => controller.current?.abort()}
                  >
                    <Square aria-hidden className="mr-2 h-3 w-3 fill-current" />
                    Stop
                  </Button>
                ) : (
                  <Button
                    onClick={handleSubmit}
                    disabled={busy || !documents.length || !intent.trim()}
                  >
                    Ask question
                    <ArrowUp aria-hidden className="ml-2 h-4 w-4" />
                  </Button>
                )}
              </div>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-x-1 px-2">
              {!showSources && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-blue-700 shadow-none hover:bg-white"
                  disabled={busy}
                  onClick={() =>
                    setIntent(
                      "What are the rights to rectification, erasure and data portability, and how quickly must a controller respond to a request?",
                    )
                  }
                >
                  Try a sample question
                </Button>
              )}
              <Button
                variant="ghost"
                size="sm"
                className="text-blue-700 shadow-none hover:bg-white"
                disabled={busy || !documents.length}
                onClick={handleSummarize}
              >
                Summarize PDF
              </Button>
              {documents.length > 1 && (
                <p className="ml-auto text-[13px] text-slate-600">
                  {selectedIds.length
                    ? `Searching ${selectedIds.length} of ${documents.length} documents`
                    : "Searching all documents"}
                </p>
              )}
            </div>
          </div>

          {errorMessage && (
            <p
              role="alert"
              className="rounded-xl bg-red-50 px-4 py-3 text-sm font-medium text-red-700"
            >
              {errorMessage}
            </p>
          )}
          {welcome && <PipelineIntro />}
          <div
            className={
              showSources
                ? "rounded-2xl bg-white p-6 shadow-lg shadow-blue-100/60 sm:p-8"
                : ""
            }
          >
            <div
              className={
                status || (phase === "done" && sources?.length)
                  ? "flex flex-wrap items-center justify-between gap-x-6 gap-y-2"
                  : "sr-only"
              }
            >
              <PipelineProgress
                // Only cited answers went through the claim check.
                phase={phase === "done" && !sources?.length ? "" : phase}
                checkedClaims={checkedClaims}
                citedPassages={sources?.length ?? 0}
              />
              <p
                role="status"
                aria-live="polite"
                className="text-[13px] text-slate-600"
              >
                {status}
              </p>
            </div>
            {!!response && (
              <div className={status || sources?.length ? "mt-6" : ""}>
                <ResponseSection
                  question={asked}
                  response={response}
                  copied={copied}
                  onCopy={handleCopy}
                  sources={sources ?? []}
                  selected={selectedSource}
                  onOpenSource={setSelectedSource}
                />
              </div>
            )}
          </div>
          <HistoryCard
            exchanges={otherExchanges}
            onOpen={openExchange}
            disabled={busy}
          />
        </main>

        {showSources && (
          <EvidencePanel
            sources={sources}
            selection={selectedSource}
            onSelect={setSelectedSource}
            busy={answering}
          />
        )}
      </div>
    </div>
  );
};

export default Home;
