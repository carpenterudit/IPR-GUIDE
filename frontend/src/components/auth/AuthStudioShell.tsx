import { ReactNode, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Compass, FileText, GitCompareArrows } from "lucide-react";
import { WorkspaceBackground } from "./WorkspaceBackground";

interface AuthStudioShellProps {
  children: ReactNode;
}

export function BrandHeader({
  ambientEnabled,
  onToggleAmbient,
}: {
  ambientEnabled: boolean;
  onToggleAmbient: () => void;
}) {
  return (
    <header className="relative z-10 mx-auto flex w-full max-w-[1280px] items-center justify-between gap-4 px-5 pt-5 sm:px-8 sm:pt-7 lg:px-12">
      <Link
        to="/login"
        className="inline-flex items-center gap-3 text-[#F5F5F5] transition-opacity hover:opacity-90 focus:outline-none focus-visible:ring-2 focus-visible:ring-white/40 rounded-xl"
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/15 bg-white/[0.04] shadow-inner">
          {/* Minimal patent-document + search-inspired monochromatic icon */}
          <svg
            viewBox="0 0 24 24"
            fill="none"
            className="h-4 w-4 text-[#F5F5F5]"
            aria-hidden="true"
          >
            <path
              d="M6.5 3.75H13.5L17.25 7.5V18.75C17.25 19.58 16.58 20.25 15.75 20.25H6.5C5.67 20.25 5 19.58 5 18.75V5.25C5 4.42 5.67 3.75 6.5 3.75Z"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
            <path
              d="M13.25 3.75V7.75H17.25"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
            <circle cx="11" cy="12.5" r="2.5" stroke="currentColor" strokeWidth="1.4" />
            <path
              d="M12.9 14.4L14.75 16.25"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinecap="round"
            />
          </svg>
        </span>
        <span className="text-[19px] sm:text-[21px] font-medium tracking-[-0.02em] text-[#F5F5F5]">
          IPR Guide
        </span>
      </Link>

      <button
        type="button"
        onClick={onToggleAmbient}
        aria-pressed={ambientEnabled}
        title={ambientEnabled ? "Pause ambient studio lighting" : "Resume ambient studio lighting"}
        className="hidden sm:inline-flex items-center gap-2 rounded-full border border-white/12 bg-white/[0.03] px-3.5 py-1.5 text-[12px] font-medium text-[#A3A3A3] transition hover:border-white/25 hover:text-[#F5F5F5] focus:outline-none focus-visible:ring-2 focus-visible:ring-white/30"
      >
        <span
          aria-hidden="true"
          className={`h-1.5 w-1.5 rounded-full transition-colors ${
            ambientEnabled
              ? "bg-[#F5C27A] shadow-[0_0_8px_rgba(245,194,122,0.85)]"
              : "bg-[#737373]"
          }`}
        />
        <span>{ambientEnabled ? "Ambient studio" : "Ambient paused"}</span>
      </button>
    </header>
  );
}

export function HeroContent() {
  return (
    <section aria-label="IPR Guide Introduction" className="w-full max-w-[540px] lg:pb-20">
      <h2 className="text-[34px] font-semibold leading-[1.06] tracking-[-0.03em] text-[#F5F5F5] sm:text-[52px] lg:text-[60px] xl:text-[64px]">
        <span className="block">Great ideas</span>
        <span className="block">deserve</span>
        <span className="ipr-auth-serif mt-1 block text-[40px] leading-[1.04] tracking-[-0.015em] text-[#F5F5F5] sm:text-[60px] lg:text-[70px] xl:text-[74px]">
          a closer look.
        </span>
      </h2>

      <p className="mt-4 max-w-[430px] text-[14.5px] leading-relaxed text-[#A3A3A3] sm:mt-5 sm:text-[17px]">
        Explore patents, discover prior art, and research innovations with AI.
      </p>

      <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2.5 text-[13px] font-normal text-[#A3A3A3] sm:mt-7 sm:gap-x-6 sm:text-[14px]">
        <span className="inline-flex items-center gap-2">
          <Compass className="h-4 w-4 shrink-0 text-[#737373]" aria-hidden="true" />
          <span>Prior Art Search</span>
        </span>
        <span className="inline-flex items-center gap-2">
          <GitCompareArrows className="h-4 w-4 shrink-0 text-[#737373]" aria-hidden="true" />
          <span>Similarity Analysis</span>
        </span>
        <span className="inline-flex items-center gap-2">
          <FileText className="h-4 w-4 shrink-0 text-[#737373]" aria-hidden="true" />
          <span>Document Insights</span>
        </span>
      </div>
    </section>
  );
}

export function GlassAuthCard({ children }: { children: ReactNode }) {
  return (
    <div className="ipr-auth-glass w-full max-w-[424px] rounded-[24px] p-6 sm:p-9">
      {children}
    </div>
  );
}

export function AuthFooter() {
  return (
    <footer className="relative z-10 mx-auto flex w-full max-w-[1280px] flex-col gap-2 px-5 pb-5 pt-4 text-[12px] text-[#737373] sm:flex-row sm:items-center sm:justify-between sm:px-8 sm:pb-7 lg:px-12">
      <p>Preliminary IP research only — not legal advice or a patentability determination.</p>
      <p className="shrink-0">© 2026 IPR Guide</p>
    </footer>
  );
}

export function AuthStudioShell({ children }: AuthStudioShellProps) {
  const [ambientEnabled, setAmbientEnabled] = useState(true);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (mq.matches) {
      setAmbientEnabled(false);
    }
  }, []);

  return (
    <div
      className={`ipr-auth-studio relative flex min-h-screen w-full flex-col justify-between ${
        ambientEnabled ? "" : "ipr-auth-paused"
      }`}
    >
      <WorkspaceBackground paused={!ambientEnabled} />

      <BrandHeader
        ambientEnabled={ambientEnabled}
        onToggleAmbient={() => setAmbientEnabled((prev) => !prev)}
      />

      <div className="relative z-10 mx-auto flex w-full max-w-[1280px] flex-1 items-center px-4 py-6 sm:px-8 lg:px-12 lg:py-8">
        <div className="grid w-full grid-cols-1 items-center gap-8 lg:grid-cols-12 lg:gap-12">
          <div className="order-2 min-w-0 w-full lg:order-1 lg:col-span-6 xl:col-span-7">
            <HeroContent />
          </div>

          <div className="order-1 flex min-w-0 w-full justify-center lg:order-2 lg:col-span-6 lg:justify-end xl:col-span-5">
            <GlassAuthCard>{children}</GlassAuthCard>
          </div>
        </div>
      </div>

      <AuthFooter />
    </div>
  );
}
