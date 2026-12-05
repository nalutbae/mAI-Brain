"use client";

import { useState, useEffect, useRef, useCallback, useMemo } from "react";
import {
  Document,
  getDocuments,
  uploadMultipleDocumentsAsync,
  deleteDocument,
  uploadUrl,
  reindexAllDocuments,
  reindexDocument,
  getDocumentDetail,
  streamTaskProgress,
  UploadAsyncResult,
} from "../../lib/api";
import { AdminGuard } from "../../components/AuthGuard";

// ── 브랜드 컬러 상수 ──────────────────────────────────────────────────
const BRAND = {
  warmNavy: "#2C3E6B",
  accentGold: "#C9A84C",
  lanternCream: "#FFF8E7",
  lotusGold: "#D4A843",
  successGreen: "#34C759",
  errorRed: "#FF3B30",
  coolGray: "#F2F2F7",
};

// ── 종교 아이콘 자동 추론 ────────────────────────────────────────────────
function inferReligionIcon(filename: string): string {
  const lower = filename.toLowerCase();
  // 불교 키워드
  if (/법문|법화|경전|불교|스님|법사|선사|법회|사찰|절|법당|육조|심경|금강|반야|화엄|승가/.test(lower) || lower.endsWith(".hwp")) {
    return "🪷";
  }
  // 기독교 키워드
  if (/설교|목사|기독|교회|성경|예배|찬양|기도|복음|십자|은혜|믿음/.test(lower)) {
    return "✝️";
  }
  // 기본: 문서 아이콘
  return "📄";
}

