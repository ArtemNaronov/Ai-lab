import { useState } from "react";
import type { SpellcheckResponse } from "@shared/types";
import { api } from "../api/client";
import { PageHeader } from "../components/PageHeader";

const MISTAKE_TYPE_LABELS: Record<string, string> = {
  spelling: "орфография",
  typo: "опечатка",
  punctuation: "пунктуация",
  grammar: "грамматика",
  info: "информация",
};

const SOURCE_LABELS: Record<string, string> = {
  yandex: "Yandex",
  languagetool: "LanguageTool",
  ai: "AI",
};

function formatSources(result: SpellcheckResponse): string {
  const parts = result.sources.map((s) => SOURCE_LABELS[s] ?? s);
  if (result.ai_status === "failed") {
    parts.push(result.ai_error?.trim() || "AI недоступен");
  }
  return parts.join(" · ");
}

function formatCharCount(count: number): string {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return `${count} символ`;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) {
    return `${count} символа`;
  }
  return `${count} символов`;
}

export function SpellcheckPage() {
  const [input, setInput] = useState("");
  const [result, setResult] = useState<SpellcheckResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleCheck() {
    setLoading(true);
    setError(null);
    try {
      const response = await api.spellcheck({ text: input });
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось проверить текст");
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Орфография"
        subtitle="Yandex (орфография) + LanguageTool (пунктуация) + AI (грамматика)"
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <label className="mb-2 block text-sm font-medium text-slate-700" htmlFor="spell-input">
            Исходный текст
          </label>
          <textarea
            id="spell-input"
            className="h-48 w-full resize-y rounded-lg border border-slate-300 p-3 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-100"
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <p className="mt-2 text-xs text-slate-500">{formatCharCount(input.length)}</p>
          <button
            type="button"
            onClick={handleCheck}
            disabled={loading || !input.trim()}
            className="mt-3 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Проверка…" : "Проверить текст"}
          </button>
          {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
          {result && (
            <p className="mt-2 text-xs text-slate-500">
              Проверено: {formatCharCount(result.char_count)}
              {result.chunks_count > 1 && ` · ${result.chunks_count} фрагментов`}
              {result.sources?.length > 0 && ` · ${formatSources(result)}`}
            </p>
          )}
        </section>

        <section className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-2 text-sm font-medium text-slate-700">Исправленный текст</h3>
            <p className="min-h-24 whitespace-pre-wrap text-sm text-slate-800">
              {result?.corrected_text ?? "Нажмите «Проверить текст», чтобы увидеть результат."}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="mb-3 text-sm font-medium text-slate-700">Ошибки</h3>
            {result?.mistakes?.filter((m) => m.type !== "info").length ? (
              <ul className="space-y-2">
                {result.mistakes
                  .filter((m) => m.type !== "info")
                  .map((mistake, index) => (
                  <li
                    key={`${mistake.original}-${index}`}
                    className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-sm"
                  >
                    <span className="font-medium text-red-700">{mistake.original}</span>
                    {" → "}
                    <span className="font-medium text-emerald-700">{mistake.corrected}</span>
                    <span className="ml-2 text-xs text-slate-500">
                      {MISTAKE_TYPE_LABELS[mistake.type] ?? mistake.type}
                    </span>
                  </li>
                ))}
              </ul>
            ) : result?.mistakes?.some((m) => m.type === "info" && m.original === "(система)") ? (
              <p className="text-sm text-amber-700">
                {result.mistakes.find((m) => m.type === "info" && m.original === "(система)")?.corrected}
              </p>
            ) : result?.mistakes?.some((m) => m.type === "info" && m.original === "(нет)") ? (
              <p className="text-sm text-emerald-700">Орфографических ошибок не найдено.</p>
            ) : (
              <p className="text-sm text-slate-500">Ошибок пока нет.</p>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
