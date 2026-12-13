import React from "react";

/**
 * Restrained monochrome SVG illustrations matching the IPR Guide research studio aesthetic:
 * matte charcoal lines, pure white highlights, and selective warm #C9A66B ambient illumination.
 */
export const ResearchDeskIllustration: React.FC<{ className?: string }> = ({
  className = "h-28 w-28",
}) => (
  <svg
    viewBox="0 0 140 120"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
    className={className}
  >
    {/* Subtle warm lamp glow */}
    <circle cx="96" cy="30" r="24" fill="#C9A66B" fillOpacity="0.08" />
    {/* Lamp stem & filament */}
    <path
      d="M96 42V22M88 22H104"
      stroke="#525252"
      strokeWidth="1.4"
      strokeLinecap="round"
    />
    <path
      d="M90 22C90 15.5 102 15.5 102 22C102 25.5 99 28 96 28C93 28 90 25.5 90 22Z"
      stroke="#C9A66B"
      strokeWidth="1.2"
      fill="#C9A66B"
      fillOpacity="0.14"
    />
    {/* Stacked IP books */}
    <rect x="20" y="72" width="54" height="12" rx="2" fill="#171717" stroke="#333333" strokeWidth="1.2" />
    <rect x="24" y="58" width="46" height="12" rx="2" fill="#141414" stroke="#292929" strokeWidth="1.2" />
    <line x1="30" y1="64" x2="54" y2="64" stroke="#525252" strokeWidth="1.2" strokeLinecap="round" />
    <line x1="28" y1="78" x2="62" y2="78" stroke="#404040" strokeWidth="1.2" strokeLinecap="round" />
    {/* Patent sheet & magnifying schematic */}
    <rect x="78" y="50" width="42" height="52" rx="3" fill="#111111" stroke="#333333" strokeWidth="1.2" />
    <circle cx="99" cy="70" r="9" stroke="#A3A3A3" strokeWidth="1.2" strokeDasharray="2 2" />
    <line x1="86" y1="86" x2="112" y2="86" stroke="#404040" strokeWidth="1.2" strokeLinecap="round" />
    <line x1="86" y1="92" x2="104" y2="92" stroke="#333333" strokeWidth="1.2" strokeLinecap="round" />
    {/* Desk surface line */}
    <line x1="12" y1="104" x2="128" y2="104" stroke="#292929" strokeWidth="1.4" strokeLinecap="round" />
  </svg>
);

export const PatentBlueprintPanelSvg: React.FC<{ className?: string }> = ({
  className = "w-full h-36",
}) => (
  <svg
    viewBox="0 0 320 140"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
    className={className}
  >
    {/* Subtle technical drafting grid */}
    <path
      d="M20 20H300M20 50H300M20 80H300M20 110H300M60 12V128M140 12V128M220 12V128"
      stroke="#202020"
      strokeWidth="0.8"
    />
    {/* Patent blueprint concentric geometry */}
    <circle cx="92" cy="70" r="34" stroke="#333333" strokeWidth="1.2" />
    <circle cx="92" cy="70" r="21" stroke="#525252" strokeWidth="1.1" strokeDasharray="3 3" />
    <circle cx="92" cy="70" r="5" fill="#C9A66B" fillOpacity="0.85" />
    <line x1="50" y1="70" x2="134" y2="70" stroke="#292929" strokeWidth="1" />
    <line x1="92" y1="28" x2="92" y2="112" stroke="#292929" strokeWidth="1" />
    {/* Patent figure callout lines */}
    <path d="M120 48L142 32H178" stroke="#737373" strokeWidth="1.1" strokeLinecap="round" />
    <rect x="184" y="24" width="108" height="90" rx="4" fill="#141414" stroke="#292929" strokeWidth="1.2" />
    <line x1="196" y1="40" x2="262" y2="40" stroke="#A3A3A3" strokeWidth="1.5" strokeLinecap="round" />
    <line x1="196" y1="54" x2="278" y2="54" stroke="#404040" strokeWidth="1.2" strokeLinecap="round" />
    <line x1="196" y1="66" x2="268" y2="66" stroke="#333333" strokeWidth="1.2" strokeLinecap="round" />
    <line x1="196" y1="78" x2="248" y2="78" stroke="#333333" strokeWidth="1.2" strokeLinecap="round" />
    <rect x="196" y="92" width="44" height="10" rx="2" fill="#1F1F1F" stroke="#333333" />
  </svg>
);

export const LearnCategoryVisual: React.FC<{ category: string; className?: string }> = ({
  category,
  className = "h-9 w-9",
}) => {
  const key = category.toLowerCase();

  if (key.includes("patent") || key.includes("prior")) {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="4" y="4" width="28" height="28" rx="8" fill="#171717" stroke="#292929" />
        <rect x="11" y="9" width="14" height="18" rx="2" stroke="#D4D4D4" strokeWidth="1.3" />
        <circle cx="18" cy="17" r="3" stroke="#C9A66B" strokeWidth="1.2" />
        <path d="M14 23H22" stroke="#737373" strokeWidth="1.2" strokeLinecap="round" />
      </svg>
    );
  }

  if (key.includes("trademark") || key.includes("brand")) {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="4" y="4" width="28" height="28" rx="8" fill="#171717" stroke="#292929" />
        <circle cx="18" cy="18" r="7.5" stroke="#D4D4D4" strokeWidth="1.3" />
        <path
          d="M14 15H22M18 15V22"
          stroke="#C9A66B"
          strokeWidth="1.3"
          strokeLinecap="round"
        />
      </svg>
    );
  }

  if (key.includes("copyright")) {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="4" y="4" width="28" height="28" rx="8" fill="#171717" stroke="#292929" />
        <circle cx="18" cy="18" r="7.5" stroke="#D4D4D4" strokeWidth="1.3" />
        <path
          d="M20.5 15.2C19.8 14.4 18.8 14 17.8 14C15.7 14 14.2 15.6 14.2 18C14.2 20.4 15.7 22 17.8 22C18.9 22 19.9 21.5 20.6 20.7"
          stroke="#C9A66B"
          strokeWidth="1.3"
          strokeLinecap="round"
        />
      </svg>
    );
  }

  if (key.includes("design")) {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="4" y="4" width="28" height="28" rx="8" fill="#171717" stroke="#292929" />
        <polygon points="18,9 26,14 26,22 18,27 10,22 10,14" stroke="#D4D4D4" strokeWidth="1.3" />
        <circle cx="18" cy="18" r="2.2" fill="#C9A66B" />
      </svg>
    );
  }

  if (key.includes("geographical") || key.includes("gi")) {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="4" y="4" width="28" height="28" rx="8" fill="#171717" stroke="#292929" />
        <path
          d="M18 10C14.7 10 12 12.6 12 15.8C12 20.1 18 26 18 26C18 26 24 20.1 24 15.8C24 12.6 21.3 10 18 10Z"
          stroke="#D4D4D4"
          strokeWidth="1.3"
        />
        <circle cx="18" cy="15.8" r="2.2" stroke="#C9A66B" strokeWidth="1.2" />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
      <rect x="4" y="4" width="28" height="28" rx="8" fill="#171717" stroke="#292929" />
      <path d="M12 13H24M12 18H24M12 23H19" stroke="#D4D4D4" strokeWidth="1.3" strokeLinecap="round" />
      <circle cx="24" cy="23" r="1.8" fill="#C9A66B" />
    </svg>
  );
};
