"""ReportLab Platypus section builders for Sections A-K of the IPR Preliminary Research Report (M7)."""

from __future__ import annotations

from typing import Any

from reportlab.lib import colors
from reportlab.lib.styles import StyleSheet1
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.comparison import SIMILARITY_SCORE_DISCLAIMER
from app.schemas.report import REPORT_LEGAL_DISCLAIMER
from app.services.report.report_data_service import ReportDataBundle
from app.services.report.report_helpers import (
    escape_pdf_text,
    truncate_for_pdf,
    wrap_long_url_html,
)
from app.services.report.report_styles import (
    COLOR_ACCENT,
    COLOR_ACCENT_SOFT,
    COLOR_BG_SUBTLE,
    COLOR_BORDER,
    COLOR_PRIMARY,
    COLOR_WARN_BG,
    COLOR_WARN_BORDER,
)

# Total usable width inside A4 (210mm) with 16mm left/right margins (~504 pt)
CONTENT_WIDTH = 176 * mm


def _styled_table(
    rows: list[list[Any]],
    col_widths: list[float],
    has_header: bool = True,
) -> Table:
    tbl = Table(
        rows,
        colWidths=col_widths,
        repeatRows=1 if has_header else 0,
        splitByRow=1,
        hAlign="LEFT",
    )
    cmds: list[Any] = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
    ]
    if has_header:
        cmds.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_PRIMARY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_BG_SUBTLE]),
            ]
        )
    else:
        cmds.append(("ROWBACKGROUNDS", (0, 0), (-1, -1), [COLOR_BG_SUBTLE, colors.white]))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def _callout_box(
    title: str,
    body_html: str,
    styles: StyleSheet1,
    bg_color: Any = COLOR_WARN_BG,
    border_color: Any = COLOR_WARN_BORDER,
    text_style_name: str = "DisclaimerBody",
) -> Table:
    content = Paragraph(f"<b>{escape_pdf_text(title)}</b><br/>{body_html}", styles[text_style_name])
    box = Table([[content]], colWidths=[CONTENT_WIDTH], hAlign="LEFT")
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                ("BOX", (0, 0), (-1, -1), 0.8, border_color),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return box


def _section_divider(title: str, styles: StyleSheet1) -> list[Any]:
    return [
        Paragraph(escape_pdf_text(title), styles["SectionHeading"]),
        HRFlowable(
            width="100%",
            thickness=0.8,
            color=COLOR_ACCENT,
            spaceBefore=1,
            spaceAfter=6,
        ),
    ]


