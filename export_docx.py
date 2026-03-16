"""
Export generated outputs to a formatted .docx file.
Uses python-docx for simplicity and reliability.
"""

import io
import re
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE


def create_docx(outputs: dict, article_title: str = "", authors: str = "", journal_ref: str = "") -> io.BytesIO:
    """
    Create a formatted .docx from generated outputs.

    Args:
        outputs: dict of {output_key: {"label": str, "content": str}}
        article_title: Title of the source article
        authors: Author string
        journal_ref: Journal reference string

    Returns:
        BytesIO buffer containing the .docx file
    """
    doc = Document()

    # -- Set default font --
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)
    font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    # -- Configure heading styles --
    for level, size, color in [(1, 18, '1B4F72'), (2, 14, '2874A6'), (3, 12, '2E86C1')]:
        heading_style = doc.styles[f'Heading {level}']
        heading_style.font.name = 'Calibri'
        heading_style.font.size = Pt(size)
        heading_style.font.color.rgb = RGBColor.from_string(color)
        heading_style.font.bold = True

    # -- Title page --
    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_para.space_after = Pt(6)
    run = title_para.add_run('FROM ARTICLE TO IMPACT')
    run.bold = True
    run.font.size = Pt(26)
    run.font.color.rgb = RGBColor.from_string('1B4F72')
    run.font.name = 'Calibri'

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.space_after = Pt(24)
    run = subtitle.add_run('Companion Outputs for Research Dissemination')
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    run.font.name = 'Calibri'

    if article_title:
        based_on = doc.add_paragraph()
        based_on.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = based_on.add_run('Based on:')
        run.italic = True
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

        art_title = doc.add_paragraph()
        art_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = art_title.add_run(article_title)
        run.bold = True
        run.font.size = Pt(12)

    if authors:
        auth_para = doc.add_paragraph()
        auth_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = auth_para.add_run(authors)
        run.font.size = Pt(11)

    if journal_ref:
        ref_para = doc.add_paragraph()
        ref_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        ref_para.space_after = Pt(24)
        run = ref_para.add_run(journal_ref)
        run.italic = True
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    # Disclaimer
    disclaimer = doc.add_paragraph()
    disclaimer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    disclaimer.space_before = Pt(12)
    run = disclaimer.add_run('AI-generated first drafts — review, refine, and add your professional judgment before use.')
    run.italic = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)

    # -- Add each output as a section --
    section_number = 1
    for key, data in outputs.items():
        doc.add_page_break()

        # Section heading
        heading = doc.add_heading(f'{section_number}. {data["label"]}', level=1)

        # Description line
        if "description" in data:
            desc = doc.add_paragraph()
            run = desc.add_run(data["description"])
            run.italic = True
            run.font.size = Pt(10)
            run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
            desc.space_after = Pt(12)

        # Content — parse markdown-like formatting
        content = data["content"]
        _add_formatted_content(doc, content)

        section_number += 1

    # Save to buffer
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def _add_formatted_content(doc, text: str):
    """Parse and add content with basic markdown formatting support."""
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        # Skip empty lines
        if not line:
            i += 1
            continue

        # Headings
        if line.startswith('### '):
            doc.add_heading(line[4:].strip('*'), level=3)
        elif line.startswith('## '):
            doc.add_heading(line[3:].strip('*'), level=2)
        elif line.startswith('# '):
            doc.add_heading(line[2:].strip('*'), level=1)
        # Bold-only lines (like **SECTION HEADING**)
        elif line.startswith('**') and line.endswith('**') and len(line) > 4:
            heading_text = line.strip('*').strip()
            doc.add_heading(heading_text, level=2)
        # Numbered items
        elif re.match(r'^\d+[./]\s', line):
            para = doc.add_paragraph(style='List Number')
            _add_inline_formatting(para, re.sub(r'^\d+[./]\s', '', line))
        # Bullet points
        elif line.startswith('- ') or line.startswith('• '):
            para = doc.add_paragraph(style='List Bullet')
            _add_inline_formatting(para, line[2:])
        # Tweet numbering (1/7, 2/7 etc.)
        elif re.match(r'^\d+/\d+\s', line):
            para = doc.add_paragraph()
            run = para.add_run(line[:line.index(' ')] + ' ')
            run.bold = True
            run.font.color.rgb = RGBColor.from_string('2874A6')
            _add_inline_formatting(para, line[line.index(' ') + 1:])
            para.space_after = Pt(8)
        # Regular paragraph
        else:
            para = doc.add_paragraph()
            _add_inline_formatting(para, line)

        i += 1


def _add_inline_formatting(para, text: str):
    """Handle **bold** and *italic* inline formatting."""
    # Pattern to find **bold** and *italic* spans
    pattern = r'(\*\*(.+?)\*\*|\*(.+?)\*)'
    parts = re.split(pattern, text)

    i = 0
    last_end = 0
    for match in re.finditer(r'\*\*(.+?)\*\*|\*(.+?)\*', text):
        # Add text before this match
        before = text[last_end:match.start()]
        if before:
            para.add_run(before)

        # Add the formatted text
        if match.group(1):  # **bold**
            run = para.add_run(match.group(1))
            run.bold = True
        elif match.group(2):  # *italic*
            run = para.add_run(match.group(2))
            run.italic = True

        last_end = match.end()

    # Add remaining text
    remaining = text[last_end:]
    if remaining:
        para.add_run(remaining)

    # If no formatting was found, ensure something was added
    if last_end == 0 and not text:
        para.add_run("")
