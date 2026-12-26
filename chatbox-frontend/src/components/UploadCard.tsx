import React, { useRef, useState } from "react";
import { Upload } from "lucide-react";

type UploadCardProps = {
  progress: number | null;
  onUpload: (file: File) => void;
  disabled: boolean;
  uploadMsg: string;
};

const UploadCard = ({
  progress,
  onUpload,
  disabled,
  uploadMsg,
}: UploadCardProps) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [fileError, setFileError] = useState("");
  const [isDragOver, setIsDragOver] = useState(false);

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
    )
      onUpload(file);
    else setFileError("Choose a PDF file.");
  };

  const handleDrop = (event: React.DragEvent<HTMLElement>) => {
    event.preventDefault();
    setIsDragOver(false);
    handleFile(event.dataTransfer.files?.[0] || null);
  };

  return (
    <div>
      <button
        type="button"
        disabled={disabled}
        onClick={() => fileInputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
        className={`flex w-full items-center gap-3 rounded-xl border border-dashed px-4 py-3 text-left transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 disabled:opacity-60 ${
          isDragOver
            ? "border-blue-500 bg-blue-50"
            : "border-blue-300 bg-white/70 hover:bg-white"
        }`}
      >
        <Upload aria-hidden className="h-4 w-4 shrink-0 text-blue-600" />
        <span>
          <span className="block text-sm font-semibold text-slate-900">
            Upload a PDF
          </span>
          <span className="block text-[13px] text-slate-600">
            or drop it here, up to 10 MB
          </span>
        </span>
      </button>
      <input
        ref={fileInputRef}
        disabled={disabled}
        aria-label="PDF file"
        type="file"
        accept="application/pdf"
        onChange={(e) => {
          handleFile(e.target.files?.[0] || null);
          // Allow choosing the same file again after a failure.
          e.target.value = "";
        }}
        className="hidden"
      />
      {fileError && (
        <p role="alert" className="mt-2 text-[13px] text-red-700">
          {fileError}
        </p>
      )}
      {progress !== null ? (
        <div role="status" className="mt-2 text-[13px] text-slate-600">
          {progress < 100
            ? `Uploading: ${progress}%`
            : "Reading and indexing PDF… Scanned pages take longer."}
          {progress < 100 && (
            <progress
              aria-label="Upload progress"
              className="mt-1 block h-1.5 w-full accent-blue-600"
              value={progress}
              max={100}
            />
          )}
        </div>
      ) : (
        uploadMsg && (
          <p className="mt-2 break-words text-[13px] text-slate-600">
            {uploadMsg}
          </p>
        )
      )}
    </div>
  );
};

export default UploadCard;
