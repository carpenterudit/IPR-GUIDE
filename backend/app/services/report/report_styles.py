"""ReportLab Platypus stylesheet, colors, and Unicode-capable font resolution (M7)."""

from __future__ import annotations

import logging
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)

# Cohesive professional research report color palette
COLOR_PRIMARY = colors.HexColor("#1E293B")      # Deep slate navy
COLOR_ACCENT = colors.HexColor("#4338CA")       # Indigo
COLOR_ACCENT_SOFT = colors.HexColor("#EEF2FF")  # Light indigo tint
COLOR_TEXT = colors.HexColor("#1F2937")         # Dark charcoal body
COLOR_MUTED = colors.HexColor("#64748B")        # Secondary labels
COLOR_BORDER = colors.HexColor("#CBD5E1")       # Subtle rule / table grid
COLOR_BG_SUBTLE = colors.HexColor("#F8FAFC")    # Table row / box fill
COLOR_WARN_BG = colors.HexColor("#FEF3C7")      # Disclaimer / warning amber tint
COLOR_WARN_BORDER = colors.HexColor("#D97706")
COLOR_WARN_TEXT = colors.HexColor("#78350F")
COLOR_SUCCESS_BG = colors.HexColor("#ECFDF5")
COLOR_SUCCESS_TEXT = colors.HexColor("#065F46")
COLOR_HIGH_BG = colors.HexColor("#FEF2F2")
COLOR_HIGH_TEXT = colors.HexColor("#991B1B")


def resolve_report_fonts() -> tuple[str, str]:
    """Register a Unicode-capable TrueType font pair if installed, else return Helvetica defaults."""
    registered = set(pdfmetrics.getRegisteredFontNames())
    if "IPRUnicode" in registered and "IPRUnicode-Bold" in registered:
        return "IPRUnicode", "IPRUnicode-Bold"

    candidates = [
        (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")),
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
    ]
    for regular_path, bold_path in candidates:
        if regular_path.exists():
            try:
                pdfmetrics.registerFont(TTFont("IPRUnicode", str(regular_path)))
                if bold_path.exists():
                    pdfmetrics.registerFont(TTFont("IPRUnicode-Bold", str(bold_path)))
                else:
                    pdfmetrics.registerFont(TTFont("IPRUnicode-Bold", str(regular_path)))
                pdfmetrics.registerFontFamily(
                    "IPRUnicode",
                    normal="IPRUnicode",
                    bold="IPRUnicode-Bold",
                    italic="IPRUnicode",
                    boldItalic="IPRUnicode-Bold",
                )
                return "IPRUnicode", "IPRUnicode-Bold"
            except Exception as exc:
                logger.warning("Failed registering TrueType font %s: %s", regular_path, exc)

    return "Helvetica", "Helvetica-Bold"


def build_report_styles() -> StyleSheet1:
    """Create consistent Platypus styles across cover page, prose, tables, and callouts."""
    font_regular, font_bold = resolve_report_fonts()
    base = getSampleStyleSheet()
    styles = StyleSheet1()

    styles.add(
        ParagraphStyle(
            name="CoverBrand",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=12,
            leading=16,
            textColor=COLOR_ACCENT,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=24,
            leading=30,
            alignment=TA_LEFT,
            textColor=COLOR_PRIMARY,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverSubtitle",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=13,
            leading=18,
            textColor=COLOR_MUTED,
            spaceAfter=18,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=base["Heading1"],
            fontName=font_bold,
            fontSize=14,
            leading=19,
            textColor=COLOR_PRIMARY,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubsectionHeading",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11,
            leading=15,
            textColor=COLOR_ACCENT,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=9.5,
            leading=14,
            textColor=COLOR_TEXT,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="MutedNote",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=8.5,
            leading=12,
            textColor=COLOR_MUTED,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableCell",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=8.3,
            leading=11.5,
            textColor=COLOR_TEXT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Quote",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=8.5,
            leading=12,
            leftIndent=10,
            rightIndent=6,
            textColor=COLOR_PRIMARY,
            spaceBefore=2,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="DisclaimerBody",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=8.8,
            leading=13,
            textColor=COLOR_WARN_TEXT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CenterBadge",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
            textColor=COLOR_ACCENT,
        )
    )
    return styles
