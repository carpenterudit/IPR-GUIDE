import { FormEvent, useState } from "react";
import { Loader2, Save, Send } from "lucide-react";
import { Invention, InventionPayload } from "../types/api";

interface InventionFormProps {
  initial?: Invention;
  isSubmitting: boolean;
  errorMessage: string | null;
  submitLabel?: string;
  onSubmit: (payload: InventionPayload) => Promise<void>;
  onCancel: () => void;
}

export function InventionForm({
  initial,
  isSubmitting,
  errorMessage,
  onSubmit,
  onCancel,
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
      primaryInventor.trim() || coInventors.length > 0 || contactEmail.trim() || affiliation.trim();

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
    await onSubmit(buildPayload(statusValue));
  };

  const activeError = localError ?? errorMessage;

  return (
    <form className="space-y-6" onSubmit={(e) => void handleAction(e, "draft")}>
      {activeError && (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {activeError}
        </div>
      )}

      <div className="grid gap-5 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="inv-title" className="block text-sm font-medium text-slate-700">
            Invention Title <span className="text-rose-600">*</span>
          </label>
          <input
            id="inv-title"
            type="text"
            required
            maxLength={250}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Solar-Powered Edge Sensor Node for Soil Moisture Telemetry"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          />
        </div>

        <div>
          <label htmlFor="inv-field" className="block text-sm font-medium text-slate-700">
            Technical Field
          </label>
          <input
            id="inv-field"
            type="text"
            maxLength={120}
            value={technicalField}
            onChange={(e) => setTechnicalField(e.target.value)}
            placeholder="e.g., Precision Agriculture / IoT"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          />
        </div>

        <div>
          <label htmlFor="inv-keywords" className="block text-sm font-medium text-slate-700">
            Keywords (comma-separated)
          </label>
          <input
            id="inv-keywords"
            type="text"
            value={keywordsText}
            onChange={(e) => setKeywordsText(e.target.value)}
            placeholder="LoRaWAN, capacitive sensor, low power"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          />
        </div>
      </div>

      <div>
        <label htmlFor="inv-problem" className="block text-sm font-medium text-slate-700">
          Problem Statement
        </label>
        <textarea
          id="inv-problem"
          rows={3}
          maxLength={10000}
          value={problemStatement}
          onChange={(e) => setProblemStatement(e.target.value)}
          placeholder="What technical problem or limitation does this invention address?"
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <div>
        <label htmlFor="inv-solution" className="block text-sm font-medium text-slate-700">
          Proposed Solution
        </label>
        <textarea
          id="inv-solution"
          rows={4}
          maxLength={15000}
          value={proposedSolution}
          onChange={(e) => setProposedSolution(e.target.value)}
          placeholder="Describe how your invention solves the problem technically."
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <div>
        <label htmlFor="inv-desc" className="block text-sm font-medium text-slate-700">
          Detailed Description
        </label>
        <textarea
          id="inv-desc"
          rows={5}
          maxLength={50000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Architecture, components, operating parameters, workflow steps, or embodiments."
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <label htmlFor="inv-features" className="block text-sm font-medium text-slate-700">
            Key Features (one per line)
          </label>
          <textarea
            id="inv-features"
            rows={4}
            value={keyFeaturesText}
            onChange={(e) => setKeyFeaturesText(e.target.value)}
            placeholder={"Adaptive sleep scheduler\nDual-frequency soil probe\nOn-device calibration"}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          />
        </div>

        <div>
          <label htmlFor="inv-advantages" className="block text-sm font-medium text-slate-700">
            Technical Advantages
          </label>
          <textarea
            id="inv-advantages"
            rows={4}
            maxLength={10000}
            value={advantages}
            onChange={(e) => setAdvantages(e.target.value)}
            placeholder="Measurable improvements in power, accuracy, cost, or reliability."
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
          />
        </div>
      </div>

      <div>
        <label htmlFor="inv-background" className="block text-sm font-medium text-slate-700">
          Existing Technology / Background
        </label>
        <textarea
          id="inv-background"
          rows={3}
          maxLength={15000}
          value={existingTechnology}
          onChange={(e) => setExistingTechnology(e.target.value)}
          placeholder="Known prior solutions and why they fall short."
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200"
        />
      </div>

      <fieldset className="rounded-lg border border-slate-200 bg-slate-50/70 p-4">
        <legend className="px-1 text-xs font-semibold uppercase tracking-wide text-slate-600">
          Inventor Information (Optional)
        </legend>
        <div className="mt-2 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="inv-primary-inventor" className="block text-xs font-medium text-slate-700">
              Primary Inventor
            </label>
            <input
              id="inv-primary-inventor"
              type="text"
              maxLength={120}
              value={primaryInventor}
              onChange={(e) => setPrimaryInventor(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label htmlFor="inv-co-inventors" className="block text-xs font-medium text-slate-700">
              Co-Inventors (comma-separated)
            </label>
            <input
              id="inv-co-inventors"
              type="text"
              value={coInventorsText}
              onChange={(e) => setCoInventorsText(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label htmlFor="inv-contact-email" className="block text-xs font-medium text-slate-700">
              Contact Email
            </label>
            <input
              id="inv-contact-email"
              type="email"
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
          <div>
            <label htmlFor="inv-affiliation" className="block text-xs font-medium text-slate-700">
              Affiliation / Organization
            </label>
            <input
              id="inv-affiliation"
              type="text"
              maxLength={160}
              value={affiliation}
              onChange={(e) => setAffiliation(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
          </div>
        </div>
      </fieldset>

      <div className="flex flex-wrap items-center justify-end gap-3 border-t border-slate-200 pt-4">
        <button
          type="button"
          onClick={onCancel}
          disabled={isSubmitting}
          className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex items-center gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
        >
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          Save as Draft
        </button>
        <button
          type="button"
          disabled={isSubmitting}
          onClick={(e) => void handleAction(e, "submitted")}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
          Submit Invention
        </button>
      </div>
    </form>
  );
}