// ── 상태 뱃지 컴포넌트 (친화적 라벨) ─────────────────────────────────────────
function StatusBadge({ status }: { status: Document["status"] }) {
  const config: Record<string, { label: string; bg: string; text: string; border: string }> = {
    pending: {
      label: "대기",
      bg: "bg-yellow-100 dark:bg-yellow-900/30",
      text: "text-yellow-800 dark:text-yellow-200",
      border: "border border-yellow-300 dark:border-yellow-700",
    },
    indexing: {
      label: "법문 분석 중...",
      bg: "bg-blue-100 dark:bg-blue-900/30",
      text: "text-blue-800 dark:text-blue-200",
      border: "border border-blue-300 dark:border-blue-700",
    },
    completed: {
      label: "법문 분석 완료 ✓",
      bg: `bg-green-100 dark:bg-green-900/30`,
      text: "text-green-800 dark:text-green-200",
      border: "border border-green-300 dark:border-green-700",
    },
    failed: {
      label: "오류가 발생했습니다",
      bg: "bg-red-100 dark:bg-red-900/30",
      text: "text-red-800 dark:text-red-200",
      border: "border border-red-300 dark:border-red-700",
    },
  };
  const c = config[status] || { label: status, bg: "bg-gray-100", text: "text-gray-800", border: "" };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${c.bg} ${c.text} ${c.border}`}>
      {status === "indexing" && (
        <svg className="animate-spin -ml-0.5 mr-1 h-3 w-3" viewBox="0 0 24 24" fill="none">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
        </svg>
      )}
      {c.label}
    </span>
  );
}

// ── 드래그 & 드롭 업로드 영역 (브랜드 스타일) ──────────────────────────────────────
function UploadZone({
  files,
  onFilesChange,
  uploading,
  onUpload,
  urlInput,
  onUrlInputChange,
  onUrlUpload,
  urlUploading,
}: {
  files: File[];
  onFilesChange: (files: File[]) => void;
  uploading: boolean;
  onUpload: () => void;
  urlInput: string;
  onUrlInputChange: (value: string) => void;
  onUrlUpload: () => void;
  urlUploading: boolean;
}) {
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const dragCounter = useRef(0);

  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounter.current += 1;
    if (e.dataTransfer.items && e.dataTransfer.items.length > 0) {
      setDragging(true);
    }
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCounter.current -= 1;
    if (dragCounter.current === 0) {
      setDragging(false);
    }
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      e.stopPropagation();
      setDragging(false);
      dragCounter.current = 0;
      if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        const validFiles = Array.from(e.dataTransfer.files).filter((f) => {
          const ext = f.name.split(".").pop()?.toLowerCase();
          return ext && ["pdf", "epub", "txt", "md", "markdown", "docx", "doc", "hwp", "xlsx", "xls", "csv"].includes(ext);
        });
        onFilesChange(validFiles);
      }
    },
    [onFilesChange]
  );

  const handleFileSelect = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      if (e.target.files && e.target.files.length > 0) {
        onFilesChange(Array.from(e.target.files));
      }
    },
    [onFilesChange]
  );

  const removeFile = useCallback(
    (index: number) => {
      onFilesChange(files.filter((_, i) => i !== index));
    },
    [files, onFilesChange]
  );

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="mb-6">
      <div
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all duration-200
          ${dragging
            ? "border-[var(--brand-lotus)] bg-[var(--brand-cream)] shadow-lg shadow-amber-100"
            : "border-gray-300 dark:border-gray-600 hover:border-[var(--brand-accent)] hover:bg-[var(--brand-cream)]/30"}
          ${files.length > 0 ? "pb-4" : ""}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.epub,.txt,.md,.markdown,.docx,.doc,.hwp,.xlsx,.xls,.csv"
          onChange={handleFileSelect}
          className="hidden"
        />
        <svg
          className="mx-auto h-12 w-12"
          style={{ color: dragging ? BRAND.lotusGold : "#9CA3AF" }}
          stroke="currentColor"
          fill="none"
          viewBox="0 0 48 48"
        >
          <path
            d="M28 8H12a4 4 0 00-4 4v20m32-12v8m0 0v8a4 4 0 01-4 4H12a4 4 0 01-4-4v-4m32-4l-3.172-3.172a4 4 0 00-5.656 0L28 28M8 32l9.172-9.172a4 4 0 015.656 0L28 28m0 0l4 4m4-24h8m-4-4v8m-12 4h.02"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        <p className="mt-2 text-sm text-gray-600 dark:text-gray-400">
          <span className="font-medium" style={{ color: BRAND.warmNavy }}>
            클릭하여 파일 선택
          </span>{" "}
          또는 여기로 파일을 드래그하세요
        </p>
        <p className="text-xs text-gray-500 mt-1">
          PDF, EPUB, TXT, DOCX, DOC, HWP, XLSX, XLS, CSV, MD 파일 지원
        </p>
      </div>

      {/* ── URL 웹페이지 인덱싱 ──────────────────────────────── */}
      <div className="mt-4 p-4 border rounded-lg" style={{ borderColor: "#E5D9C3", backgroundColor: BRAND.lanternCream }}>
        <div className="flex items-center gap-2 mb-2">
          <span className="text-lg">🌐</span>
          <h3 className="text-sm font-medium text-gray-700 dark:text-gray-300">URL 웹페이지 분석</h3>
        </div>
        <div className="flex gap-2">
          <input
            type="url"
            placeholder="https://example.com/article"
            value={urlInput}
            onChange={(e) => onUrlInputChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && urlInput.trim()) onUrlUpload();
            }}
            className="flex-1 px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 text-sm focus:ring-2 focus:border-[var(--brand-accent)]"
            style={{ "--tw-ring-color": BRAND.accentGold } as React.CSSProperties}
          />
          <button
            onClick={onUrlUpload}
            disabled={!urlInput.trim() || urlUploading}
            className="px-4 py-2 text-white text-sm rounded-lg hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap transition-colors"
            style={{ backgroundColor: BRAND.warmNavy }}
          >
            {urlUploading ? "법문 분석 중..." : "법문 분석"}
          </button>
        </div>
        <p className="text-xs text-gray-500 mt-1">
          웹페이지 본문을 자동 추출하여 분석합니다 (readability 기반)
        </p>
      </div>

      {/* 선택된 파일 목록 */}
      {files.length > 0 && (
        <div className="mt-3 space-y-2">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-gray-700 dark:text-gray-300">
              {files.length}개 파일 선택됨
            </p>
            <div className="flex gap-2">
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onFilesChange([]);
                }}
                className="text-sm text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
              >
                모두 취소
              </button>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onUpload();
                }}
                disabled={uploading}
                className="px-4 py-1.5 text-white text-sm rounded-lg hover:opacity-90 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors"
                style={{ backgroundColor: uploading ? "#9CA3AF" : BRAND.warmNavy }}
              >
                {uploading ? "법문·설교 올리는 중..." : "법문·설교 올리기"}
              </button>
            </div>
          </div>
          {files.map((file, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between bg-gray-50 dark:bg-gray-800 rounded-lg px-3 py-2 text-sm"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-base">{inferReligionIcon(file.name)}</span>
                <span className="truncate dark:text-gray-200">{file.name}</span>
                <span className="text-gray-400 shrink-0">{formatFileSize(file.size)}</span>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  removeFile(idx);
                }}
                className="text-gray-400 hover:text-red-500 ml-2 shrink-0"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── 문서 카드 뷰 ────────────────────────────────────────────────────────
function DocumentCardView({
  documents,
  onDelete,
  onReindex,
  onViewDetail,
  reindexingIds,
}: {
  documents: Document[];
  onDelete: (id: string) => void;
  onReindex: (id: string) => void;
  onViewDetail: (id: string) => void;
  reindexingIds: Set<string>;
}) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
      {documents.length === 0 ? (
        <div className="col-span-full py-12 text-center text-gray-500 dark:text-gray-400">
          업로드된 법문이 없습니다.
        </div>
      ) : (
        documents.map((doc) => (
          <div
            key={doc.document_id}
            className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 hover:shadow-md transition-shadow"
          >
            <div className="flex items-start gap-3">
              <span className="text-2xl mt-0.5">{inferReligionIcon(doc.filename)}</span>
              <div className="flex-1 min-w-0">
                <button
                  onClick={() => onViewDetail(doc.document_id)}
                  className="text-sm font-medium text-gray-900 dark:text-gray-200 hover:underline text-left truncate block w-full"
                  title="상세 보기"
                >
                  {doc.filename}
                </button>
                <div className="mt-1">
                  <StatusBadge status={doc.status} />
                </div>
                <div className="flex items-center gap-3 mt-2 text-xs text-gray-500 dark:text-gray-400">
                  <span>청크 {doc.total_chunks ?? "-"}</span>
                  <span>
                    {doc.created_at
                      ? new Date(doc.created_at).toLocaleDateString("ko-KR", {
                          month: "short",
                          day: "numeric",
                          hour: "2-digit",
                          minute: "2-digit",
                        })
                      : "-"}
                  </span>
                </div>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 mt-3 pt-2 border-t border-gray-100 dark:border-gray-800">
              <button
                onClick={() => onReindex(doc.document_id)}
                disabled={reindexingIds.has(doc.document_id)}
                className="text-xs font-medium px-2 py-1 rounded hover:opacity-80 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                style={{ color: BRAND.accentGold }}
              >
                {reindexingIds.has(doc.document_id) ? "재분석 중..." : "재분석"}
              </button>
              <button
                onClick={() => onDelete(doc.document_id)}
                className="text-xs font-medium px-2 py-1 rounded hover:opacity-80"
                style={{ color: BRAND.errorRed }}
              >
                삭제
              </button>
            </div>
          </div>
        ))
      )}
    </div>
  );
}

// ── 문서 목록 테이블 (친화적 라벨) ────────────────────────────────────────────────
function DocumentTable({
  documents,
  onDelete,
  onReindex,
  onViewDetail,
  reindexingIds,
}: {
  documents: Document[];
  onDelete: (id: string) => void;
  onReindex: (id: string) => void;
  onViewDetail: (id: string) => void;
  reindexingIds: Set<string>;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
        <thead className="bg-gray-50 dark:bg-gray-800">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
              파일명
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
              상태
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
              청크
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
              업로드 시간
            </th>
            <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
              관리
            </th>
          </tr>
        </thead>
        <tbody className="bg-white dark:bg-gray-900 divide-y divide-gray-200 dark:divide-gray-800">
          {documents.length === 0 ? (
            <tr>
              <td colSpan={5} className="px-4 py-12 text-center text-gray-500 dark:text-gray-400">
                업로드된 법문이 없습니다.
              </td>
            </tr>
          ) : (
            documents.map((doc) => (
              <tr key={doc.document_id} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                <td className="px-4 py-3 text-sm font-medium text-gray-900 dark:text-gray-200 max-w-[300px]">
                  <div className="flex items-center gap-2">
                    <span>{inferReligionIcon(doc.filename)}</span>
                    <button
                      onClick={() => onViewDetail(doc.document_id)}
                      className="hover:underline text-left truncate"
                      style={{ color: BRAND.warmNavy }}
                      title="상세 보기"
                    >
                      {doc.filename}
                    </button>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={doc.status} />
                </td>
                <td className="px-4 py-3 text-sm text-gray-500 dark:text-gray-400">
                  {doc.total_chunks ?? "-"}
                </td>
                <td className="px-4 py-3 text-sm text-gray-500 dark:text-gray-400">
                  {doc.created_at
                    ? new Date(doc.created_at).toLocaleString("ko-KR", {
                        year: "numeric",
                        month: "2-digit",
                        day: "2-digit",
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : "-"}
                </td>
                <td className="px-4 py-3 text-right">
                  <div className="flex items-center justify-end gap-2">
                    <button
                      onClick={() => onReindex(doc.document_id)}
                      disabled={reindexingIds.has(doc.document_id)}
                      className="text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                      style={{ color: BRAND.accentGold }}
                    >
                      {reindexingIds.has(doc.document_id) ? "재분석 중..." : "재분석"}
                    </button>
                    <button
                      onClick={() => onDelete(doc.document_id)}
                      className="text-sm font-medium transition-colors"
                      style={{ color: BRAND.errorRed }}
                    >
                      삭제
                    </button>
                  </div>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

// ── 관리자 페이지 메인 ────────────────────────────────────────────────────
export default function AdminPage() {
  return (
    <AdminGuard>
      <AdminContent />
    </AdminGuard>
  );
}

function AdminContent() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [urlInput, setUrlInput] = useState("");
  const [urlUploading, setUrlUploading] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [reindexingAll, setReindexingAll] = useState(false);
  const [reindexingIds, setReindexingIds] = useState<Set<string>>(new Set());
  const [detailModal, setDetailModal] = useState<{ open: boolean; loading: boolean; data: Record<string, unknown> | null; error: string | null }>({
    open: false,
    loading: false,
    data: null,
    error: null,
  });

  // ── 뷰 모드 & 검색/필터 ──────────────────────────────────────────────
  const [viewMode, setViewMode] = useState<"card" | "table">("card");
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");

  // 비동기 업로드 진행률 상태: task_id → { progress, message, filename }
  const [uploadProgress, setUploadProgress] = useState<Record<string, { progress: number; message?: string; filename: string }>>({});
  const abortControllersRef = useRef<Record<string, AbortController>>({});

  // 문서 목록 불러오기
  const loadDocuments = useCallback(async () => {
    try {
      const docs = await getDocuments();
      setDocuments(docs);
      setError(null);
    } catch {
      setError("문서 목록을 불러오는데 실패했습니다.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  // 초기 로드 + 3초마다 폴링 (인덱싱 상태 갱신)
  useEffect(() => {
    loadDocuments();
    const interval = setInterval(loadDocuments, 3000);
    return () => clearInterval(interval);
  }, [loadDocuments]);

  // 업로드 실행 (비동기 태스크 + SSE 진행률)
  const handleUpload = async () => {
    if (files.length === 0) return;
    setUploading(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const results = await uploadMultipleDocumentsAsync(files);
      const failed = results.filter((r: UploadAsyncResult) => !r.task_id);
      const succeeded = results.filter((r: UploadAsyncResult) => r.task_id);

      if (succeeded.length > 0) {
        setSuccessMsg(`${succeeded.length}개 파일 법문 분석 시작 — 진행 중...`);
      }
      if (failed.length > 0) {
        setError(
          `${failed.length}개 파일 업로드 실패: ${failed.map((f: UploadAsyncResult) => f.filename).join(", ")}`
        );
      }
      setFiles([]);

      // 각 태스크에 대해 SSE 스트리밍으로 진행률 모니터링
      for (const result of succeeded) {
        if (!result.task_id) continue;

        // 진행률 상태 초기화
        setUploadProgress((prev) => ({
          ...prev,
          [result.task_id]: { progress: 0, filename: result.filename, message: "대기 중..." },
        }));

        // SSE 스트리밍 시작 (비동기)
        streamTaskProgress(result.task_id, {
          onProgress: (progress, message) => {
            setUploadProgress((prev) => ({
              ...prev,
              [result.task_id]: {
                ...prev[result.task_id],
                progress,
                message: message || `법문 분석 중... ${progress}%`,
              },
            }));
          },
          onCompleted: () => {
            setUploadProgress((prev) => ({
              ...prev,
              [result.task_id]: {
                ...prev[result.task_id],
                progress: 100,
                message: "법문 분석 완료 ✓",
              },
            }));
            // 2초 후 진행률 상태 제거
            setTimeout(() => {
              setUploadProgress((prev) => {
                const next = { ...prev };
                delete next[result.task_id];
                return next;
              });
              loadDocuments();
            }, 2000);
          },
          onFailed: (errMsg) => {
            setUploadProgress((prev) => ({
              ...prev,
              [result.task_id]: {
                ...prev[result.task_id],
                progress: prev[result.task_id]?.progress || 0,
                message: `오류가 발생했습니다: ${errMsg}`,
              },
            }));
            setTimeout(() => {
              setUploadProgress((prev) => {
                const next = { ...prev };
                delete next[result.task_id];
                return next;
              });
            }, 5000);
          },
          onDone: () => {
            // SSE 연결 종료 — 완료 처리는 onCompleted에서 이미 함
          },
          onError: (errMsg) => {
            console.error(`SSE 오류 (${result.filename}):`, errMsg);
            // SSE 실패 시 폴링으로 대체
            const pollInterval = setInterval(async () => {
              try {
                const { getTaskStatus } = await import("../../lib/api");
                const status = await getTaskStatus(result.task_id);
                if (status.status === "completed") {
                  setUploadProgress((prev) => ({
                    ...prev,
                    [result.task_id]: {
                      ...prev[result.task_id],
                      progress: 100,
                      message: "법문 분석 완료 ✓",
                    },
                  }));
                  clearInterval(pollInterval);
                  setTimeout(() => {
                    setUploadProgress((prev) => {
                      const next = { ...prev };
                      delete next[result.task_id];
                      return next;
                    });
                    loadDocuments();
                  }, 2000);
                } else if (status.status === "failed") {
                  setUploadProgress((prev) => ({
                    ...prev,
                    [result.task_id]: {
                      ...prev[result.task_id],
                      message: `오류가 발생했습니다: ${status.error || "알 수 없는 오류"}`,
                    },
                  }));
                  clearInterval(pollInterval);
                  setTimeout(() => {
                    setUploadProgress((prev) => {
                      const next = { ...prev };
                      delete next[result.task_id];
                      return next;
                    });
                  }, 5000);
                } else {
                  setUploadProgress((prev) => ({
                    ...prev,
                    [result.task_id]: {
                      ...prev[result.task_id],
                      progress: status.progress,
                      message: `법문 분석 중... ${status.progress}%`,
                    },
                  }));
                }
              } catch {
                clearInterval(pollInterval);
              }
            }, 3000);
          },
        });
      }
    } catch (e) {
      setError("파일 업로드 중 오류가 발생했습니다.");
    } finally {
      setUploading(false);
    }
  };

  // URL 웹페이지 업로드
  const handleUrlUpload = async () => {
    if (!urlInput.trim()) return;
    setUrlUploading(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await uploadUrl(urlInput.trim());
      setSuccessMsg("URL 웹페이지 분석이 시작되었습니다.");
      setUrlInput("");
      loadDocuments();
    } catch (e: any) {
      setError(e.message || "URL 분석 중 오류가 발생했습니다.");
    } finally {
      setUrlUploading(false);
    }
  };

  // 문서 삭제
  const handleDelete = async (id: string) => {
    if (!confirm("정말 삭제하시겠습니까?")) return;
    try {
      await deleteDocument(id);
      setSuccessMsg("문서가 삭제되었습니다.");
      loadDocuments();
    } catch {
      setError("문서 삭제에 실패했습니다.");
    }
  };

  // 전체 재인덱스
  const handleReindexAll = async () => {
    if (!confirm("모든 법문을 재분석하시겠습니까? 시간이 걸릴 수 있습니다.")) return;
    setReindexingAll(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const result = await reindexAllDocuments();
      setSuccessMsg(`전체 재분석 완료: ${result.reindexed}건 성공, ${result.failed}건 실패`);
      loadDocuments();
    } catch {
      setError("전체 재분석에 실패했습니다.");
    } finally {
      setReindexingAll(false);
    }
  };

  // 개별 재인덱스
  const handleReindex = async (id: string) => {
    setReindexingIds((prev) => new Set(prev).add(id));
    setError(null);
    try {
      await reindexDocument(id);
      setSuccessMsg("재분석이 시작되었습니다.");
      loadDocuments();
    } catch {
      setError("재분석에 실패했습니다.");
    } finally {
      setReindexingIds((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  // 문서 상세 보기
  const handleViewDetail = async (id: string) => {
    setDetailModal({ open: true, loading: true, data: null, error: null });
    try {
      const data = await getDocumentDetail(id);
      setDetailModal({ open: true, loading: false, data, error: null });
    } catch {
      setDetailModal({ open: true, loading: false, data: null, error: "문서 상세 정보를 불러오는데 실패했습니다." });
    }
  };

  // 통계
  const stats = {
    total: documents.length,
    completed: documents.filter((d) => d.status === "completed").length,
    indexing: documents.filter((d) => d.status === "indexing").length,
    failed: documents.filter((d) => d.status === "failed").length,
    totalChunks: documents.reduce((sum, d) => sum + (d.total_chunks || 0), 0),
  };

  // ── 검색/필터 적용 ──────────────────────────────────────────────────
  const filteredDocuments = useMemo(() => {
    let docs = documents;
    if (statusFilter !== "all") {
      docs = docs.filter((d) => d.status === statusFilter);
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      docs = docs.filter((d) => d.filename.toLowerCase().includes(q));
    }
    return docs;
  }, [documents, statusFilter, searchQuery]);

  return (
    <div className="flex-1 flex flex-col h-full">
      {/* CSS 커스텀 프로퍼티 (브랜드 컬러) */}
      <style>{`
        :root {
          --brand-navy: ${BRAND.warmNavy};
          --brand-accent: ${BRAND.accentGold};
          --brand-cream: ${BRAND.lanternCream};
          --brand-lotus: ${BRAND.lotusGold};
          --brand-success: ${BRAND.successGreen};
          --brand-error: ${BRAND.errorRed};
        }
      `}</style>

      {/* 헤더 */}
      <header
        className="border-b px-6 py-4"
        style={{ backgroundColor: BRAND.warmNavy, borderColor: "rgba(255,255,255,0.15)" }}
      >
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          🪷 법문·설교 파일 올리기
        </h1>
        <p className="text-sm mt-1" style={{ color: "rgba(255,255,255,0.75)" }}>
          법문과 설교 자료를 올리시면, AI가 분석하여 정리해 드립니다
        </p>
      </header>

      {/* 메인 컨텐츠 */}
      <div className="flex-1 overflow-y-auto p-6" style={{ backgroundColor: BRAND.coolGray }}>
        {/* 알림 메시지 */}
        {error && (
          <div
            className="mb-4 p-3 rounded-lg text-sm"
            style={{ backgroundColor: "#FEE2E2", color: BRAND.errorRed, border: "1px solid #FECACA" }}
          >
            {error}
          </div>
        )}
        {successMsg && (
          <div
            className="mb-4 p-3 rounded-lg text-sm"
            style={{ backgroundColor: "#DCFCE7", color: "#166534", border: "1px solid #BBF7D0" }}
          >
            {successMsg}
          </div>
        )}

        {/* 업로드 진행률 표시 */}
        {Object.keys(uploadProgress).length > 0 && (
          <div className="mb-4 space-y-2">
            {Object.entries(uploadProgress).map(([taskId, prog]) => (
              <div
                key={taskId}
                className="p-3 border rounded-lg"
                style={{
                  backgroundColor: BRAND.lanternCream,
                  borderColor: "#E5D9C3",
                }}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-medium text-gray-900 dark:text-gray-100 truncate mr-2">
                    <span className="mr-1">{inferReligionIcon(prog.filename)}</span>
                    {prog.filename}
                  </span>
                  <span
                    className="text-xs font-medium"
                    style={{
                      color: prog.progress >= 100
                        ? BRAND.successGreen
                        : prog.message?.startsWith("오류")
                          ? BRAND.errorRed
                          : BRAND.warmNavy,
                    }}
                  >
                    {prog.message}
                  </span>
                </div>
                <div className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2">
                  <div
                    className="h-2 rounded-full transition-all duration-300"
                    style={{
                      width: `${prog.progress}%`,
                      backgroundColor: prog.progress >= 100
                        ? BRAND.successGreen
                        : prog.message?.startsWith("오류")
                          ? BRAND.errorRed
                          : BRAND.accentGold,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        )}

        {/* 업로드 영역 */}
        <section className="mb-8 bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-6">
          <h2 className="text-lg font-semibold text-gray-900 dark:text-white mb-4">
            법문·설교 파일 올리기
          </h2>
          <UploadZone
            files={files}
            onFilesChange={setFiles}
            uploading={uploading}
            onUpload={handleUpload}
            urlInput={urlInput}
            onUrlInputChange={setUrlInput}
            onUrlUpload={handleUrlUpload}
            urlUploading={urlUploading}
          />
        </section>

        {/* 통계 */}
        <section className="mb-8">
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-center">
              <p className="text-2xl font-bold" style={{ color: BRAND.warmNavy }}>{stats.total}</p>
              <p className="text-xs text-gray-500 mt-1">법문 모두</p>
            </div>
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-center">
              <p className="text-2xl font-bold" style={{ color: BRAND.successGreen }}>{stats.completed}</p>
              <p className="text-xs text-gray-500 mt-1">분석 완료</p>
            </div>
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-center">
              <p className="text-2xl font-bold" style={{ color: BRAND.warmNavy }}>{stats.indexing}</p>
              <p className="text-xs text-gray-500 mt-1">분석 중</p>
            </div>
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-center">
              <p className="text-2xl font-bold" style={{ color: BRAND.errorRed }}>{stats.failed}</p>
              <p className="text-xs text-gray-500 mt-1">오류</p>
            </div>
            <div className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-center">
              <p className="text-2xl font-bold" style={{ color: BRAND.warmNavy }}>{stats.totalChunks}</p>
              <p className="text-xs text-gray-500 mt-1">전체 청크</p>
            </div>
          </div>
        </section>

        {/* 문서 목록 */}
        <section className="bg-white dark:bg-gray-900 rounded-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
          <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700">
            {/* 헤더 행: 제목 + 뷰 토글 + 액션 */}
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-lg font-semibold text-gray-900 dark:text-white">
                법문 목록
              </h2>
              <div className="flex items-center gap-3">
                {/* 카드/테이블 토글 */}
                <div className="flex items-center border border-gray-200 dark:border-gray-600 rounded-lg overflow-hidden">
                  <button
                    onClick={() => setViewMode("card")}
                    className={`px-3 py-1 text-xs font-medium transition-colors ${
                      viewMode === "card"
                        ? "text-white"
                        : "text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"
                    }`}
                    style={viewMode === "card" ? { backgroundColor: BRAND.warmNavy } : undefined}
                  >
                    ▦ 카드
                  </button>
                  <button
                    onClick={() => setViewMode("table")}
                    className={`px-3 py-1 text-xs font-medium transition-colors ${
                      viewMode === "table"
                        ? "text-white"
                        : "text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800"
                    }`}
                    style={viewMode === "table" ? { backgroundColor: BRAND.warmNavy } : undefined}
                  >
                    ☰ 표
                  </button>
                </div>
                <button
                  onClick={handleReindexAll}
                  disabled={reindexingAll || documents.length === 0}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-lg disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                  style={{
                    backgroundColor: BRAND.lanternCream,
                    color: BRAND.accentGold,
                    border: `1px solid ${BRAND.accentGold}`,
                  }}
                >
                  {reindexingAll ? (
                    <>
                      <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                      </svg>
                      전체 재분석 중...
                    </>
                  ) : (
                    "전체 재분석"
                  )}
                </button>
                <button
                  onClick={loadDocuments}
                  className="text-sm hover:opacity-80 transition-colors"
                  style={{ color: BRAND.warmNavy }}
                >
                  ↻ 새로고침
                </button>
              </div>
            </div>

            {/* 검색바 + 상태 필터 */}
            <div className="flex flex-col sm:flex-row gap-2">
              <div className="relative flex-1">
                <svg
                  className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400"
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                <input
                  type="text"
                  placeholder="법문 검색..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-gray-100 focus:ring-2 focus:border-transparent"
                  style={{ "--tw-ring-color": BRAND.accentGold } as React.CSSProperties}
                />
              </div>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-gray-100"
              >
                <option value="all">모든 상태</option>
                <option value="pending">대기</option>
                <option value="indexing">법문 분석 중</option>
                <option value="completed">분석 완료</option>
                <option value="failed">오류</option>
              </select>
            </div>
          </div>

          {isLoading ? (
            <div className="p-12 text-center text-gray-500">
              <svg className="animate-spin h-8 w-8 mx-auto mb-2" style={{ color: BRAND.warmNavy }} viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              불러오는 중...
            </div>
          ) : viewMode === "card" ? (
            <div className="p-4">
              <DocumentCardView
                documents={filteredDocuments}
                onDelete={handleDelete}
                onReindex={handleReindex}
                onViewDetail={handleViewDetail}
                reindexingIds={reindexingIds}
              />
            </div>
          ) : (
            <DocumentTable
              documents={filteredDocuments}
              onDelete={handleDelete}
              onReindex={handleReindex}
              onViewDetail={handleViewDetail}
              reindexingIds={reindexingIds}
            />
          )}
        </section>

        {/* 문서 상세 모달 */}
        {detailModal.open && (
          <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
            onClick={() => setDetailModal((prev) => ({ ...prev, open: false }))}
          >
            <div
              className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl max-w-lg w-full mx-4 max-h-[80vh] overflow-y-auto"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
                <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
                  문서 상세 정보
                </h3>
                <button
                  onClick={() => setDetailModal((prev) => ({ ...prev, open: false }))}
                  className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
                >
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
              <div className="px-6 py-4">
                {detailModal.loading ? (
                  <div className="text-center py-8 text-gray-500 dark:text-gray-400">
                    <svg className="animate-spin h-8 w-8 mx-auto mb-2" style={{ color: BRAND.warmNavy }} viewBox="0 0 24 24" fill="none">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                    </svg>
                    불러오는 중...
                  </div>
                ) : detailModal.error ? (
                  <div className="text-center py-8" style={{ color: BRAND.errorRed }}>
                    {detailModal.error}
                  </div>
                ) : detailModal.data ? (
                  <dl className="space-y-3">
                    {Object.entries(detailModal.data).map(([key, value]) => (
                      <div key={key} className="flex flex-col sm:flex-row sm:items-start gap-1">
                        <dt className="text-sm font-medium text-gray-500 dark:text-gray-400 sm:w-36 shrink-0">
                          {key === "document_id" ? "문서 ID" :
                           key === "filename" ? "파일명" :
                           key === "status" ? "상태" :
                           key === "total_chunks" ? "전체 청크" :
                           key === "created_at" ? "생성 시간" :
                           key === "updated_at" ? "수정 시간" :
                           key === "file_size" ? "파일 크기" :
                           key === "content_type" ? "콘텐츠 타입" :
                           key === "error_message" ? "오류 메시지" :
                           key === "metadata" ? "메타데이터" :
                           key === "chunking_profile_id" ? "청킹 프로필" :
                           key === "source_url" ? "원본 URL" :
                           key}
                        </dt>
                        <dd className="text-sm text-gray-900 dark:text-gray-100 break-all">
                          {key === "status" ? (
                            <StatusBadge status={value as Document["status"]} />
                          ) : key === "created_at" || key === "updated_at" ? (
                            value ? new Date(value as string).toLocaleString("ko-KR") : "-"
                          ) : key === "metadata" && typeof value === "object" && value !== null ? (
                            <pre className="text-xs bg-gray-100 dark:bg-gray-900 p-2 rounded overflow-x-auto">
                              {JSON.stringify(value, null, 2)}
                            </pre>
                          ) : (
                            String(value ?? "-")
                          )}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : null}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}