def build_all_report_flowables(
    bundle: ReportDataBundle,
    styles: StyleSheet1,
) -> list[Any]:
    """Assemble Platypus flowables covering Cover Page, TOC, and Sections B through K."""
    flowables: list[Any] = []
    inv = bundle.invention
    av = bundle.availability
    ts_str = bundle.generated_at.strftime("%Y-%m-%d %H:%M UTC")

    # =========================================================================
    # A. COVER PAGE
    # =========================================================================
    flowables.append(Spacer(1, 14 * mm))
    flowables.append(
        Paragraph("IPR GUIDE · PRELIMINARY RESEARCH REPORT", styles["CoverBrand"])
    )
    flowables.append(
        Paragraph(
            "Intellectual Property Preliminary Research &amp; Documentation Dossier",
            styles["CoverTitle"],
        )
    )
    flowables.append(
        Paragraph(escape_pdf_text(inv.title), styles["CoverSubtitle"])
    )
    flowables.append(
        HRFlowable(width="100%", thickness=1.5, color=COLOR_ACCENT, spaceAfter=14)
    )

    cover_rows = [
        [Paragraph("<b>Field</b>", styles["TableHeader"]), Paragraph("<b>Value</b>", styles["TableHeader"])],
        [Paragraph("Report ID", styles["TableCell"]), Paragraph(escape_pdf_text(str(bundle.report_id)), styles["TableCell"])],
        [Paragraph("Report Title", styles["TableCell"]), Paragraph(escape_pdf_text(bundle.report_title), styles["TableCell"])],
        [Paragraph("Invention Title", styles["TableCell"]), Paragraph(escape_pdf_text(inv.title), styles["TableCell"])],
        [Paragraph("Technical Field", styles["TableCell"]), Paragraph(escape_pdf_text(inv.technical_field, "Not specified"), styles["TableCell"])],
        [Paragraph("Prepared For", styles["TableCell"]), Paragraph(escape_pdf_text(f"{bundle.owner_name} ({bundle.owner_email})"), styles["TableCell"])],
        [Paragraph("Generated Date &amp; Time", styles["TableCell"]), Paragraph(escape_pdf_text(ts_str), styles["TableCell"])],
        [Paragraph("Report Version", styles["TableCell"]), Paragraph(f"v{bundle.report_version}", styles["TableCell"])],
        [Paragraph("Confidentiality", styles["TableCell"]), Paragraph(escape_pdf_text(bundle.confidentiality_label), styles["TableCell"])],
    ]
    flowables.append(_styled_table(cover_rows, [48 * mm, 128 * mm], has_header=True))
    flowables.append(Spacer(1, 12 * mm))
    flowables.append(
        _callout_box(
            "PRELIMINARY RESEARCH NOTICE (NOT LEGAL ADVICE)",
            escape_pdf_text(REPORT_LEGAL_DISCLAIMER),
            styles,
        )
    )
    flowables.append(PageBreak())

    # =========================================================================
    # TABLE OF CONTENTS / SECTION AVAILABILITY OVERVIEW
    # =========================================================================
    flowables.extend(_section_divider("Contents & Included Stages Overview", styles))
    toc_rows = [
        [
            Paragraph("<b>Section</b>", styles["TableHeader"]),
            Paragraph("<b>Content Scope</b>", styles["TableHeader"]),
            Paragraph("<b>Data Status</b>", styles["TableHeader"]),
        ],
        [Paragraph("B. Executive Summary", styles["TableCell"]), Paragraph("Overview, problem, solution, components", styles["TableCell"]), Paragraph("Included", styles["TableCell"])],
        [Paragraph("C. Invention Details", styles["TableCell"]), Paragraph(f"User submission &amp; {av.documents_count} uploaded document(s)", styles["TableCell"]), Paragraph("Included", styles["TableCell"])],
        [Paragraph("D. AI Feature Analysis", styles["TableCell"]), Paragraph(f"{len(bundle.extracted_features)} extracted feature(s)", styles["TableCell"]), Paragraph("Included" if av.ai_feature_analysis else "Not performed", styles["TableCell"])],
        [Paragraph("E. Prior-Art Discovery", styles["TableCell"]), Paragraph(f"{len(bundle.sources)} retrieved source record(s)", styles["TableCell"]), Paragraph("Included" if av.prior_art_discovery else "Not performed", styles["TableCell"])],
        [Paragraph("F. Similarity Comparison", styles["TableCell"]), Paragraph(f"{len(bundle.comparisons)} source comparison(s)", styles["TableCell"]), Paragraph("Included" if av.similarity_comparison else "Not performed", styles["TableCell"])],
        [Paragraph("G. Technical Gaps", styles["TableCell"]), Paragraph(f"{len(bundle.gaps)} documentation gap(s)", styles["TableCell"]), Paragraph("Included" if av.technical_gaps else "Not available", styles["TableCell"])],
        [Paragraph("H. Recommendations", styles["TableCell"]), Paragraph(f"{len(bundle.recommendations)} practical recommendation(s)", styles["TableCell"]), Paragraph("Included" if av.recommendations else "Not available", styles["TableCell"])],
        [Paragraph("I. Methodology &amp; Limitations", styles["TableCell"]), Paragraph("Algorithms, providers, data provenance", styles["TableCell"]), Paragraph("Included", styles["TableCell"])],
        [Paragraph("J. References", styles["TableCell"]), Paragraph("Verified source citations &amp; links", styles["TableCell"]), Paragraph(f"{len(bundle.sources)} reference(s)" if bundle.sources else "None available", styles["TableCell"])],
        [Paragraph("K. Legal Disclaimer", styles["TableCell"]), Paragraph("Mandatory scope &amp; legal boundaries", styles["TableCell"]), Paragraph("Included", styles["TableCell"])],
    ]
    flowables.append(_styled_table(toc_rows, [48 * mm, 88 * mm, 40 * mm], has_header=True))

    # =========================================================================
    # B. EXECUTIVE SUMMARY
    # =========================================================================
    flowables.extend(_section_divider("B. Executive Summary", styles))
    structured: dict[str, Any] = (
        dict(bundle.analysis.structured_extraction or {})
        if bundle.analysis and bundle.analysis.structured_extraction
        else {}
    )
    exec_overview = (
        bundle.analysis.ai_summary
        if bundle.analysis and bundle.analysis.ai_summary
        else (inv.proposed_solution or inv.description or "No narrative summary available.")
    )
    flowables.append(
        Paragraph(
            f"<b>Invention Overview ({'AI / Fallback Summary' if bundle.analysis and bundle.analysis.ai_summary else 'User Submission'}):</b> "
            + escape_pdf_text(truncate_for_pdf(exec_overview, 1800)),
            styles["Body"],
        )
    )
    flowables.append(
        Paragraph(
            f"<b>Technical Problem:</b> {escape_pdf_text(truncate_for_pdf(inv.problem_statement, 1200, 'Not provided'))}",
            styles["Body"],
        )
    )
    flowables.append(
        Paragraph(
            f"<b>Proposed Solution:</b> {escape_pdf_text(truncate_for_pdf(inv.proposed_solution, 1200, 'Not provided'))}",
            styles["Body"],
        )
    )
    components = list(structured.get("components_and_functions") or [])
    if components:
        comp_names = ", ".join(
            str(c.get("component_name", "")).strip()
            for c in components[:8]
            if isinstance(c, dict) and c.get("component_name")
        )
        if comp_names:
            flowables.append(
                Paragraph(
                    f"<b>Key Identified Components:</b> {escape_pdf_text(comp_names)}",
                    styles["Body"],
                )
            )
    elif inv.key_features:
        flowables.append(
            Paragraph(
                f"<b>User-Listed Key Features:</b> {escape_pdf_text('; '.join(str(x) for x in inv.key_features[:6]))}",
                styles["Body"],
            )
        )

    top_comp_text = (
        f"Top algorithmic similarity estimate: {bundle.comparisons[0].model_estimate_percent}% ({bundle.comparisons[0].similarity_band}) — Algorithmic Estimate Only."
        if bundle.comparisons
        else "Similarity comparison stage not performed or no sources compared."
    )
    flowables.append(
        Paragraph(
            f"<b>Analysis Stage Status:</b> Features={'Completed' if av.ai_feature_analysis else 'Not performed'}; "
            f"Prior-Art Discovery={'Completed' if av.prior_art_discovery else 'Not performed'} ({len(bundle.sources)} sources); "
            f"Gaps={len(bundle.gaps)}; Recommendations={len(bundle.recommendations)}. {escape_pdf_text(top_comp_text)}",
            styles["Body"],
        )
    )

    # =========================================================================
    # C. INVENTION DETAILS (USER-PROVIDED CLEARLY DISTINGUISHED)
    # =========================================================================
    flowables.extend(_section_divider("C. Invention Details (User-Provided Record)", styles))
    flowables.append(
        Paragraph(
            "All fields below reflect information directly submitted by the user and uploaded documents, distinct from AI-generated analysis.",
            styles["MutedNote"],
        )
    )
    details_rows = [
        [Paragraph("<b>Submission Field</b>", styles["TableHeader"]), Paragraph("<b>User-Provided Content</b>", styles["TableHeader"])],
        [Paragraph("Title", styles["TableCell"]), Paragraph(escape_pdf_text(inv.title), styles["TableCell"])],
        [Paragraph("Technical Field", styles["TableCell"]), Paragraph(escape_pdf_text(inv.technical_field, "Not specified"), styles["TableCell"])],
        [Paragraph("Submission Status", styles["TableCell"]), Paragraph(escape_pdf_text(inv.status), styles["TableCell"])],
        [Paragraph("Keywords", styles["TableCell"]), Paragraph(escape_pdf_text(", ".join(str(k) for k in (inv.keywords or [])) or "None listed"), styles["TableCell"])],
        [Paragraph("Key Features", styles["TableCell"]), Paragraph(escape_pdf_text(" | ".join(str(f) for f in (inv.key_features or [])) or "None listed"), styles["TableCell"])],
        [Paragraph("Advantages", styles["TableCell"]), Paragraph(escape_pdf_text(truncate_for_pdf(inv.advantages, 1500, "Not provided")), styles["TableCell"])],
        [Paragraph("Existing Technology", styles["TableCell"]), Paragraph(escape_pdf_text(truncate_for_pdf(inv.existing_technology, 1500, "Not provided")), styles["TableCell"])],
    ]
    flowables.append(_styled_table(details_rows, [44 * mm, 132 * mm], has_header=True))
    flowables.append(Spacer(1, 5))
    flowables.append(Paragraph("Detailed Description (User-Provided):", styles["SubsectionHeading"]))
    flowables.append(
        Paragraph(
            escape_pdf_text(truncate_for_pdf(inv.description, 10000, "Not provided")),
            styles["Body"],
        )
    )

    if bundle.documents:
        flowables.append(Paragraph("Attached Submission Documents:", styles["SubsectionHeading"]))
        doc_rows = [
            [
                Paragraph("<b>Filename</b>", styles["TableHeader"]),
                Paragraph("<b>Type</b>", styles["TableHeader"]),
                Paragraph("<b>Status</b>", styles["TableHeader"]),
                Paragraph("<b>SHA-256 (Prefix)</b>", styles["TableHeader"]),
            ]
        ]
        for doc in bundle.documents:
            doc_rows.append(
                [
                    Paragraph(escape_pdf_text(doc.file_name), styles["TableCell"]),
                    Paragraph(escape_pdf_text(doc.file_type.upper()), styles["TableCell"]),
                    Paragraph(escape_pdf_text(doc.extraction_status), styles["TableCell"]),
                    Paragraph(escape_pdf_text((doc.sha256_checksum or "")[:16] + "..."), styles["TableCell"]),
                ]
            )
        flowables.append(_styled_table(doc_rows, [74 * mm, 24 * mm, 32 * mm, 46 * mm], has_header=True))

    # =========================================================================
    # D. AI FEATURE ANALYSIS
    # =========================================================================
    flowables.extend(_section_divider("D. AI / NLP Technical Feature Analysis", styles))
    if bundle.analysis is None:
        flowables.append(
            _callout_box(
                "AI Feature Analysis Not Performed",
                "Feature extraction has not been executed for this invention yet. No AI observations were invented.",
                styles,
                bg_color=COLOR_BG_SUBTLE,
                border_color=COLOR_BORDER,
                text_style_name="MutedNote",
            )
        )
    else:
        an = bundle.analysis
        meta_line = (
            f"<b>Extraction Method:</b> {escape_pdf_text(an.extraction_method or 'deterministic')} | "
            f"<b>Provider:</b> {escape_pdf_text(an.llm_provider_used or 'deterministic')} | "
            f"<b>Fallback Used:</b> {'Yes' if an.is_fallback else 'No'} | "
            f"<b>Completeness Estimate:</b> {an.completeness_score if an.completeness_score is not None else 'N/A'}%"
        )
        flowables.append(Paragraph(meta_line, styles["Body"]))
        flowables.append(
            Paragraph(
                "Note: Extracted features marked without verbatim source quotes represent unverified model or heuristic observations and must be reviewed by the inventor.",
                styles["MutedNote"],
            )
        )
        if an.warnings:
            flowables.append(
                Paragraph(
                    "<b>Extraction Warnings:</b> " + escape_pdf_text("; ".join(str(w) for w in an.warnings)),
                    styles["MutedNote"],
                )
            )
        if bundle.extracted_features:
            feat_rows = [
                [
                    Paragraph("<b>Code</b>", styles["TableHeader"]),
                    Paragraph("<b>Feature &amp; Category</b>", styles["TableHeader"]),
                    Paragraph("<b>Technical Description &amp; Grounded Evidence</b>", styles["TableHeader"]),
                    Paragraph("<b>Conf. / Method</b>", styles["TableHeader"]),
                ]
            ]
            for feat in bundle.extracted_features:
                desc_html = escape_pdf_text(truncate_for_pdf(feat.feature_text, 900))
                if feat.evidence_text:
                    desc_html += (
                        f"<br/><i>Evidence ({escape_pdf_text(feat.source_reference or 'Submission')}): "
                        f"&ldquo;{escape_pdf_text(truncate_for_pdf(feat.evidence_text, 350))}&rdquo;</i>"
                    )
                else:
                    desc_html += "<br/><i>No verbatim source quote matched (unverified observation).</i>"
                feat_rows.append(
                    [
                        Paragraph(escape_pdf_text(feat.feature_code), styles["TableCell"]),
                        Paragraph(
                            f"<b>{escape_pdf_text(feat.feature_name)}</b><br/>{escape_pdf_text(feat.feature_type.replace('_', ' '))}",
                            styles["TableCell"],
                        ),
                        Paragraph(desc_html, styles["TableCell"]),
                        Paragraph(
                            f"{round((feat.confidence_score or 0.0) * 100)}%<br/>{escape_pdf_text(feat.extraction_method)}",
                            styles["TableCell"],
                        ),
                    ]
                )
            flowables.append(_styled_table(feat_rows, [16 * mm, 44 * mm, 92 * mm, 24 * mm], has_header=True))
        else:
            flowables.append(Paragraph("No extracted technical features recorded.", styles["MutedNote"]))

    # =========================================================================
    # E. PRIOR-ART DISCOVERY
    # =========================================================================
    flowables.extend(_section_divider("E. Prior-Art Discovery Results", styles))
    if bundle.search_run is None:
        flowables.append(
            _callout_box(
                "Prior-Art Discovery Not Performed",
                "External patent and academic search has not been executed for this invention yet.",
                styles,
                bg_color=COLOR_BG_SUBTLE,
                border_color=COLOR_BORDER,
                text_style_name="MutedNote",
            )
        )
    else:
        sr = bundle.search_run
        sr_date = (sr.completed_at or sr.created_at).strftime("%Y-%m-%d %H:%M UTC")
        flowables.append(
            Paragraph(
                f"<b>Search Date:</b> {escape_pdf_text(sr_date)} | "
                f"<b>Status:</b> {escape_pdf_text(sr.status)} | "
                f"<b>Sources Discovered:</b> {len(bundle.sources)} (total recorded: {sr.total_sources_found})",
                styles["Body"],
            )
        )
        queries = dict(sr.generated_queries or {})
        if queries.get("primary_query"):
            q_parts = [f"Primary: {queries.get('primary_query')}"]
            if queries.get("keyword_combination_queries"):
                q_parts.append(
                    "Keyword Combos: " + "; ".join(str(q) for q in (queries.get("keyword_combination_queries") or [])[:3])
                )
            flowables.append(
                Paragraph(
                    f"<b>Search Queries Used:</b> {escape_pdf_text(' | '.join(q_parts))}",
                    styles["Body"],
                )
            )

        if bundle.provider_runs:
            prov_rows = [
                [
                    Paragraph("<b>Provider</b>", styles["TableHeader"]),
                    Paragraph("<b>Status</b>", styles["TableHeader"]),
                    Paragraph("<b>Results</b>", styles["TableHeader"]),
                    Paragraph("<b>Notes / Query</b>", styles["TableHeader"]),
                ]
            ]
            for pr in bundle.provider_runs:
                prov_rows.append(
                    [
                        Paragraph(escape_pdf_text(pr.provider_key), styles["TableCell"]),
                        Paragraph(escape_pdf_text(pr.status), styles["TableCell"]),
                        Paragraph(str(pr.results_count), styles["TableCell"]),
                        Paragraph(escape_pdf_text(pr.error_detail or pr.query_used or "OK"), styles["TableCell"]),
                    ]
                )
            flowables.append(_styled_table(prov_rows, [38 * mm, 28 * mm, 18 * mm, 92 * mm], has_header=True))
            flowables.append(Spacer(1, 5))

        if bundle.sources:
            src_rows = [
                [
                    Paragraph("<b>#</b>", styles["TableHeader"]),
                    Paragraph("<b>Title &amp; Verified Metadata</b>", styles["TableHeader"]),
                    Paragraph("<b>Provider</b>", styles["TableHeader"]),
                    Paragraph("<b>Relevance (Est.)</b>", styles["TableHeader"]),
                ]
            ]
            for idx, src in enumerate(bundle.sources, start=1):
                authors_str = ", ".join(src.authors[:4]) + (" et al." if len(src.authors) > 4 else "")
                meta_lines = [f"<b>{escape_pdf_text(truncate_for_pdf(src.title, 280))}</b>"]
                meta_lines.append(
                    f"Authors/Assignees: {escape_pdf_text(authors_str or 'Not provided')} | "
                    f"Date: {escape_pdf_text(src.publication_date or 'Not provided')}"
                )
                id_ref = src.doi or src.publication_number or "Not provided"
                meta_lines.append(f"DOI / Pub #: {escape_pdf_text(id_ref)}")
                if bundle.options.include_appendix_urls and src.source_url:
                    meta_lines.append(f"URL: {wrap_long_url_html(src.source_url)}")
                if src.score_explanation:
                    meta_lines.append(
                        f"<i>Relevance Rationale: {escape_pdf_text(truncate_for_pdf(src.score_explanation, 260))}</i>"
                    )
                rel_txt = (
                    f"{src.relevance_percent}% ({src.relevance_band})"
                    if src.relevance_percent is not None
                    else "N/A"
                )
                prov_lbl = f"{src.provider}{' (Demo Data)' if src.is_demo_data else ''}"
                src_rows.append(
                    [
                        Paragraph(str(src.rank_order or idx), styles["TableCell"]),
                        Paragraph("<br/>".join(meta_lines), styles["TableCell"]),
                        Paragraph(escape_pdf_text(prov_lbl), styles["TableCell"]),
                        Paragraph(escape_pdf_text(rel_txt), styles["TableCell"]),
                    ]
                )
            flowables.append(_styled_table(src_rows, [12 * mm, 106 * mm, 32 * mm, 26 * mm], has_header=True))

    # =========================================================================
    # F. SIMILARITY COMPARISON
    # =========================================================================
    flowables.extend(_section_divider("F. Semantic Similarity & Feature Comparison", styles))
    flowables.append(
        _callout_box(
            "Model / Algorithmic Similarity Estimate — Not a Legal Determination",
            escape_pdf_text(SIMILARITY_SCORE_DISCLAIMER),
            styles,
        )
    )
    flowables.append(Spacer(1, 4))
    if not bundle.comparisons:
        flowables.append(
            Paragraph(
                "Similarity comparison has not been performed yet, or no discovered source documents were available to compare.",
                styles["MutedNote"],
            )
        )
    else:
        for comp in bundle.comparisons:
            src_title = comp.source_document.title if comp.source_document else "Unknown Source"
            src_prov = comp.source_document.source_provider if comp.source_document else "unknown"
            header_p = Paragraph(
                f"Rank #{comp.rank_order}: {escape_pdf_text(truncate_for_pdf(src_title, 220))} "
                f"({escape_pdf_text(src_prov)})",
                styles["SubsectionHeading"],
            )
            score_line = Paragraph(
                f"<b>Model / Algorithmic Similarity Estimate — Not a Legal Determination:</b> "
                f"<b>{comp.model_estimate_percent}% ({escape_pdf_text(comp.similarity_band)})</b> | "
                f"Method: {escape_pdf_text(comp.comparison_method)} ({escape_pdf_text(comp.provider_used or 'deterministic')}) | "
                f"Confidence: {escape_pdf_text(comp.confidence_indicator)}",
                styles["Body"],
            )
            findings_p = Paragraph(
                f"<b>Comparison Explanation:</b> {escape_pdf_text(truncate_for_pdf(comp.findings, 1500))}",
                styles["Body"],
            )
            sub_items: list[Any] = [KeepTogether([header_p, score_line]), findings_p]

            feat_matches = list(comp.matched_features or [])
            if feat_matches:
                fm_rows = [
                    [
                        Paragraph("<b>Feature</b>", styles["TableHeader"]),
                        Paragraph("<b>Status</b>", styles["TableHeader"]),
                        Paragraph("<b>Score (Est.)</b>", styles["TableHeader"]),
                        Paragraph("<b>Explanation &amp; Verified Evidence</b>", styles["TableHeader"]),
                    ]
                ]
                for fm in feat_matches[:12]:
                    ev_txt = fm.get("source_evidence")
                    exp_html = escape_pdf_text(str(fm.get("explanation", "")))
                    if ev_txt:
                        exp_html += f"<br/><i>Evidence: &ldquo;{escape_pdf_text(truncate_for_pdf(str(ev_txt), 240))}&rdquo;</i>"
                    fm_rows.append(
                        [
                            Paragraph(
                                f"{escape_pdf_text(fm.get('feature_code'))}: {escape_pdf_text(fm.get('feature_name'))}",
                                styles["TableCell"],
                            ),
                            Paragraph(escape_pdf_text(str(fm.get("overlap_status", "")).replace("_", " ")), styles["TableCell"]),
                            Paragraph(f"{round(float(fm.get('similarity_score', 0.0)) * 100)}%", styles["TableCell"]),
                            Paragraph(exp_html, styles["TableCell"]),
                        ]
                    )
                sub_items.append(_styled_table(fm_rows, [40 * mm, 30 * mm, 20 * mm, 86 * mm], has_header=True))

            diffs = list(comp.differences or [])
            if diffs:
                sub_items.append(
                    Paragraph(
                        "<b>Differing / Unmatched Technical Aspects:</b> "
                        + escape_pdf_text("; ".join(str(d) for d in diffs[:6])),
                        styles["Body"],
                    )
                )

            flowables.extend(sub_items)
            flowables.append(Spacer(1, 5))

    # =========================================================================
    # G. TECHNICAL DOCUMENTATION GAPS
    # =========================================================================
    flowables.extend(_section_divider("G. Technical Documentation Gaps", styles))
    flowables.append(
        Paragraph(
            "Note: Identified gaps highlight incomplete or unclear technical documentation for follow-up research. Missing details do NOT prove an invention lacks legal novelty.",
            styles["MutedNote"],
        )
    )
    if not bundle.gaps:
        flowables.append(
            Paragraph(
                "No documentation gaps recorded (run Comparison &amp; Gap Detection to populate this section).",
                styles["MutedNote"],
            )
        )
    else:
        gap_rows = [
            [
                Paragraph("<b>Severity</b>", styles["TableHeader"]),
                Paragraph("<b>Gap Title &amp; Description</b>", styles["TableHeader"]),
                Paragraph("<b>Related Feature / Basis</b>", styles["TableHeader"]),
                Paragraph("<b>Method</b>", styles["TableHeader"]),
            ]
        ]
        for gap in bundle.gaps:
            body_html = f"<b>{escape_pdf_text(gap.title)}</b><br/>{escape_pdf_text(truncate_for_pdf(gap.description, 600))}"
            if gap.suggested_clarification_question:
                body_html += (
                    f"<br/><i>Clarification Question: {escape_pdf_text(truncate_for_pdf(gap.suggested_clarification_question, 300))}</i>"
                )
            basis_html = escape_pdf_text(gap.related_feature or "General")
            if gap.evidence_or_reason:
                basis_html += f"<br/>Basis: {escape_pdf_text(truncate_for_pdf(gap.evidence_or_reason, 220))}"
            gap_rows.append(
                [
                    Paragraph(escape_pdf_text(gap.severity.upper()), styles["TableCell"]),
                    Paragraph(body_html, styles["TableCell"]),
                    Paragraph(basis_html, styles["TableCell"]),
                    Paragraph(escape_pdf_text(gap.detection_method), styles["TableCell"]),
                ]
            )
        flowables.append(_styled_table(gap_rows, [20 * mm, 88 * mm, 46 * mm, 22 * mm], has_header=True))

    # =========================================================================
    # H. RECOMMENDATIONS
    # =========================================================================
    flowables.extend(_section_divider("H. Practical Documentation & Research Recommendations", styles))
    if not bundle.recommendations:
        flowables.append(
            Paragraph(
                "No recommendations recorded yet (not available until gap/comparison analysis is executed).",
                styles["MutedNote"],
            )
        )
    else:
        rec_rows = [
            [
                Paragraph("<b>Priority</b>", styles["TableHeader"]),
                Paragraph("<b>Recommendation &amp; Details</b>", styles["TableHeader"]),
                Paragraph("<b>Source</b>", styles["TableHeader"]),
            ]
        ]
        for rec in bundle.recommendations:
            src_label = "AI-Generated (Non-Legal)" if rec.is_ai_generated else "Deterministic Rule-Based"
            rec_html = (
                f"<b>{escape_pdf_text(rec.title)}</b> [{escape_pdf_text(rec.recommendation_type.replace('_', ' '))}]<br/>"
                f"{escape_pdf_text(truncate_for_pdf(rec.description, 700))}"
            )
            if rec.grounded_in_sources:
                rec_html += "<br/><i>References: " + escape_pdf_text(", ".join(str(x) for x in rec.grounded_in_sources[:4])) + "</i>"
            rec_rows.append(
                [
                    Paragraph(escape_pdf_text(rec.priority.upper()), styles["TableCell"]),
                    Paragraph(rec_html, styles["TableCell"]),
                    Paragraph(escape_pdf_text(src_label), styles["TableCell"]),
                ]
            )
        flowables.append(_styled_table(rec_rows, [22 * mm, 120 * mm, 34 * mm], has_header=True))

    # =========================================================================
    # I. METHODOLOGY AND LIMITATIONS
    # =========================================================================
    flowables.extend(_section_divider("I. Methodology, Provenance & Limitations", styles))
    prov_matrix = [
        [
            Paragraph("<b>Information Category</b>", styles["TableHeader"]),
            Paragraph("<b>Origin in IPR Guide</b>", styles["TableHeader"]),
            Paragraph("<b>Key Limitations</b>", styles["TableHeader"]),
        ],
        [
            Paragraph("User-Provided Information", styles["TableCell"]),
            Paragraph("Invention form fields and uploaded PDF/DOCX/TXT extracted text.", styles["TableCell"]),
            Paragraph("Completeness depends on user disclosure detail and text-extraction quality.", styles["TableCell"]),
        ],
        [
            Paragraph("Verified Source Metadata", styles["TableCell"]),
            Paragraph("External APIs (OpenAlex, Crossref, arXiv) or clearly labeled Demo Patent Corpus.", styles["TableCell"]),
            Paragraph("Coverage reflects configured APIs and available abstracts; full claims or non-English filings may not be retrieved.", styles["TableCell"]),
        ],
        [
            Paragraph("Deterministic Algorithm Outputs", styles["TableCell"]),
            Paragraph("TF-IDF cosine scoring, keyword/feature term matching, and 7-point rubric checks.", styles["TableCell"]),
            Paragraph("Lexical/algorithmic estimates cannot interpret legal patent claim breadth or equivalence.", styles["TableCell"]),
        ],
        [
            Paragraph("AI-Generated Observations", styles["TableCell"]),
            Paragraph("Optional Gemini feature extraction, embeddings, or semantic comparison when explicitly enabled.", styles["TableCell"]),
            Paragraph("Probabilistic outputs may omit nuances and are grounded strictly against verbatim quotes; always verify manually.", styles["TableCell"]),
        ],
    ]
    flowables.append(_styled_table(prov_matrix, [40 * mm, 64 * mm, 72 * mm], has_header=True))

    # =========================================================================
    # J. REFERENCES
    # =========================================================================
    flowables.extend(_section_divider("J. Verified Source References", styles))
    if not bundle.sources:
        flowables.append(
            Paragraph("No external or demo reference documents were retrieved for this report.", styles["MutedNote"])
        )
    else:
        ref_rows = [
            [
                Paragraph("<b>Ref</b>", styles["TableHeader"]),
                Paragraph("<b>Source Title &amp; Authors</b>", styles["TableHeader"]),
                Paragraph("<b>DOI / Pub #</b>", styles["TableHeader"]),
                Paragraph("<b>Date / URL</b>", styles["TableHeader"]),
            ]
        ]
        for idx, src in enumerate(bundle.sources, start=1):
            authors_str = ", ".join(src.authors[:3]) + (" et al." if len(src.authors) > 3 else "")
            url_html = (
                wrap_long_url_html(src.source_url)
                if (bundle.options.include_appendix_urls and src.source_url)
                else "Not provided"
            )
            ref_rows.append(
                [
                    Paragraph(f"[{idx}]", styles["TableCell"]),
                    Paragraph(
                        f"<b>{escape_pdf_text(truncate_for_pdf(src.title, 220))}</b><br/>{escape_pdf_text(authors_str or 'Not provided')} ({escape_pdf_text(src.provider)})",
                        styles["TableCell"],
                    ),
                    Paragraph(escape_pdf_text(src.doi or src.publication_number or "Not provided"), styles["TableCell"]),
                    Paragraph(f"{escape_pdf_text(src.publication_date or 'Not provided')}<br/>{url_html}", styles["TableCell"]),
                ]
            )
        flowables.append(_styled_table(ref_rows, [12 * mm, 76 * mm, 36 * mm, 52 * mm], has_header=True))

    # =========================================================================
    # K. LEGAL DISCLAIMER
    # =========================================================================
    flowables.extend(_section_divider("K. Legal Disclaimer & Intended Use", styles))
    disclaimer_points = (
        "IPR Guide provides preliminary intellectual property research and documentation-preparation assistance only. "
        "It explicitly does <b>NOT</b>:<br/>"
        "• Provide legal advice or replace a qualified patent attorney or registered patent agent.<br/>"
        "• Determine legal patentability, inventive step, or statutory novelty.<br/>"
        "• Guarantee originality or completeness across every global patent office or jurisdiction.<br/>"
        "• Provide freedom-to-operate (FTO) or right-to-use opinions.<br/>"
        "• Determine patent infringement or validity.<br/>"
        "• File patent applications or official legal instruments."
    )
    flowables.append(
        _callout_box(
            "MANDATORY SCOPE & LEGAL DISCLAIMER",
            disclaimer_points,
            styles,
        )
    )
    return flowables
