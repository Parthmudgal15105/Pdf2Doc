import UploadCard from "@/components/UploadCard";

export default function Home() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-indigo-50 flex flex-col items-center justify-center p-6">
      <div className="w-full max-w-lg">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="flex items-center justify-center gap-2 mb-2">
            <svg
              className="w-8 h-8 text-indigo-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
              />
            </svg>
            <h1 className="text-3xl font-bold text-slate-800">NoteConvert</h1>
          </div>
          <p className="text-slate-500 text-sm">
            Convert academic PDFs to editable DOCX — free &amp; offline
          </p>
        </div>

        <UploadCard />

        <p className="text-center text-xs text-slate-400 mt-6">
          Files are processed locally on your machine and not stored permanently.
        </p>
      </div>
    </main>
  );
}
