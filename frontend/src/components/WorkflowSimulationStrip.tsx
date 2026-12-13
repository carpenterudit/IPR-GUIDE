import { useEffect, useState } from "react";
import { Check, Sparkles } from "lucide-react";

const STEPS = [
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
      setActiveIndex((prev) => (prev + 1) % STEPS.length);
    }, 2400);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="mb-6 rounded-2xl border border-[#292929] bg-[#111111] px-4 py-3.5 shadow-[inset_0_1px_0_rgba(255,255,255,0.03)]">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-md border border-[#333333] bg-[#191919] text-[#C9A66B]">
            <Sparkles className="h-3 w-3" />
          </span>
          <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#A3A3A3]">
            Illustrative Research Workflow
          </span>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#292929] bg-[#171717] px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-[0.1em] text-[#A3A3A3]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#C9A66B]" />
          LIVE SIMULATION
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {STEPS.map((label, idx) => {
          const isComplete = idx < activeIndex;
          const isCurrent = idx === activeIndex;
          return (
            <div
              key={label}
              className={`flex items-center gap-2 rounded-xl border px-2.5 py-2 text-xs transition-all duration-300 ${
                isCurrent
                  ? "border-[#525252] bg-[#1A1A1A] font-semibold text-[#F5F5F5]"
                  : isComplete
                  ? "border-[#292929] bg-[#151515] text-[#D4D4D4]"
                  : "border-[#1F1F1F] bg-[#0D0D0D] text-[#737373]"
              }`}
            >
              <span
                className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${
                  isComplete
                    ? "bg-[#F5F5F5] text-[#080808]"
                    : isCurrent
                    ? "border border-[#C9A66B]/60 bg-[#C9A66B]/15 text-[#C9A66B]"
                    : "border border-[#292929] bg-[#141414] text-[#737373]"
                }`}
              >
                {isComplete ? <Check className="h-2.5 w-2.5" /> : idx + 1}
              </span>
              <span className="truncate">{label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
