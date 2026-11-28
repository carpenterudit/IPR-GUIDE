import { ArrowRight, Cpu, FileCheck2, SearchCheck, ShieldCheck, Sparkles } from "lucide-react";

const HERO_STAGES = [
  "Human Idea",
  "AI Understanding",
  "Patent Research",
  "Document Generation",
  "IPR Readiness",
];

export function AuthShowcaseHero() {
  return (
    <section
      aria-label="IPR Guide AI Innovation Overview"
      className="flex flex-col justify-between space-y-6"
    >
      <div className="space-y-5">
        <div className="inline-flex items-center gap-2 rounded-full border border-[#7775E8]/30 bg-white/80 px-3.5 py-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-[#6555D9] shadow-sm backdrop-blur-md">
          <Sparkles className="h-3.5 w-3.5 text-[#478BFA]" />
          AI-POWERED INTELLECTUAL PROPERTY RESEARCH
        </div>

        <h2 className="text-3xl font-extrabold tracking-tight text-[#171526] sm:text-4xl lg:text-[2.6rem] lg:leading-[1.12]">
          Your Ideas.{" "}
          <span className="bg-gradient-to-r from-[#7775E8] via-[#478BFA] to-[#65D6E8] bg-clip-text text-transparent">
            Our Intelligence.
          </span>{" "}
          A Smarter Path to IPR.
        </h2>

        <p className="max-w-xl text-sm leading-relaxed text-slate-600 sm:text-base">
          Transform raw invention disclosures into structured technical features, multi-source prior-art
          comparisons, documentation gap diagnostics, and 11-section preliminary research dossiers.
        </p>

        <div className="flex flex-wrap gap-2.5 pt-1">
          <span className="ipr-glass inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold text-[#27264D]">
            <Cpu className="h-3.5 w-3.5 text-[#7775E8]" />
            Atomic Feature Extraction
          </span>
          <span className="ipr-glass inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold text-[#27264D]">
            <SearchCheck className="h-3.5 w-3.5 text-[#478BFA]" />
            OpenAlex · Crossref · arXiv
          </span>
          <span className="ipr-glass inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold text-[#27264D]">
            <FileCheck2 className="h-3.5 w-3.5 text-[#0891B2]" />
            Structured PDF Dossiers
          </span>
        </div>
      </div>

      {/* Lightweight Interactive 3D Voxel & Shield Visual Card */}
      <div className="ipr-glass group relative overflow-hidden rounded-3xl p-5 sm:p-6">
        <div className="pointer-events-none absolute -right-12 -top-12 h-44 w-44 rounded-full bg-[#65D6E8]/25 blur-3xl transition-transform duration-500 group-hover:scale-125" />
        <div className="pointer-events-none absolute -bottom-10 left-6 h-36 w-36 rounded-full bg-[#7775E8]/20 blur-2xl" />

        <div className="relative flex flex-col items-center gap-5 sm:flex-row">
          <div className="animate-float-slow flex h-32 w-32 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#25234A] via-[#27264D] to-[#6555D9] p-3 shadow-glow-primary transition-transform duration-300 group-hover:rotate-1 group-hover:scale-105">
            <svg viewBox="0 0 110 110" className="h-full w-full" aria-hidden="true">
              <defs>
                <linearGradient id="voxel-grad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#7775E8" />
                  <stop offset="50%" stopColor="#478BFA" />
                  <stop offset="100%" stopColor="#65D6E8" />
                </linearGradient>
              </defs>
              {/* Isometric Voxel Lattice */}
              <polygon
                points="55,10 92,31 92,73 55,94 18,73 18,31"
                fill="url(#voxel-grad)"
                fillOpacity="0.16"
                stroke="#65D6E8"
                strokeWidth="2"
              />
              <polygon
                points="55,22 80,36 55,50 30,36"
                fill="#7775E8"
                fillOpacity="0.65"
                stroke="#FFFFFF"
                strokeOpacity="0.7"
                strokeWidth="1.2"
              />
              <polygon
                points="30,36 55,50 55,79 30,65"
                fill="#478BFA"
                fillOpacity="0.45"
                stroke="#65D6E8"
                strokeWidth="1.2"
              />
              <polygon
                points="80,36 55,50 55,79 80,65"
                fill="#65D6E8"
                fillOpacity="0.4"
                stroke="#FFFFFF"
                strokeOpacity="0.6"
                strokeWidth="1.2"
              />
              {/* Neural Spark Nodes */}
              <circle cx="55" cy="10" r="3.5" fill="#65D6E8" />
              <circle cx="92" cy="31" r="3" fill="#7775E8" stroke="#FFF" strokeWidth="1" />
              <circle cx="18" cy="31" r="3" fill="#478BFA" stroke="#FFF" strokeWidth="1" />
              <circle cx="55" cy="50" r="4" fill="#FFFFFF" />
            </svg>
          </div>

          <div className="space-y-2 text-center sm:text-left">
            <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#6555D9]">
              <ShieldCheck className="h-4 w-4 text-[#478BFA]" />
              PostgreSQL-Backed Research Workspace
            </div>
            <p className="text-sm font-medium text-[#171526]">
              Unified pipeline telemetry, explainable algorithmic similarity estimates, and verified
              source citations in one laboratory workspace.
            </p>
            <p className="text-xs text-slate-500">
              Model estimates support technical review only and never replace a qualified patent
              attorney.
            </p>
          </div>
        </div>
      </div>

      {/* 5-Stage Illustrative Workflow Banner */}
      <div className="ipr-glass-card rounded-2xl p-4">
        <div className="mb-2.5 flex items-center justify-between text-[11px] font-semibold text-slate-500">
          <span className="uppercase tracking-wider text-[#27264D]">
            5-Stage Research Flow
          </span>
          <span className="rounded-full bg-[#7775E8]/12 px-2 py-0.5 text-[10px] font-semibold text-[#6555D9]">
            Illustrative Workflow Simulation
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-xs font-medium text-[#27264D]">
          {HERO_STAGES.map((stage, idx) => (
            <div key={stage} className="inline-flex items-center gap-1.5">
              <span className="rounded-lg border border-[#7775E8]/20 bg-white/85 px-2.5 py-1 text-[11px] font-semibold shadow-sm">
                {stage}
              </span>
              {idx < HERO_STAGES.length - 1 && (
                <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#7775E8]" />
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
