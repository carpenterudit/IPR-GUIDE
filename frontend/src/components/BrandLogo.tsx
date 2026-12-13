interface BrandLogoProps {
  variant?: "dark" | "light";
  compact?: boolean;
}

export function BrandLogo({ compact = false }: BrandLogoProps) {
  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <span
        aria-hidden="true"
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#292929] bg-[#141414] text-[#F5F5F5] shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]"
      >
        <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none">
          <path
            d="M7 3.75h6.5L18.25 8.5V19a1.25 1.25 0 0 1-1.25 1.25H7A1.25 1.25 0 0 1 5.75 19V5A1.25 1.25 0 0 1 7 3.75Z"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
          <path
            d="M13.5 3.75V8.5h4.75"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinejoin="round"
          />
          <circle cx="11.2" cy="13.8" r="2.6" stroke="#C9A66B" strokeWidth="1.4" />
          <path
            d="m13.1 15.7 1.85 1.85"
            stroke="#C9A66B"
            strokeWidth="1.4"
            strokeLinecap="round"
          />
        </svg>
      </span>
      <span className="flex flex-col leading-none">
        <span className="text-[15px] font-semibold tracking-[-0.02em] text-[#F5F5F5]">
          IPR Guide
        </span>
        {!compact && (
          <span className="mt-0.5 text-[10px] font-medium uppercase tracking-[0.14em] text-[#737373]">
            Research Studio
          </span>
        )}
      </span>
    </span>
  );
}
