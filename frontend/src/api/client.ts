import type {
  PdfExportRequest,
  PdfExtractRequest,
  PdfExtractResponse,
  ScheduleExportRequest,
  ScheduleRequest,
  ScheduleResponse,
  SpellcheckRequest,
  SpellcheckResponse,
} from "@shared/types";

declare global {
  interface Window {
    __AI_LAB_API_BASE__?: string;
  }
}

function resolveApiBase(): string {
  if (import.meta.env.DEV) {
    return "/api";
  }
  return window.__AI_LAB_API_BASE__ ?? "http://127.0.0.1:8000/api";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${resolveApiBase()}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: string };
    throw new Error(body.detail ?? `Ошибка запроса: ${response.status}`);
  }

  return response.json() as Promise<T>;
}

async function downloadBlob(path: string, body: unknown, filename: string): Promise<void> {
  const response = await fetch(`${resolveApiBase()}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errBody = (await response.json().catch(() => ({}))) as { detail?: string };
    throw new Error(errBody.detail ?? `Ошибка запроса: ${response.status}`);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export const api = {
  health: () => request<{ status: string }>("/health"),

  spellcheck: (body: SpellcheckRequest) =>
    request<SpellcheckResponse>("/spellcheck", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  schedule: (body: ScheduleRequest) =>
    request<ScheduleResponse>("/schedule", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  scheduleExportExcel: (body: ScheduleExportRequest, downloadName: string) =>
    downloadBlob("/schedule/export/excel", body, downloadName),

  scheduleExportCsv: (body: ScheduleExportRequest, downloadName: string) =>
    downloadBlob("/schedule/export/csv", body, downloadName),

  pdfExtract: (body: PdfExtractRequest) =>
    request<PdfExtractResponse>("/pdf/extract", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  pdfExportExcel: (body: PdfExportRequest, downloadName: string) =>
    downloadBlob("/pdf/export/excel", body, downloadName),
};
