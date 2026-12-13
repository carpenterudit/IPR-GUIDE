import { FormEvent, useState } from "react";
import { Loader2, Save, Send } from "lucide-react";
import type { Invention, InventionPayload } from "../types/api";

interface InventionFormProps {
  initial?: Invention;
  onSubmit: (payload: InventionPayload) => Promise<void>;
  onCancel: () => void;
  isSubmitting: boolean;
  errorMessage: string | null;
  submitLabel?: string;
}

const inputCls =
  "mt-1.5 block w-full rounded-xl border border-[#292929] bg-[#191919] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#737373] transition focus:border-[#525252] focus:bg-[#1D1D1D] focus:outline-none";

const labelCls = "block text-xs font-medium uppercase tracking-wider text-[#A3A3A3]";

export function InventionForm({
  initial,
  onSubmit,
  onCancel,
  isSubmitting,
  errorMessage,
  submitLabel = "Submit Invention",
}: InventionFormProps) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [technicalField, setTechnicalField] = useState(initial?.technical_field ?? "");
  const [problemStatement, setProblemStatement] = useState(initial?.problem_statement ?? "");
  const [proposedSolution, setProposedSolution] = useState(initial?.proposed_solution ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [keyFeaturesText, setKeyFeaturesText] = useState(
    (initial?.key_features ?? []).join("\n")
  );
  const [advantages, setAdvantages] = useState(initial?.advantages ?? "");
  const [existingTechnology, setExistingTechnology] = useState(
    initial?.existing_technology ?? ""
  );
  const [keywordsText, setKeywordsText] = useState((initial?.keywords ?? []).join(", "));
  const [primaryInventor, setPrimaryInventor] = useState(
    initial?.inventor_info?.primary_inventor ?? ""
  );
  const [coInventorsText, setCoInventorsText] = useState(
    (initial?.inventor_info?.co_inventors ?? []).join(", ")
  );
  const [contactEmail, setContactEmail] = useState(
    initial?.inventor_info?.contact_email ?? ""
  );
  const [affiliation, setAffiliation] = useState(
    initial?.inventor_info?.affiliation ?? ""
  );
  const [localError, setLocalError] = useState<string | null>(null);

  const buildPayload = (statusValue: "draft" | "submitted"): InventionPayload => {
    const features = keyFeaturesText
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    const keywords = keywordsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const coInventors = coInventorsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const hasInventorData =
      primaryInventor.trim() ||
      coInventors.length > 0 ||
      contactEmail.trim() ||
      affiliation.trim();

    return {
      title: title.trim(),
      technical_field: technicalField.trim() || null,
      problem_statement: problemStatement.trim() || null,
      proposed_solution: proposedSolution.trim() || null,
      description: description.trim() || null,
      key_features: features.length > 0 ? features : null,
      advantages: advantages.trim() || null,
      existing_technology: existingTechnology.trim() || null,
      keywords: keywords.length > 0 ? keywords : null,
      inventor_info: hasInventorData
        ? {
            primary_inventor: primaryInventor.trim() || null,
            co_inventors: coInventors,
            contact_email: contactEmail.trim() || null,
            affiliation: affiliation.trim() || null,
          }
        : null,
      status: statusValue,
    };
  };

  const handleAction = async (e: FormEvent, statusValue: "draft" | "submitted") => {
    e.preventDefault();
    setLocalError(null);
    if (title.trim().length < 3) {
      setLocalError("Invention title must be at least 3 characters.");
      return;
    }
    if (contactEmail.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(contactEmail.trim())) {
      setLocalError("Inventor contact email format is invalid.");
      return;
    }
    await onSubmit(buildPayload(statusValue));
  };

  const activeError = localError ?? errorMessage;

  return (
    <form className="space-y-7" onSubmit={(e) => void handleAction(e, "draft")}>
      {activeError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
        >
          {activeError}
        </div>
      )}

      {/* Section 01: Core Concept */}
      <section className="space-y-4">
        <div className="border-b border-[#242424] pb-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#C9A66B]">
            01 · Identification & Domain
          </p>
        </div>

        <div>
          <label htmlFor="inv-title" className={labelCls}>
            Invention Title <span className="text-rose-400">*</span>
          </label>
          <input
            id="inv-title"
            type="text"
            required
            minLength={3}
            maxLength={255}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Solar-Powered Edge Sensor Node for Soil Moisture Telemetry"
            className={inputCls}
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="inv-field" className={labelCls}>
              Technical Field
            </label>
            <input
              id="inv-field"
              type="text"
              maxLength={120}
              value={technicalField}
              onChange={(e) => setTechnicalField(e.target.value)}
              placeholder="e.g., Precision Agriculture / IoT"
              className={inputCls}
            />
          </div>
          <div>
            <label htmlFor="inv-keywords" className={labelCls}>
              Keywords (comma-separated)
            </label>
            <input
              id="inv-keywords"
              type="text"
              value={keywordsText}
              onChange={(e) => setKeywordsText(e.target.value)}
              placeholder="LoRaWAN, capacitive sensor, low power"
              className={inputCls}
            />
          </div>
        </div>
      </section>

      {/* Section 02: Technical Disclosure */}
      <section className="space-y-4">
        <div className="border-b border-[#242424] pb-2">
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#C9A66B]">
            02 · Technical Disclosure
          </p>
        </div>

        <div>
          <label htmlFor="inv-problem" className={labelCls}>
            Problem Statement
          </label>
          <textarea
            id="inv-problem"
            rows={3}
            value={problemStatement}
            onChange={(e) => setProblemStatement(e.target.value)}
            placeholder="What technical problem or limitation does this invention address?"
            className={inputCls}
          />
        </div>

        <div>
          <label htmlFor="inv-solution" className={labelCls}>
            Proposed Solution
          </label>
          <textarea
            id="inv-solution"
            rows={3}
            value={proposedSolution}
            onChange={(e) => setProposedSolution(e.target.value)}
            placeholder="Describe how your invention solves the problem technically."
            className={inputCls}
          />
        </div>

        <div>
          <label htmlFor="inv-desc" className={labelCls}>
            Technical Description
          </label>
          <textarea
            id="inv-desc"
            rows={5}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Architecture, components, operating parameters, workflow steps, or embodiments."
            className={inputCls}
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="inv-features" className={labelCls}>
              Key Technical Features (one per line)
            </label>
            <textarea
              id="inv-features"
              rows={4}
              value={keyFeaturesText}
              onChange={(e) => setKeyFeaturesText(e.target.value)}
              placeholder={"Adaptive sleep scheduler\nDual-frequency soil probe\nOn-device calibration"}
              className={inputCls}
            />
          </div>
          <div>
            <label htmlFor="inv-advantages" className={labelCls}>
              Technical Advantages
            </label>
            <textarea
              id="inv-advantages"
              rows={4}
              value={advantages}
              onChange={(e) => setAdvantages(e.target.value)}
              placeholder="Measurable improvements in power, accuracy, cost, or reliability."
              className={inputCls}
            />
          </div>
        </div>

        <div>
          <label htmlFor="inv-background" className={labelCls}>
            Existing Technology / Background Limitations
          </label>
          <textarea
            id="inv-background"
            rows={2}
            value={existingTechnology}
            onChange={(e) => setExistingTechnology(e.target.value)}
            placeholder="Known prior solutions and why they fall short."
            className={inputCls}
          />
        </div>
      </section>

      {/* Section 03: Inventor Attribution */}
      <fieldset className="rounded-xl border border-[#242424] bg-[#0D0D0D] p-4">
        <legend className="px-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#A3A3A3]">
          03 · Inventor Information (Optional)
        </legend>
        <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="inv-primary-inventor" className="block text-xs font-medium text-[#A3A3A3]">
              Primary Inventor
            </label>
            <input
              id="inv-primary-inventor"
              type="text"
              maxLength={120}
              value={primaryInventor}
              onChange={(e) => setPrimaryInventor(e.target.value)}
              className={inputCls}
            />
          </div>
          <div>
            <label htmlFor="inv-co-inventors" className="block text-xs font-medium text-[#A3A3A3]">
              Co-Inventors (comma-separated)
            </label>
            <input
              id="inv-co-inventors"
              type="text"
              value={coInventorsText}
              onChange={(e) => setCoInventorsText(e.target.value)}
              className={inputCls}
            />
          </div>
          <div>
            <label htmlFor="inv-contact-email" className="block text-xs font-medium text-[#A3A3A3]">
              Contact Email
            </label>
            <input
              id="inv-contact-email"
              type="email"
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              className={inputCls}
            />
          </div>
          <div>
            <label htmlFor="inv-affiliation" className="block text-xs font-medium text-[#A3A3A3]">
              Affiliation / Organization
            </label>
            <input
              id="inv-affiliation"
              type="text"
              maxLength={160}
              value={affiliation}
              onChange={(e) => setAffiliation(e.target.value)}
              className={inputCls}
            />
          </div>
        </div>
      </fieldset>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-[#242424] pt-5">
        <button
          type="button"
          onClick={onCancel}
          disabled={isSubmitting}
          className="rounded-xl border border-[#292929] bg-[#171717] px-4 py-2.5 text-sm font-medium text-[#D4D4D4] transition hover:border-[#333333] hover:bg-[#202020] hover:text-[#F5F5F5]"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex items-center gap-2 rounded-xl border border-[#333333] bg-[#171717] px-4 py-2.5 text-sm font-medium text-[#F5F5F5] transition hover:bg-[#202020] disabled:opacity-50"
        >
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4 text-[#A3A3A3]" />}
          Save as Draft
        </button>
        <button
          type="button"
          disabled={isSubmitting}
          onClick={(e) => void handleAction(e, "submitted")}
          className="ipr-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold disabled:opacity-50"
        >
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          {submitLabel}
        </button>
      </div>
    </form>
  );
}
