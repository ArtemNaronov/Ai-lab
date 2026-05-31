import { useState, type ReactNode } from "react";
import type { ScheduleResponse } from "@shared/types";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";

export function SchedulePage() {
  const [startTime, setStartTime] = useState("09:00");
  const [animalsCount, setAnimalsCount] = useState(5);
  const [intervalMinutes, setIntervalMinutes] = useState(15);
  const [breakAfter, setBreakAfter] = useState(3);
  const [breakDuration, setBreakDuration] = useState(30);
  const [result, setResult] = useState<ScheduleResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<"excel" | "csv" | null>(null);
  const [error, setError] = useState<string | null>(null);

  function buildExportBasename(): string {
    return `raspisanie_${startTime.replace(":", "-")}`;
  }

  async function handleGenerate() {
    setLoading(true);
    setError(null);
    try {
      const response = await api.schedule({
        start_time: startTime,
        animals_count: animalsCount,
        interval_minutes: intervalMinutes,
        breaks: [{ after_animal: breakAfter, duration_minutes: breakDuration }],
      });
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось сформировать расписание");
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  async function handleExport(format: "excel" | "csv") {
    if (!result?.slots.length) return;

    setExporting(format);
    setError(null);
    const base = buildExportBasename();
    const downloadName = format === "excel" ? `${base}.xlsx` : `${base}.csv`;

    try {
      const payload = { filename: downloadName, slots: result.slots };
      if (format === "excel") {
        await api.scheduleExportExcel(payload, downloadName);
      } else {
        await api.scheduleExportCsv(payload, downloadName);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось экспортировать расписание");
    } finally {
      setExporting(null);
    }
  }

  return (
    <div>
      <PageHeader
        title="Генератор расписания"
        subtitle="Детерминированный расчёт графика (без ИИ)"
      />

      <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
        <form
          className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
          onSubmit={(e) => {
            e.preventDefault();
            void handleGenerate();
          }}
        >
          <Field label="Время начала (ЧЧ:ММ)">
            <input
              type="text"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              className="field-input"
            />
          </Field>
          <Field label="Количество животных">
            <input
              type="number"
              min={1}
              value={animalsCount}
              onChange={(e) => setAnimalsCount(Number(e.target.value))}
              className="field-input"
            />
          </Field>
          <Field label="Интервал (минуты)">
            <input
              type="number"
              min={1}
              value={intervalMinutes}
              onChange={(e) => setIntervalMinutes(Number(e.target.value))}
              className="field-input"
            />
          </Field>
          <Field label="Перерыв после животного №">
            <input
              type="number"
              min={0}
              value={breakAfter}
              onChange={(e) => setBreakAfter(Number(e.target.value))}
              className="field-input"
            />
          </Field>
          <Field label="Длительность перерыва (минуты)">
            <input
              type="number"
              min={1}
              value={breakDuration}
              onChange={(e) => setBreakDuration(Number(e.target.value))}
              className="field-input"
            />
          </Field>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-60"
          >
            {loading ? "Формирование…" : "Сформировать расписание"}
          </button>
          {error && <p className="text-sm text-red-600">{error}</p>}
        </form>

        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-medium text-slate-700">Сформированный график</h3>
            <div className="space-x-2">
              <button
                type="button"
                className="btn-secondary"
                disabled={!result?.slots.length || exporting !== null}
                onClick={() => void handleExport("excel")}
              >
                {exporting === "excel" ? "Экспорт…" : "Экспорт в Excel"}
              </button>
              <button
                type="button"
                className="btn-secondary"
                disabled={!result?.slots.length || exporting !== null}
                onClick={() => void handleExport("csv")}
              >
                {exporting === "csv" ? "Экспорт…" : "Экспорт в CSV"}
              </button>
            </div>
          </div>
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-4">№ животного</th>
                <th className="py-2">Время</th>
              </tr>
            </thead>
            <tbody>
              {result?.slots.map((slot) => (
                <tr key={slot.animal_index} className="border-b border-slate-100">
                  <td className="py-2 pr-4 font-medium">{slot.animal_index}</td>
                  <td className="py-2">{slot.scheduled_at}</td>
                </tr>
              )) ?? (
                <tr>
                  <td colSpan={2} className="py-4 text-slate-500">
                    Сформируйте расписание, чтобы заполнить таблицу.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-slate-700">{label}</span>
      {children}
    </label>
  );
}
