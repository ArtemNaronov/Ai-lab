import { NavLink } from "react-router-dom";
import type { AppPage } from "@shared/types";

const NAV_ITEMS: { to: AppPage; label: string; description: string }[] = [
  { to: "spellcheck", label: "Орфография", description: "Проверка и исправление текста" },
  { to: "schedule", label: "Расписание", description: "Генератор графика опытов" },
  { to: "pdf-extract", label: "Поручения PDF", description: "Контроль поручений и сроков" },
];

interface SidebarProps {
  backendConnected: boolean | null;
}

export function Sidebar({ backendConnected }: SidebarProps) {
  const statusLabel =
    backendConnected === null
      ? "Проверка…"
      : backendConnected
        ? "Сервер доступен"
        : "Сервер недоступен";

  const statusClass =
    backendConnected === null
      ? "bg-slate-200 text-slate-600"
      : backendConnected
        ? "bg-emerald-100 text-emerald-800"
        : "bg-red-100 text-red-800";

  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white">
      <div className="border-b border-slate-200 px-5 py-4">
        <h1 className="text-sm font-semibold tracking-wide text-slate-900">
          AI Laboratory Assistant
        </h1>
        <p className="mt-1 text-xs text-slate-500">Инструменты лаборатории</p>
      </div>

      <nav className="flex-1 space-y-1 p-3">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              [
                "block rounded-lg px-3 py-2 transition-colors",
                isActive
                  ? "bg-accent text-white"
                  : "text-slate-700 hover:bg-slate-100",
              ].join(" ")
            }
          >
            <div className="text-sm font-medium">{item.label}</div>
            <div className={["text-xs", "opacity-80"].join(" ")}>{item.description}</div>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-200 p-4">
        <span className={`inline-block rounded-full px-2.5 py-1 text-xs font-medium ${statusClass}`}>
          {statusLabel}
        </span>
      </div>
    </aside>
  );
}
