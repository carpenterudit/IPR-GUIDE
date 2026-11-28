import { useEffect, useState } from "react";
import { Check, Sparkles } from "lucide-react";

const WORKFLOW_SIM_STAGES = [
  "Draft Created",
  "Preliminary Analysis",
  "Draft Submission",
  "Patent Search",
  "Legal Review",
  "Final Submission",
];

export function WorkflowSimulationStrip() {
  const [activeIndex, setActiveIndex] = useState(1);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % WORKFLOW_SIM_STAGES.length);
    }, 2600);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <aside
      aria-label="Illustrative research workflow simulation"
      className="ipr-glass-card rounded-2xl p-4"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-[#27264D]">
          <Sparkles className="h-3.5 w-3.5 text-[#7775E8]" />
          <span>End-to-End Research Journey Guide</span>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#65D6E8]/40 bg-[#65D6E8]/15 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[#27264D]">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#478BFA]" />
          LIVE SIMULATION
        </span>
      </div>

      <ol className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {WORKFLOW_SIM_STAGES.map((label, idx) => {
          const isCompleted = idx < activeIndex;
          const isCurrent = idx === activeIndex;
          return (
            <li
              key={label}
              className={`flex items-center gap-2 rounded-xl border px-2.5 py-2 text-[11px] font-medium transition-all duration-300 ${
                isCurrent
                  ? "border-[#7775E8]/60 bg-gradient-to-r from-[#7775E8]/15 to-[#65D6E8]/15 text-[#27264D] shadow-sm"
                  : isCompleted
                    ? "border-emerald-200/80 bg-emerald-50/75 text-emerald-900"
                    : "border-white/70 bg-white/60 text-slate-500"
              }`}
            >
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${
                  isCurrent
                    ? "bg-[#7775E8] text-white"
                    : isCompleted
                      ? "bg-emerald-500 text-white"
                      : "bg-slate-200/80 text-slate-600"
                }`}
              >
                {isCompleted ? <Check className="h-3 w-3" /> : idx + 1}
              </span>
              <span className="truncate">{label}</span>
            </li>
          );
        })}
      </ol>
    </aside>
  );
}
