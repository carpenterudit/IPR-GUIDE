import { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

interface ResearchHeroProps {
  eyebrow: string;
  title: string;
  italicTitle?: string;
  description: string;
  imageSrc: string;
  imageAlt: string;
  actionLabel?: string;
  actionTo?: string;
  onAction?: () => void;
  actionStyle?: "button" | "link";
  imagePosition?: "right" | "center";
  variant?: "default" | "compact";
  rightSlot?: ReactNode;
}

export function ResearchHero({
  eyebrow,
  title,
  italicTitle,
  description,
  imageSrc,
  imageAlt,
  actionLabel,
  actionTo,
  onAction,
  actionStyle = "button",
  imagePosition = "right",
  variant = "default",
  rightSlot,
}: ResearchHeroProps) {
  const heightClass =
    variant === "compact"
      ? "min-h-[230px] lg:min-h-[248px]"
      : "min-h-[250px] lg:min-h-[272px]";

  const ctaContent = actionLabel ? (
    actionStyle === "link" ? (
      <span className="group/cta inline-flex items-center gap-2 text-xs font-medium text-[#F5F5F5] transition-colors duration-150 hover:text-[#D2C5AE]">
        {actionLabel}
        <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover/cta:translate-x-1" />
      </span>
    ) : (
      <span className="group/cta inline-flex items-center gap-2 rounded-lg bg-[#F5F5F5] px-4 py-2 text-xs font-semibold text-[#111111] shadow-sm transition-all duration-150 hover:-translate-y-0.5 hover:bg-white hover:shadow-md active:translate-y-0 active:scale-[0.98]">
        {actionLabel}
        <ArrowRight className="h-3.5 w-3.5 transition-transform duration-200 group-hover/cta:translate-x-1" />
      </span>
    )
  ) : null;

  return (
    <section
      className={`group relative overflow-hidden rounded-[14px] border border-[#242424] bg-[#121212] transition-colors duration-300 hover:border-[#363636] ${heightClass}`}
    >
      {/* Mobile stacked visual header so imagery never collides with narrow copy */}
      <div className="relative h-40 w-full overflow-hidden md:hidden">
        <img
          src={imageSrc}
          alt={imageAlt}
          className="h-full w-full object-cover object-right transition-transform duration-700 ease-out group-hover:scale-[1.03]"
        />
        <div className="ipr-hero-scrim pointer-events-none absolute inset-0" aria-hidden="true" />
      </div>

      {/* Desktop full-bleed background photograph anchored right with subtle hover zoom & ambient lamp sheen */}
      <img
        src={imageSrc}
        alt={imageAlt}
        className={`pointer-events-none absolute inset-0 hidden h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03] md:block ${
          imagePosition === "center" ? "object-center" : "object-right"
        }`}
      />
      <div
        className="ipr-hero-ambient pointer-events-none absolute inset-0 hidden md:block"
        aria-hidden="true"
      />
      <div
        className="ipr-hero-scrim pointer-events-none absolute inset-0 hidden md:block"
        aria-hidden="true"
      />

      <div className="relative z-10 flex h-full flex-col justify-between gap-6 p-6 sm:p-8 md:flex-row md:items-center">
        <div className="max-w-lg md:w-[58%]">
          <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[#858585]">
            {eyebrow}
          </p>
          <h2 className="mt-2.5 text-[28px] font-semibold leading-[1.12] tracking-tight text-[#F5F5F5] sm:text-[34px]">
            {title}
            {italicTitle && (
              <>
                <br />
                <span className="ipr-editorial-serif font-normal text-[#F5F5F5]">
                  {italicTitle}
                </span>
              </>
            )}
          </h2>
          <p className="mt-3 max-w-md text-[13.5px] leading-relaxed text-[#A3A3A3]">
            {description}
          </p>

          {ctaContent && (
            <div className="mt-5">
              {actionTo ? (
                <Link to={actionTo} className="inline-flex">
                  {ctaContent}
                </Link>
              ) : (
                <button type="button" onClick={onAction} className="inline-flex">
                  {ctaContent}
                </button>
              )}
            </div>
          )}
        </div>

        {rightSlot && (
          <div className="hidden transition-transform duration-300 group-hover:-translate-y-0.5 md:flex md:justify-end md:pr-2">
            {rightSlot}
          </div>
        )}
      </div>
    </section>
  );
}
