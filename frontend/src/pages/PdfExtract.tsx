import { useEffect, useState } from "react";
import type { DocumentCard, PdfExtractResponse, TaskItem } from "@shared/types";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";

const EMPTY_DOCUMENT: DocumentCard = {
  document_type: "",
  authority: "",
  order_number: "",
  order_date: "",
  drug_name: "",
  applicant: "",
};

function buildExportFilename(sourceName: string | null): string {
  const base = sourceName?.replace(/\.pdf$/i, "") ?? "porucheniya";
  return `${base}_поручения.xlsx`;
}

function fileToBase64(file: File): Promise<string> {
  return file.arrayBuffer().then((buffer) => {
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 1) {
      binary += String.fromCharCode(bytes[i] ?? 0);
    }
    return btoa(binary);
  });
}

export function PdfExtractPage() {
  const [file, setFile] = useState<File | null>(null);
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState<string | null>(null);
  const [document, setDocument] = useState<DocumentCard>(EMPTY_DOCUMENT);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [risks, setRisks] = useState<string[]>([]);
  const [extractionMode, setExtractionMode] = useState("");
  const [textPreview, setTextPreview] = useState("");
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (pdfPreviewUrl) URL.revokeObjectURL(pdfPreviewUrl);
    };
  }, [pdfPreviewUrl]);

  function applyResult(response: PdfExtractResponse) {
    setDocument(response.document);
    setTasks(response.tasks);
    setRisks(response.risks);
    setExtractionMode(response.extraction_mode);
    setTextPreview(response.raw_text_preview);
  }

  function resetResult() {
    setDocument(EMPTY_DOCUMENT);
    setTasks([]);
    setRisks([]);
    setExtractionMode("");
    setTextPreview("");
  }

  async function handleExtract(selected: File) {
    setLoading(true);
    setError(null);
    try {
      const content_base64 = await fileToBase64(selected);
      const response = await api.pdfExtract({
        filename: selected.name,
        content_base64,
      });
      applyResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось проанализировать PDF");
      resetResult();
      setTextPreview("");
    } finally {
      setLoading(false);
    }
  }

  function onFileChange(next: File | null) {
    if (pdfPreviewUrl) URL.revokeObjectURL(pdfPreviewUrl);

    setFile(next);
    resetResult();
    setError(null);

    if (!next) {
      setPdfPreviewUrl(null);
      return;
    }

    setPdfPreviewUrl(URL.createObjectURL(next));
    void handleExtract(next);
  }

  function updateDocument<K extends keyof DocumentCard>(key: K, value: DocumentCard[K]) {
    setDocument((prev) => ({ ...prev, [key]: value }));
  }

  function updateTask(index: number, patch: Partial<TaskItem>) {
    setTasks((prev) => prev.map((task, i) => (i === index ? { ...task, ...patch } : task)));
  }

  function updateRisk(index: number, value: string) {
    setRisks((prev) => prev.map((risk, i) => (i === index ? value : risk)));
  }

  async function handleExportExcel() {
    if (!tasks.length) {
      setError("Нет поручений для экспорта. Дождитесь анализа PDF или проверьте GateLLM в .env");
      return;
    }

    setExporting(true);
    setError(null);
    try {
      const downloadName = buildExportFilename(file?.name ?? null);
      const deadlines = tasks
        .filter((t) => t.deadline)
        .map((t) => ({
          date: t.deadline ?? "",
          drug_name: document.drug_name,
          task: t.task,
        }));

      await api.pdfExportExcel(
        {
          filename: downloadName,
          document,
          tasks,
          deadlines,
          risks,
        },
        downloadName,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось экспортировать в Excel");
    } finally {
      setExporting(false);
    }
  }

  const canExport = tasks.length > 0;

  return (
    <div>
      <PageHeader
        title="Контроль поручений из PDF"
        subtitle="Извлечение поручений, ответственных и сроков из регуляторных документов"
      />

      <div
        className="mb-6 flex min-h-28 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-white p-6 text-center"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const dropped = e.dataTransfer.files[0];
          if (dropped?.type === "application/pdf") onFileChange(dropped);
        }}
      >
        <p className="text-sm text-slate-600">Перетащите PDF (письмо, уведомление, распоряжение)</p>
        <label className="mt-2 cursor-pointer text-sm font-medium text-accent hover:underline">
          или выберите файл
          <input
            type="file"
            accept="application/pdf"
            className="hidden"
            onChange={(e) => onFileChange(e.target.files?.[0] ?? null)}
          />
        </label>
        {file && <p className="mt-2 text-xs text-slate-500">{file.name}</p>}
        {loading && <p className="mt-2 text-xs text-slate-500">Анализ поручений…</p>}
        {extractionMode && !loading && (
          <p className="mt-2 text-xs text-slate-500">Режим: {extractionMode}</p>
        )}
        {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h3 className="mb-2 text-sm font-medium text-slate-700">Просмотр PDF</h3>
          <div className="mb-3 h-48 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
            {pdfPreviewUrl ? (
              <iframe title="PDF preview" src={pdfPreviewUrl} className="h-full w-full" />
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-slate-500">
                Файл не выбран
              </div>
            )}
          </div>
          <h4 className="mb-1 text-xs font-medium text-slate-500">Текст для анализа (Markdown)</h4>
          <div className="max-h-48 overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
            {textPreview ? (
              <pre className="whitespace-pre-wrap font-mono text-xs">{textPreview}</pre>
            ) : (
              <p className="text-slate-500">Появится после загрузки PDF</p>
            )}
          </div>
        </section>

        <div className="space-y-4">
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-3 text-sm font-medium text-slate-700">Карточка документа</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <DocField
                label="Тип документа"
                value={document.document_type}
                onChange={(v) => updateDocument("document_type", v)}
              />
              <DocField
                label="Орган"
                value={document.authority}
                onChange={(v) => updateDocument("authority", v)}
              />
              <DocField
                label="Номер приказа"
                value={document.order_number}
                onChange={(v) => updateDocument("order_number", v)}
              />
              <DocField
                label="Дата"
                value={document.order_date}
                onChange={(v) => updateDocument("order_date", v)}
              />
              <DocField
                label="Препарат"
                value={document.drug_name}
                onChange={(v) => updateDocument("drug_name", v)}
              />
              <DocField
                label="Заявитель"
                value={document.applicant}
                onChange={(v) => updateDocument("applicant", v)}
              />
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-3 text-sm font-medium text-slate-700">Выявленные поручения</h3>
            {tasks.length ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-2">Ответственный</th>
                      <th className="py-2 pr-2">Задача</th>
                      <th className="py-2">Срок</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.map((task, index) => (
                      <tr key={`${index}-${task.task.slice(0, 20)}`} className="border-b border-slate-100 align-top">
                        <td className="py-2 pr-2">
                          <input
                            className="field-input"
                            value={task.responsible}
                            onChange={(e) => updateTask(index, { responsible: e.target.value })}
                          />
                        </td>
                        <td className="py-2 pr-2">
                          <textarea
                            className="field-input min-h-[4rem] resize-y"
                            value={task.task}
                            onChange={(e) => updateTask(index, { task: e.target.value })}
                          />
                        </td>
                        <td className="py-2">
                          <input
                            className="field-input"
                            placeholder="ГГГГ-ММ-ДД"
                            value={task.deadline ?? ""}
                            onChange={(e) =>
                              updateTask(index, { deadline: e.target.value || null })
                            }
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                Загрузите PDF — система найдёт поручения и ответственных.
              </p>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-3 text-sm font-medium text-slate-700">Выявленные риски</h3>
            {risks.length ? (
              <ul className="space-y-2">
                {risks.map((risk, index) => (
                  <li key={index}>
                    <textarea
                      className="field-input min-h-[3rem] w-full resize-y"
                      value={risk}
                      onChange={(e) => updateRisk(index, e.target.value)}
                    />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-500">Риски не обнаружены или не указаны в документе.</p>
            )}
          </section>

          <button
            type="button"
            className="btn-secondary"
            disabled={!canExport || exporting}
            onClick={() => void handleExportExcel()}
          >
            {exporting ? "Экспорт…" : "Экспорт в Excel"}
          </button>
        </div>
      </div>
    </div>
  );
}

function DocField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium text-slate-500">{label}</span>
      <input className="field-input" value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}
