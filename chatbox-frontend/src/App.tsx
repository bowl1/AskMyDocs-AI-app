import React, { useState, useEffect, useRef } from "react";
import {
  toneOptions,
  languageOptions,
  CustomSelect,
} from "./components/option";
import { Button } from "./components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "./components/ui/card";
import { Textarea } from "./components/ui/textarea";
import {
  streamAnswer,
  getSamplePdf,
  type StreamEvent,
  uploadPdf,
  deleteDocument,
  listDocuments,
  SessionExpiredError,
  type StoredDocument,
  type ConversationMessage,
  type Source,
} from "./api";
import UploadCard from "./components/UploadCard";
import ResponseSection from "./components/ResponseSection";
import HistoryCard from "./components/HistoryCard";

const Home = () => {
  const controller = useRef<AbortController | null>(null);
  const [status, setStatus] = useState("");
  const [uploadPercent, setUploadPercent] = useState<number | null>(null);
  const onEvent = (event: StreamEvent) => {
    if (event.kind === "claim") {
      setResponse((previous) =>
        previous ? `${previous}\n\n${event.data.text}` : event.data.text,
      );
      setSources((previous) => [
        ...previous,
        ...event.data.sources.filter(
          (source) => !previous.some((item) => item.id === source.id),
        ),
      ]);
    } else {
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
  const [response, setResponse] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  const [sources, setSources] = useState<Source[]>([]);
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadMsg, setUploadMsg] = useState<string>("");
  // 历史仅在当前浏览器恢复；匿名令牌由 API 模块独立保存。
  const [history, setHistory] = useState<ConversationMessage[]>(() => {
    try {
      const saved = JSON.parse(
        localStorage.getItem("askmydocs-history") || "[]",
      );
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
  });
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
  useEffect(() => {
    try {
      localStorage.setItem(
        "askmydocs-history",
        // 本地显示最多保留 50 条；发给后端时还会缩减为最近 12 条。
        JSON.stringify(history.slice(-50)),
      );
    } catch {
      /* Storage may be disabled or full; the current conversation still works. */
    }
  }, [history]);
  // 开启新对话只清空消息和答案，不删除该匿名会话上传的文档。
  const resetConversation = () => {
    setHistory([]);
    setResponse("");
    setSources([]);
    setErrorMessage("");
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
    controller.current = active;
    (summary ? setSummarizing : setLoading)(true);
    setErrorMessage("");
    setResponse("");
    setSources([]);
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
        onEvent,
        active.signal,
      );
      active.signal.throwIfAborted();
      setResponse(result.reply);
      setSources(result.sources || []);
      setStatus(
        summary
          ? `Summary complete: ${result.covered_chunks} document sections covered.`
          : "Answer complete.",
      );
      setHistory((previous) => [
        ...previous,
        { role: "user", content: summary ? "Summarize PDFs" : question },
        { role: "assistant", content: result.reply },
      ]);
    } catch (error: unknown) {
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

  const handleUpload = async (file = pdfFile) => {
    if (!file) {
      alert("Please choose one PDF first.");
      return;
    }
    setUploading(true);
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
      setPdfFile(file);
      await handleUpload(file);
    } catch (error) {
      reportError(error);
    } finally {
      setUploading(false);
    }
  };

  // 移除待上传文件与删除已入库文档是两个独立操作。
  const removeFile = () => setPdfFile(null);

  return (
    <div className="min-h-screen px-4 py-8 lg:px-10">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 lg:flex-row">
        <Card className="w-full border-blue-100/70 bg-white/90 shadow-xl shadow-blue-100/40 backdrop-blur lg:w-2/3">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-center gap-2">
              <span className="inline-flex h-11 w-11 items-center justify-center text-xl">
                ✨
              </span>
              <CardTitle className="heading-caveat text-center text-5xl font-black text-blue-700">
                AskMyDocs
              </CardTitle>
              <span className="ml-3 inline-flex h-8 items-center rounded-full bg-blue-50 px-3 text-xs font-semibold text-blue-700">
                PDF-powered
              </span>
            </div>
            <p className="mt-2 text-center text-sm text-blue-700">
              Have a conversation with your documents.
            </p>
          </CardHeader>
          <CardContent className="space-y-6">
            <UploadCard
              pdfFile={pdfFile}
              onFileChange={setPdfFile}
              onUpload={() => handleUpload()}
              progress={uploadPercent}
              uploading={busy}
              uploadMsg={uploadMsg}
              onRemove={removeFile}
            />

            <div className="flex flex-wrap gap-2">
              <Button variant="outline" disabled={busy} onClick={trySample}>
                Try sample PDF
              </Button>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() =>
                  setIntent(
                    "Under Article 12(3), when should a controller respond to a rights request?",
                  )
                }
              >
                Try a sample question
              </Button>
            </div>
            <div className="space-y-2 text-sm">
              <p>
                Question and summary scope:{" "}
                {selectedIds.length
                  ? "selected documents"
                  : "all documents in this session"}
              </p>
              <p className="text-slate-500">
                Private anonymous session · expires after 24 hours · 5 PDFs · 10
                MB / 100 pages per PDF · 30 operations. Summaries cover up to 80
                text chunks.
              </p>
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between gap-2 rounded border p-2"
                >
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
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
                    {doc.name} ({doc.chunks} chunks)
                  </label>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busy}
                    onClick={() => removeDocument(doc.id)}
                  >
                    Delete
                  </Button>
                </div>
              ))}
              {errorMessage && (
                <p role="alert" className="text-red-700">
                  {errorMessage}
                </p>
              )}
            </div>
            <Textarea
              aria-label="Question"
              disabled={busy}
              rows={5}
              placeholder="Ask a question about your PDF"
              value={intent}
              onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) =>
                setIntent(e.target.value)
              }
              className="border-blue-100/80 bg-white/90 shadow-inner shadow-blue-50"
            />

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <CustomSelect
                label="Choose Tone"
                options={toneOptions}
                value={
                  toneOptions.find((option) => option.value === style) || null
                }
                onChange={(option) => option && setStyle(option.value)}
                className="w-full sm:w-1/2 lg:w-56 h-10 text-sm"
              />

              <CustomSelect
                label="Language"
                options={languageOptions}
                value={
                  languageOptions.find((option) => option.value === language) ||
                  null
                }
                onChange={(option) => option && setLanguage(option.value)}
                className="w-full sm:w-1/2 lg:w-56 h-10 text-sm"
              />
            </div>

            <div className="flex flex-col gap-3 lg:flex-row">
              <Button
                onClick={handleSubmit}
                disabled={busy || !documents.length || !intent.trim()}
                variant="secondary"
                className="w-full"
                size="lg"
              >
                {loading ? "Answering..." : "Ask question"}
              </Button>
              <Button
                onClick={handleSummarize}
                disabled={busy || !documents.length}
                variant="outline"
                className="w-full"
                size="lg"
              >
                {summarizing
                  ? "Summarizing takes around 1 minute..."
                  : "Summarize PDF"}
              </Button>
            </div>

            {(loading || summarizing) && (
              <Button
                variant="outline"
                onClick={() => controller.current?.abort()}
              >
                Stop
              </Button>
            )}
            <p
              role="status"
              aria-live="polite"
              className="text-sm text-slate-600"
            >
              {status}
            </p>
            <ResponseSection
              response={response}
              copied={copied}
              onCopy={handleCopy}
              sources={sources}
            />
          </CardContent>
        </Card>

        <HistoryCard
          history={history}
          onReset={resetConversation}
          disabled={busy}
        />
      </div>
    </div>
  );
};

export default Home;
