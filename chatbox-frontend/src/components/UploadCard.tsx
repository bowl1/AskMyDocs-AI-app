import React, { useRef, useState } from "react";
import { X } from "lucide-react";
import { Button } from "./ui/button";

type UploadCardProps = {
  progress: number | null;
  pdfFile: File | null;
  onFileChange: (file: File | null) => void;
  onUpload: () => void;
  disabled: boolean;
  uploadMsg: string;
  onRemove: () => void;
};

const UploadCard = ({
  progress,
  pdfFile,
  onFileChange,
  onUpload,
  disabled,
  uploadMsg,
  onRemove,
}: UploadCardProps) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [fileError, setFileError] = useState("");
  const [isDragOver, setIsDragOver] = useState(false);

  const triggerFileSelect = () => fileInputRef.current?.click();

  // 这里只做选择器级格式预检，真实文件签名与容量由 API 和后端继续校验。
  const handleFile = (file: File | null) => {
    if (!file || disabled) return;
    setFileError("");
    if (file.size > 10 * 1024 * 1024) {
      setFileError("Choose a PDF smaller than 10 MB.");
      return;
    }
    if (
      file.type === "application/pdf" ||
      file.name.toLowerCase().endsWith(".pdf")
    ) {
      onFileChange(file);
    } else {
      onFileChange(null);
      setFileError("Choose a PDF file.");
    }
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragOver(false);
    const file = event.dataTransfer.files?.[0] || null;
    handleFile(file);
  };

  return (
    <div
      className={`rounded-2xl border border-dashed p-4 shadow-inner transition ${
        isDragOver
          ? "border-blue-400 bg-blue-50"
          : "border-blue-200 bg-white/70"
      }`}
      onDragOver={(e) => {
        e.preventDefault();
        setIsDragOver(true);
      }}
      onDragLeave={(e) => {
        e.preventDefault();
        setIsDragOver(false);
      }}
      onDrop={handleDrop}
    >
      <p className="text-sm font-semibold text-slate-800">Drop a PDF here</p>
      <p className="mt-0.5 text-[13px] text-slate-600">
        Up to 10 MB and 100 pages
      </p>
      {pdfFile && (
        <div className="mt-3 flex items-center gap-2 rounded-lg bg-blue-50 py-1 pl-3 pr-1 text-[13px] font-semibold text-blue-800">
          <span title={pdfFile.name} className="min-w-0 flex-1 truncate">
            {pdfFile.name}
          </span>
          <button
            type="button"
            // 取消本地文件选择，不触发已入库文档删除。
            disabled={disabled}
            onClick={() => {
              onRemove();
              if (fileInputRef.current) fileInputRef.current.value = "";
            }}
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded hover:bg-blue-100 disabled:opacity-50"
            aria-label="Remove PDF"
          >
            <X aria-hidden className="h-4 w-4" />
          </button>
        </div>
      )}
      <input
        ref={fileInputRef}
        disabled={disabled}
        aria-label="PDF file"
        type="file"
        accept="application/pdf"
        onChange={(e) => {
          const file = e.target.files?.[0] || null;
          handleFile(file);
        }}
        className="hidden"
      />
      <div className="mt-4 flex flex-wrap gap-2">
        <Button
          onClick={triggerFileSelect}
          disabled={disabled}
          variant={pdfFile ? "outline" : "secondary"}
          size="sm"
        >
          Choose file
        </Button>
        {pdfFile && (
          <Button onClick={onUpload} disabled={disabled} size="sm">
            {progress !== null ? "Uploading & Indexing..." : "Upload & Index"}
          </Button>
        )}
      </div>
      {fileError && (
        <p role="alert" className="mt-3 text-sm font-semibold text-red-700">
          {fileError}
        </p>
      )}
      {progress !== null && (
        <div role="status" className="mt-3 text-[13px] text-slate-700">
          {progress < 100
            ? `Uploading: ${progress}%`
            : "Upload received. Reading and indexing PDF…"}
          {progress < 100 && (
            <progress
              aria-label="Upload progress"
              className="mt-2 block h-1.5 w-full accent-blue-600"
              value={progress}
              max={100}
            />
          )}
        </div>
      )}
      {uploadMsg && (
        <p className="mt-3 break-words text-[13px] text-slate-600">
          {uploadMsg}
        </p>
      )}
    </div>
  );
};

export default UploadCard;
