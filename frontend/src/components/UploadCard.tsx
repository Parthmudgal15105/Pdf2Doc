"use client";

import {
  ChangeEvent,
  DragEvent,
  useCallback,
  useRef,
  useState,
} from "react";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const MAX_BYTES = 50 * 1024 * 1024; // 50 MB

type Stage = "idle" | "selected" | "converting" | "success" | "error";

interface Result {
  pageCount: number;
  pagesWithText: number;
  scannedWarning: boolean;
  downloadUrl: string;
  fileName: string;
  headingsFound: number;
  bulletsConverted: number;
  charsFixed: number;
}

function fmtBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1_048_576) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1_048_576).toFixed(1)} MB`;
}

// ── Icons ────────────────────────────────────────────────────────────────────

function UploadIcon() {
  return (
    <svg className="w-6 h-6 text-indigo-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
        d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12" />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
        d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg className="w-8 h-8 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
    </svg>
  );
}

function XIcon() {
  return (
    <svg className="w-8 h-8 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
    </svg>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export default function UploadCard() {
  const [stage, setStage] = useState<Stage>("idle");
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const acceptFile = (f: File) => {
    if (!f.name.toLowerCase().endsWith(".pdf")) {
      setError("Only .pdf files are supported.");
      setStage("error");
      return;
    }
    if (f.size > MAX_BYTES) {
      setError(`File is too large (${fmtBytes(f.size)}). Limit is 50 MB.`);
      setStage("error");
      return;
    }
    setFile(f);
    setStage("selected");
    setError("");
  };

  const onDrop = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files[0];
    if (f) acceptFile(f);
  }, []);

  const onDragOver = useCallback((e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(true);
  }, []);

  const onDragLeave = useCallback((e: DragEvent<HTMLDivElement>) => {
    if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false);
  }, []);

  const onFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) acceptFile(f);
  };

  const convert = async () => {
    if (!file) return;
    setStage("converting");

    const form = new FormData();
    form.append("file", file);

    try {
      const res = await fetch(`${API_URL}/convert`, {
        method: "POST",
        body: form,
      });

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        throw new Error(body?.detail ?? `Server error (${res.status})`);
      }

      const pageCount = parseInt(res.headers.get("x-page-count") ?? "0", 10);
      const pagesWithText = parseInt(
        res.headers.get("x-pages-with-text") ?? "0",
        10
      );
      const scannedWarning    = res.headers.get("x-scanned-warning") === "true";
      const headingsFound     = parseInt(res.headers.get("x-headings-found")     ?? "0", 10);
      const bulletsConverted  = parseInt(res.headers.get("x-bullets-converted")  ?? "0", 10);
      const charsFixed        = parseInt(res.headers.get("x-chars-fixed")        ?? "0", 10);

      const blob = await res.blob();
      const downloadUrl = URL.createObjectURL(blob);
      const fileName = file.name.replace(/\.pdf$/i, ".docx");

      setResult({
        pageCount, pagesWithText, scannedWarning,
        downloadUrl, fileName,
        headingsFound, bulletsConverted, charsFixed,
      });
      setStage("success");
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "An unexpected error occurred."
      );
      setStage("error");
    }
  };

  const download = () => {
    if (!result) return;
    const a = document.createElement("a");
    a.href = result.downloadUrl;
    a.download = result.fileName;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const reset = () => {
    if (result?.downloadUrl) URL.revokeObjectURL(result.downloadUrl);
    setFile(null);
    setResult(null);
    setError("");
    setStage("idle");
    if (inputRef.current) inputRef.current.value = "";
  };

  // ── Converting ──────────────────────────────────────────────────────────────
  if (stage === "converting") {
    return (
      <div className="bg-white rounded-2xl shadow-lg p-10 flex flex-col items-center gap-4">
        <div className="w-12 h-12 border-4 border-indigo-600 border-t-transparent rounded-full animate-spin" />
        <p className="text-slate-700 font-medium">Converting your PDF…</p>
        <p className="text-slate-400 text-sm">This may take a few seconds.</p>
      </div>
    );
  }

  // ── Success ─────────────────────────────────────────────────────────────────
  if (stage === "success" && result) {
    return (
      <div className="bg-white rounded-2xl shadow-lg p-8 flex flex-col items-center gap-5 text-center">
        <div className="w-14 h-14 bg-emerald-100 rounded-full flex items-center justify-center">
          <CheckIcon />
        </div>

        <div>
          <h2 className="text-lg font-semibold text-slate-800">
            Conversion complete!
          </h2>
          <div className="flex flex-wrap justify-center gap-x-3 gap-y-1 text-sm text-slate-500 mt-1">
            <span>
              {result.pagesWithText} of {result.pageCount} page{result.pageCount !== 1 ? "s" : ""}
            </span>
            <span className="text-slate-300">·</span>
            <span>{result.headingsFound} heading{result.headingsFound !== 1 ? "s" : ""}</span>
            <span className="text-slate-300">·</span>
            <span>{result.bulletsConverted} bullet{result.bulletsConverted !== 1 ? "s" : ""}</span>
            {result.charsFixed > 0 && (
              <>
                <span className="text-slate-300">·</span>
                <span>{result.charsFixed} char{result.charsFixed !== 1 ? "s" : ""} fixed</span>
              </>
            )}
          </div>
        </div>

        {result.scannedWarning && (
          <div className="w-full bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-700 text-left">
            ⚠️ Some pages had very little extractable text. This may be a
            scanned PDF — OCR is not supported yet.
          </div>
        )}

        <button
          onClick={download}
          className="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-3 px-6 rounded-xl transition-colors flex items-center justify-center gap-2"
        >
          <DownloadIcon />
          Download {result.fileName}
        </button>

        <button
          onClick={reset}
          className="text-sm text-indigo-600 hover:text-indigo-800 underline"
        >
          Convert another file
        </button>
      </div>
    );
  }

  // ── Error ───────────────────────────────────────────────────────────────────
  if (stage === "error") {
    return (
      <div className="bg-white rounded-2xl shadow-lg p-8 flex flex-col items-center gap-5 text-center">
        <div className="w-14 h-14 bg-red-100 rounded-full flex items-center justify-center">
          <XIcon />
        </div>
        <div>
          <h2 className="text-lg font-semibold text-slate-800">
            Something went wrong
          </h2>
          <p className="text-slate-500 text-sm mt-1 break-words max-w-xs">
            {error}
          </p>
        </div>
        <button
          onClick={reset}
          className="w-full bg-red-500 hover:bg-red-600 text-white font-semibold py-3 px-6 rounded-xl transition-colors"
        >
          Try Again
        </button>
      </div>
    );
  }

  // ── Idle / Selected ─────────────────────────────────────────────────────────
  return (
    <div className="bg-white rounded-2xl shadow-lg p-6 flex flex-col gap-4">
      {/* Drop zone */}
      <div
        role="button"
        tabIndex={0}
        aria-label="Upload PDF"
        className={`border-2 border-dashed rounded-xl p-8 flex flex-col items-center gap-3 cursor-pointer transition-colors select-none outline-none
          focus-visible:ring-2 focus-visible:ring-indigo-500
          ${
            dragging
              ? "border-indigo-500 bg-indigo-50"
              : "border-slate-200 hover:border-indigo-300 hover:bg-slate-50"
          }`}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
      >
        <div className="w-12 h-12 bg-indigo-100 rounded-full flex items-center justify-center">
          <UploadIcon />
        </div>

        {file ? (
          <div className="text-center">
            <p className="font-medium text-slate-700 break-all">{file.name}</p>
            <p className="text-sm text-slate-400 mt-0.5">{fmtBytes(file.size)}</p>
          </div>
        ) : (
          <div className="text-center">
            <p className="font-medium text-slate-700">
              Drag &amp; drop your PDF here
            </p>
            <p className="text-sm text-slate-400">or click to browse</p>
          </div>
        )}

        <p className="text-xs text-slate-400">PDF only · max 50 MB</p>

        <input
          ref={inputRef}
          type="file"
          accept=".pdf"
          className="hidden"
          onChange={onFileChange}
        />
      </div>

      {/* Actions */}
      {file && (
        <>
          <button
            onClick={convert}
            className="w-full bg-indigo-600 hover:bg-indigo-700 active:bg-indigo-800 text-white font-semibold py-3 px-6 rounded-xl transition-colors"
          >
            Convert to DOCX
          </button>
          <button
            onClick={reset}
            className="text-sm text-center text-slate-400 hover:text-slate-600 transition-colors"
          >
            Clear selection
          </button>
        </>
      )}
    </div>
  );
}
