import { useId } from "react";

interface BrandLogoProps {
  variant?: "dark" | "light";
  compact?: boolean;
}

export function BrandLogo({ variant = "light", compact = false }: BrandLogoProps) {
  const uid = useId().replace(/:/g, "");
  const gradPrimary = `ipr-shield-${uid}`;
  const gradGlow = `ipr-glow-${uid}`;

  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        width={compact ? 32 : 38}
        height={compact ? 32 : 38}
        viewBox="0 0 44 44"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0 drop-shadow-[0_4px_14px_rgba(101,214,232,0.45)]"
      >
        <defs>
          <linearGradient id={gradPrimary} x1="4" y1="4" x2="40" y2="40" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#7775E8" />
            <stop offset="55%" stopColor="#478BFA" />
            <stop offset="100%" stopColor="#65D6E8" />
          </linearGradient>
          <radialGradient id={gradGlow} cx="50%" cy="40%" r="55%">
            <stop offset="0%" stopColor="#65D6E8" stopOpacity="0.4" />
            <stop offset="100%" stopColor="#7775E8" stopOpacity="0" />
          </radialGradient>
        </defs>

        <circle cx="22" cy="22" r="20" fill={`url(#${gradGlow})`} />

        {/* 3D Isometric Shield */}
        <path
          d="M22 4L36.5 9.8V21.4C36.5 30.2 30.3 37.8 22 40.5C13.7 37.8 7.5 30.2 7.5 21.4V9.8L22 4Z"
          fill={`url(#${gradPrimary})`}
          fillOpacity="0.18"
          stroke={`url(#${gradPrimary})`}
          strokeWidth="2"
          strokeLinejoin="round"
        />
        {/* Inner Isometric Voxel Cube + Neural Edges */}
        <path
          d="M22 11.5L30.5 16.3V25.7L22 30.5L13.5 25.7V16.3L22 11.5Z"
          fill="#25234A"
          fillOpacity="0.88"
          stroke="#65D6E8"
          strokeWidth="1.4"
          strokeLinejoin="round"
        />
        <path
          d="M22 11.5V21M22 21L30.5 16.3M22 21L13.5 16.3M22 21V30.5"
          stroke="#65D6E8"
          strokeWidth="1.25"
          strokeOpacity="0.8"
        />
        {/* Glowing Neural Nodes */}
        <circle cx="22" cy="11.5" r="2.1" fill="#65D6E8" />
        <circle cx="30.5" cy="16.3" r="1.9" fill="#7775E8" stroke="#FFFFFF" strokeWidth="0.7" />
        <circle cx="13.5" cy="16.3" r="1.9" fill="#478BFA" stroke="#FFFFFF" strokeWidth="0.7" />
        <circle cx="22" cy="21" r="2.4" fill="#FFFFFF" />
        <circle cx="22" cy="30.5" r="1.8" fill="#65D6E8" />
      </svg>

      <span className="flex flex-col leading-tight">
        <span
          className={`text-lg font-extrabold tracking-tight ${
            variant === "dark" ? "text-white" : "text-[#171526]"
          }`}
        >
          IPR{" "}
          <span className="bg-gradient-to-r from-[#7775E8] via-[#478BFA] to-[#65D6E8] bg-clip-text text-transparent">
            Guide
          </span>
        </span>
        {!compact && (
          <span
            className={`text-[10px] font-semibold uppercase tracking-[0.14em] ${
              variant === "dark" ? "text-indigo-200/75" : "text-slate-500"
            }`}
          >
            AI Innovation Lab
          </span>
        )}
      </span>
    </span>
  );
}
