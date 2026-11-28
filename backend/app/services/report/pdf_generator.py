"""ReportLab Platypus A4 PDF renderer with headers, footers, Page X of Y numbering, and atomic storage."""

from __future__ import annotations

import io
from dataclasses import dataclass

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate

from app.services.report.report_data_service import ReportDataBundle
from app.services.report.report_sections import build_all_report_flowables
from app.services.report.report_styles import build_report_styles, resolve_report_fonts


@dataclass(frozen=True)
class RenderedPdfArtifact:
    """In-memory PDF bytes alongside verified byte size and rendered page count."""

    pdf_bytes: bytes
    file_size_bytes: int
    page_count: int


class _NumberedReportCanvas(canvas.Canvas):
    """Two-pass canvas drawing running header/footer and accurate Page X of Y numbers."""

    def __init__(self, *args, invention_title: str, report_id_str: str, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []
        self._invention_title = invention_title[:70]
        self._report_id_str = report_id_str
        self._font_regular, self._font_bold = resolve_report_fonts()

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(page_count=num_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_count: int) -> None:
        page_num = self.getPageNumber()
        width, height = A4
        margin_x = 16 * mm

        self.saveState()
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)

        if page_num > 1:
            # Header on body pages
            self.line(margin_x, height - 13 * mm, width - margin_x, height - 13 * mm)
            self.setFont(self._font_bold, 8)
            self.setFillColor(colors.HexColor("#4338CA"))
            self.drawString(margin_x, height - 11 * mm, "IPR Guide — Preliminary Research Report")
            self.setFont(self._font_regular, 8)
            self.setFillColor(colors.HexColor("#475569"))
            self.drawRightString(width - margin_x, height - 11 * mm, self._invention_title)

        # Footer on all pages
        self.line(margin_x, 14 * mm, width - margin_x, 14 * mm)
        self.setFont(self._font_regular, 7.5)
        self.setFillColor(colors.HexColor("#64748B"))
        footer_left = (
            f"Report ID: {self._report_id_str}"
            if page_num == 1
            else "Preliminary Research Aid Only — Not Legal Advice or a Patentability Determination"
        )
        self.drawString(margin_x, 9.5 * mm, footer_left)
        self.drawRightString(width - margin_x, 9.5 * mm, f"Page {page_num} of {page_count}")
        self.restoreState()


def generate_report_pdf_bytes(bundle: ReportDataBundle) -> RenderedPdfArtifact:
    """Render a multi-page ReportLab Platypus A4 PDF for the given ReportDataBundle."""
    styles = build_report_styles()
    flowables = build_all_report_flowables(bundle=bundle, styles=styles)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=bundle.report_title,
        author="IPR Guide",
        subject="Preliminary Intellectual Property Research Report",
    )

    page_counter = {"pages": 0}

    def _canvas_factory(*args, **kwargs):
        c = _NumberedReportCanvas(
            *args,
            invention_title=bundle.invention.title,
            report_id_str=str(bundle.report_id),
            **kwargs,
        )
        orig_save = c.save

        def _wrapped_save() -> None:
            page_counter["pages"] = len(c._saved_page_states)
            orig_save()

        c.save = _wrapped_save  # type: ignore[method-assign]
        return c

    doc.build(flowables, canvasmaker=_canvas_factory)
    pdf_bytes = buffer.getvalue()
    return RenderedPdfArtifact(
        pdf_bytes=pdf_bytes,
        file_size_bytes=len(pdf_bytes),
        page_count=max(1, page_counter["pages"]),
    )
