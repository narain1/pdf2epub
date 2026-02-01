"""
PDF to EPUB Converter with Enhanced Readability
Maintains good formatting, tables, images, and text structure
"""

import io
import base64
import statistics
import re
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import logging

import pymupdf  # PyMuPDF
from PIL import Image
from ebooklib import epub
import pandas as pd
from bs4 import BeautifulSoup

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PDFtoEPUBConverter:
    """
    Converts PDF files to EPUB format with enhanced readability.
    Preserves:
    - Text with proper formatting
    - Tables (converted to HTML tables)
    - Images (embedded with proper sizing)
    - Document structure (chapters, headings)
    - Fonts and styling where possible
    """

    def __init__(self, min_image_size: int = 256):
        """
        Initialize converter.

        Args:
            min_image_size: Minimum width/height for images to be included (pixels)
        """
        self.min_image_size = min_image_size
        self.seen_image_xrefs = set()
        self.image_cache = {}

    def convert_pdf_to_epub(
        self,
        pdf_content: bytes,
        output_filename: str,
        title: str = "Converted Book",
        author: str = "Unknown Author",
        language: str = "en",
        include_images: bool = True,
        include_tables: bool = True,
        use_first_page_as_cover: bool = True
    ) -> str:
        """
        Convert PDF content to EPUB format.

        Args:
            pdf_content: PDF file content as bytes
            output_filename: Output EPUB filename
            title: Book title
            author: Book author
            language: Book language code
            include_images: Whether to include images
            include_tables: Whether to include tables
            use_first_page_as_cover: Whether to use first page as book cover

        Returns:
            Path to the created EPUB file
        """
        # Open PDF
        pdf_doc = pymupdf.open(stream=pdf_content, filetype="pdf")

        logger.info(f"Opened PDF: {len(pdf_doc)} pages")

        # Check for password protection
        needs_pass = bool(getattr(pdf_doc, "needs_pass", getattr(pdf_doc, "needsPass", False)))
        if needs_pass:
            raise ValueError("PDF is password protected")

        # Create EPUB book
        book = epub.EpubBook()

        # Set metadata
        book.set_identifier(f"id_{title.replace(' ', '_')}")
        book.set_title(title)
        book.set_language(language)
        book.add_author(author)

        # Extract and set cover image from first page
        if use_first_page_as_cover and len(pdf_doc) > 0:
            cover_image = self._extract_cover_image(pdf_doc)
            if cover_image:
                book.set_cover("cover.jpg", cover_image)

        # Extract content as flowing sections instead of per-page chapters
        sections = self._extract_sections(
            pdf_doc,
            include_images=include_images,
            include_tables=include_tables,
            heading_ratio=1.3
        )
        spine = ['nav']
        toc = []

        # Check if we have any content
        if not sections:
            raise ValueError(
                "No content could be extracted from the PDF. "
                "The PDF may be image-only (scanned) or have extraction issues. "
                "Try using OCR on the PDF first, or check if the PDF is corrupted."
            )

        for idx, section in enumerate(sections, start=1):
            title_text = section[0]
            content_html = section[1] if section[1].strip() else '<p class="text-block"></p>'

            chapter = epub.EpubHtml(
                title=title_text,
                file_name=f"section_{idx}.xhtml",
                lang=language
            )

            chapter.set_content(self._create_html_content(content_html, idx).encode("utf-8"))

            book.add_item(chapter)
            spine.append(chapter)
            toc.append(epub.Link(f"section_{idx}.xhtml", title_text, f"section_{idx}"))

        # Add default CSS styling
        style = self._get_default_css()
        nav_css = epub.EpubItem(
            uid="style_nav",
            file_name="style/nav.css",
            media_type="text/css",
            content=style
        )
        book.add_item(nav_css)

        # Add navigation
        book.toc = toc
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())

        # Set spine
        book.spine = spine

        logger.info(f"Created {len(sections)} sections from {len(pdf_doc)} pages")

        # Write EPUB file
        epub.write_epub(output_filename, book, {})

        logger.info(f"EPUB written to: {output_filename}")

        pdf_doc.close()

        return output_filename

    def _extract_cover_image(self, pdf_doc: pymupdf.Document) -> Optional[bytes]:
        """
        Extract cover image from the first page of the PDF.
        Tries multiple strategies:
        1. Look for largest image on first page
        2. Render first page as image if no suitable image found

        Returns JPEG bytes for the cover image.
        """
        try:
            first_page = pdf_doc[0]
            cover_image_bytes = None
            largest_image_size = 0

            # Strategy 1: Look for images on the first page
            image_list = first_page.get_images(full=True)

            for img in image_list:
                xref = img[0]
                try:
                    base_image = pdf_doc.extract_image(xref)
                    image_bytes = base_image["image"]

                    # Check image size
                    img_pil = Image.open(io.BytesIO(image_bytes))
                    img_w, img_h = img_pil.size
                    image_size = img_w * img_h

                    # Use the largest image that's at least 400px in one dimension
                    if image_size > largest_image_size and (img_w >= 400 or img_h >= 400):
                        # Convert to RGB if needed
                        if img_pil.mode in ('RGBA', 'LA', 'P'):
                            background = Image.new('RGB', img_pil.size, (255, 255, 255))
                            if img_pil.mode == 'P':
                                img_pil = img_pil.convert('RGBA')
                            if 'A' in img_pil.mode:
                                background.paste(img_pil, mask=img_pil.split()[-1])
                            else:
                                background.paste(img_pil)
                            img_pil = background

                        # Resize to standard cover dimensions (max 1600px)
                        max_dimension = 1600
                        if img_w > max_dimension or img_h > max_dimension:
                            ratio = min(max_dimension / img_w, max_dimension / img_h)
                            new_size = (int(img_w * ratio), int(img_h * ratio))
                            img_pil = img_pil.resize(new_size, Image.Resampling.LANCZOS)

                        # Convert to JPEG
                        img_byte_arr = io.BytesIO()
                        img_pil.save(img_byte_arr, format='JPEG', quality=90, optimize=True)
                        cover_image_bytes = img_byte_arr.getvalue()
                        largest_image_size = image_size

                except Exception as e:
                    logger.warning(f"Could not process potential cover image: {e}")
                    continue

            # Strategy 2: If no suitable image found, render first page as image
            if cover_image_bytes is None:
                logger.info("No suitable cover image found, rendering first page as cover")

                # Render at higher resolution for better quality
                mat = pymupdf.Matrix(2.0, 2.0)  # 2x scale for better quality
                pix = first_page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("png")

                # Convert to PIL Image and then to JPEG
                img_pil = Image.open(io.BytesIO(img_bytes))

                # Convert to RGB
                if img_pil.mode != 'RGB':
                    img_pil = img_pil.convert('RGB')

                # Resize if needed (standard cover size)
                img_w, img_h = img_pil.size
                max_dimension = 1600
                if img_w > max_dimension or img_h > max_dimension:
                    ratio = min(max_dimension / img_w, max_dimension / img_h)
                    new_size = (int(img_w * ratio), int(img_h * ratio))
                    img_pil = img_pil.resize(new_size, Image.Resampling.LANCZOS)

                # Convert to JPEG
                img_byte_arr = io.BytesIO()
                img_pil.save(img_byte_arr, format='JPEG', quality=90, optimize=True)
                cover_image_bytes = img_byte_arr.getvalue()

            return cover_image_bytes

        except Exception as e:
            logger.error(f"Failed to extract cover image: {e}")
            return None

    def _extract_sections(
        self,
        pdf_doc: pymupdf.Document,
        include_images: bool = True,
        include_tables: bool = True,
        heading_ratio: float = 1.3
    ) -> List[Tuple[str, str]]:
        """
        Extract flowing content and split into sections using heading detection.

        Returns list of (title, html_content) tuples.
        """

        def flush_section(title: str, parts: List[str], container: List[Tuple[str, str]]):
            if parts:
                container.append((title, "\n".join(parts)))

        def is_heading(text: str, size: float, median_size: float) -> bool:
            text = text.strip()
            if not text:
                return False
            big_enough = median_size > 0 and size >= heading_ratio * median_size
            short_enough = len(text) < 120
            prefix_match = any(text.startswith(prefix) for prefix in ["Chapter", "CHAPTER", "Section", "SECTION"])
            upperish = text.isupper() or (text == text.title() and len(text.split()) <= 8)
            return big_enough and short_enough and (prefix_match or upperish)

        sections: List[Tuple[str, str]] = []
        current_title = "Document"
        current_parts: List[str] = []

        for page_num in range(len(pdf_doc)):
            page = pdf_doc[page_num]
            logger.info(f"Processing page {page_num + 1}/{len(pdf_doc)}")

            page_dict = page.get_text("dict")

            # Collect font sizes to establish a median per page
            span_sizes = [span.get("size", 0) for block in page_dict.get("blocks", [])
                          if "lines" in block
                          for line in block.get("lines", [])
                          for span in line.get("spans", []) if span.get("text", "").strip()]
            median_size = statistics.median(span_sizes) if span_sizes else 0

            # Process text lines in reading order
            for block in page_dict.get("blocks", []):
                if "lines" not in block:
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans", [])
                    if not spans:
                        continue
                    line_text = self._clean_text("".join(span.get("text", "") for span in spans)).strip()
                    if not line_text:
                        continue
                    line_max_size = max(span.get("size", 0) for span in spans)

                    if is_heading(line_text, line_max_size, median_size):
                        # Start a new section at headings
                        flush_section(current_title, current_parts, sections)
                        current_title = line_text
                        current_parts = [f'<h2 class="chapter-heading">{self._escape_html(line_text)}</h2>']
                    else:
                        current_parts.append(f'<p class="text-block">{self._escape_html(line_text)}</p>')

            # Extract images inline with current section
            if include_images:
                image_list = page.get_images(full=True)
                for img_index, img in enumerate(image_list):
                    xref = img[0]

                    if xref in self.seen_image_xrefs:
                        if xref in self.image_cache:
                            current_parts.append(self.image_cache[xref])
                        continue

                    self.seen_image_xrefs.add(xref)

                    try:
                        image_html = self._extract_image(pdf_doc, xref, page_num, img_index)
                        if image_html:
                            current_parts.append(image_html)
                            self.image_cache[xref] = image_html
                    except Exception as e:
                        logger.warning(f"Could not extract image {xref} on page {page_num}: {e}")

            # Extract tables inline with current section
            if include_tables:
                table_finder = page.find_tables()
                tables = table_finder.tables if table_finder else []

                for table_index, table in enumerate(tables):
                    try:
                        table_html = self._extract_table(table, page_num, table_index)
                        if table_html:
                            current_parts.append(table_html)
                    except Exception as e:
                        logger.warning(f"Could not extract table {table_index} on page {page_num}: {e}")

            # If page had no text but we want to keep images/tables, ensure placeholder
            if not page_dict.get("blocks") and not current_parts and include_images:
                logger.warning(f"Page {page_num + 1} has no extractable text content")

        # Flush the final section
        flush_section(current_title, current_parts, sections)

        # Fallback single section if still empty
        if not sections:
            sections.append(("Document", ""))

        return sections

    def _extract_page_content(
        self,
        pdf_doc: pymupdf.Document,
        page_num: int,
        include_images: bool = True,
        include_tables: bool = True
    ) -> str:
        """
        Extract content from a single PDF page.

        Returns HTML string with text, images, and tables.
        """
        page = pdf_doc[page_num]
        content_parts = []

        # Extract text blocks with positioning
        text_blocks = page.get_text("blocks")
        text_blocks.sort(key=lambda b: (b[1], b[0]))  # Sort by y, then x

        logger.debug(f"Page {page_num + 1}: Found {len(text_blocks)} text blocks")

        # Group text blocks by approximate y-position (paragraphs)
        current_para = []
        last_y = None
        y_threshold = 5  # pixels

        for block in text_blocks:
            x0, y0, x1, y1, text, block_type, block_no = block
            text = text.strip()

            if not text:
                continue

            # Check if this is a new paragraph
            if last_y is not None and abs(y0 - last_y) > y_threshold:
                if current_para:
                    para_text = " ".join(current_para)
                    content_parts.append(self._format_text_block(para_text))
                    current_para = []

            current_para.append(text)
            last_y = y1

        # Add remaining paragraph
        if current_para:
            para_text = " ".join(current_para)
            content_parts.append(self._format_text_block(para_text))

        # Extract images if enabled
        if include_images:
            image_list = page.get_images(full=True)
            for img_index, img in enumerate(image_list):
                xref = img[0]

                # Skip duplicate images
                if xref in self.seen_image_xrefs:
                    if xref in self.image_cache:
                        content_parts.append(self.image_cache[xref])
                    continue

                self.seen_image_xrefs.add(xref)

                try:
                    image_html = self._extract_image(pdf_doc, xref, page_num, img_index)
                    if image_html:
                        content_parts.append(image_html)
                        self.image_cache[xref] = image_html
                except Exception as e:
                    logger.warning(f"Could not extract image {xref} on page {page_num}: {e}")

        # Extract tables if enabled
        if include_tables:
            table_finder = page.find_tables()
            tables = table_finder.tables if table_finder else []

            for table_index, table in enumerate(tables):
                try:
                    table_html = self._extract_table(table, page_num, table_index)
                    if table_html:
                        content_parts.append(table_html)
                except Exception as e:
                    logger.warning(f"Could not extract table {table_index} on page {page_num}: {e}")

        # If no content was extracted at all and images are enabled, render page as image
        if not content_parts and include_images:
            logger.info(f"No text/tables found on page {page_num + 1}, rendering as image")
            try:
                # Render page as image
                mat = pymupdf.Matrix(2.0, 2.0)  # 2x for quality
                pix = page.get_pixmap(matrix=mat)
                img_bytes = pix.tobytes("png")

                # Convert to PIL Image
                img_pil = Image.open(io.BytesIO(img_bytes))
                if img_pil.mode != 'RGB':
                    img_pil = img_pil.convert('RGB')

                # Resize if too large
                img_w, img_h = img_pil.size
                max_dimension = 1200
                if img_w > max_dimension or img_h > max_dimension:
                    ratio = min(max_dimension / img_w, max_dimension / img_h)
                    new_size = (int(img_w * ratio), int(img_h * ratio))
                    img_pil = img_pil.resize(new_size, Image.Resampling.LANCZOS)

                # Convert to JPEG
                img_byte_arr = io.BytesIO()
                img_pil.save(img_byte_arr, format='JPEG', quality=85, optimize=True)
                img_base64 = base64.b64encode(img_byte_arr.getvalue()).decode('utf-8')

                content_parts.append(
                    f'<div class="image-container">'
                    f'<img src="data:image/jpeg;base64,{img_base64}" '
                    f'alt="Page {page_num + 1}" class="embedded-image"/>'
                    f'</div>'
                )
            except Exception as e:
                logger.error(f"Failed to render page {page_num + 1} as image: {e}")

        return "\n".join(content_parts)

    def _format_text_block(self, text: str) -> str:
        """
        Format a text block with appropriate HTML tags.
        Detects headings based on text characteristics.
        """
        text = text.strip()
        if not text:
            return ""

        # Simple heuristic for headings (all caps, short, etc.)
        is_heading = (
            len(text) < 100 and
            (text.isupper() or
             any(text.startswith(prefix) for prefix in ["Chapter", "CHAPTER", "Section", "SECTION"]))
        )

        if is_heading:
            return f'<h2 class="chapter-heading">{self._escape_html(text)}</h2>'
        else:
            # Check for lists (lines starting with bullets or numbers)
            lines = text.split('\n')
            if len(lines) > 1 and any(line.strip().startswith(('•', '-', '*', '◦')) or
                                       (len(line.strip()) > 0 and line.strip()[0].isdigit() and '. ' in line)
                                       for line in lines):
                list_html = '<ul class="text-list">'
                for line in lines:
                    if line.strip():
                        # Remove bullet points
                        line = line.strip().lstrip('•-*◦').lstrip()
                        # Remove numbered list markers
                        if line and line[0].isdigit():
                            line = '. '.join(line.split('. ')[1:])
                        list_html += f'<li>{self._escape_html(line)}</li>'
                list_html += '</ul>'
                return list_html
            else:
                return f'<p class="text-block">{self._escape_html(text)}</p>'

    def _extract_image(
        self,
        pdf_doc: pymupdf.Document,
        xref: int,
        page_num: int,
        img_index: int
    ) -> Optional[str]:
        """
        Extract an image from the PDF and convert to HTML img tag.
        """
        try:
            base_image = pdf_doc.extract_image(xref)
            image_bytes = base_image["image"]

            # Convert to PIL Image
            img_pil = Image.open(io.BytesIO(image_bytes))

            # Convert to RGB if necessary
            if img_pil.mode in ('RGBA', 'LA', 'P'):
                # Create white background
                background = Image.new('RGB', img_pil.size, (255, 255, 255))
                if img_pil.mode == 'P':
                    img_pil = img_pil.convert('RGBA')
                if 'A' in img_pil.mode:
                    background.paste(img_pil, mask=img_pil.split()[-1])
                else:
                    background.paste(img_pil)
                img_pil = background

            img_w, img_h = img_pil.size

            # Filter by size
            if img_h < self.min_image_size or img_w < self.min_image_size:
                return None

            # Resize large images for better EPUB compatibility
            max_size = 1200
            if img_w > max_size or img_h > max_size:
                ratio = min(max_size / img_w, max_size / img_h)
                new_size = (int(img_w * ratio), int(img_h * ratio))
                img_pil = img_pil.resize(new_size, Image.Resampling.LANCZOS)

            # Convert to JPEG
            img_byte_arr = io.BytesIO()
            img_pil.save(img_byte_arr, format='JPEG', quality=85, optimize=True)
            img_byte_arr = img_byte_arr.getvalue()

            # Encode to base64
            img_base64 = base64.b64encode(img_byte_arr).decode('utf-8')

            # Create HTML img tag with base64 data
            return f'<div class="image-container"><img src="data:image/jpeg;base64,{img_base64}" alt="Image from page {page_num + 1}" class="embedded-image"/></div>'

        except Exception as e:
            logger.warning(f"Error processing image {xref}: {e}")
            return None

    def _extract_table(
        self,
        table,
        page_num: int,
        table_index: int
    ) -> Optional[str]:
        """
        Extract a table and convert to HTML table format.
        """
        try:
            # Get table data
            table_data = table.extract()

            if not table_data or len(table_data) == 0:
                return None

            # Create HTML table
            html = '<div class="table-container"><table class="pdf-table">'

            # Add header row (first row)
            if len(table_data) > 0:
                html += '<thead><tr>'
                for cell in table_data[0]:
                    cell_text = str(cell) if cell is not None else ''
                    html += f'<th>{self._escape_html(cell_text)}</th>'
                html += '</tr></thead>'

            # Add body rows
            if len(table_data) > 1:
                html += '<tbody>'
                for row in table_data[1:]:
                    html += '<tr>'
                    for cell in row:
                        cell_text = str(cell) if cell is not None else ''
                        html += f'<td>{self._escape_html(cell_text)}</td>'
                    html += '</tr>'
                html += '</tbody>'

            html += '</table></div>'

            return html

        except Exception as e:
            logger.warning(f"Error processing table {table_index} on page {page_num}: {e}")
            return None

    def _create_html_content(self, content: str, page_num: int) -> str:
        """
        Wrap extracted content in proper XHTML structure.
        """
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<head>
    <title>Page {page_num}</title>
    <link rel="stylesheet" type="text/css" href="style/nav.css"/>
</head>
<body>
    <div class="page-content">
        {content}
    </div>
</body>
</html>'''

    def _get_default_css(self) -> str:
        """
        Get default CSS styling for EPUB with good readability.
        """
        return '''
/* EPUB Stylesheet for PDF Conversion */

body {
    font-family: "Georgia", "Times New Roman", serif;
    font-size: 1em;
    line-height: 1.6;
    color: #333;
    margin: 1em;
    text-align: justify;
}

.page-content {
    margin: 0 auto;
    max-width: 100%;
}

/* Headings */
h1, h2, h3, h4, h5, h6 {
    font-family: "Helvetica", "Arial", sans-serif;
    font-weight: bold;
    margin-top: 1.5em;
    margin-bottom: 0.5em;
    line-height: 1.3;
    page-break-after: avoid;
}

h1 {
    font-size: 2em;
    text-align: center;
}

h2 {
    font-size: 1.5em;
}

.chapter-heading {
    font-size: 1.3em;
    font-weight: bold;
    margin-top: 1em;
    margin-bottom: 0.5em;
}

/* Paragraphs */
p, .text-block {
    margin: 0.5em 0;
    text-indent: 0;
    orphans: 2;
    widows: 2;
}

/* Lists */
ul, ol {
    margin: 0.5em 0;
    padding-left: 2em;
}

ul.text-list {
    list-style-type: disc;
}

li {
    margin: 0.3em 0;
}

/* Tables */
.table-container {
    margin: 1em 0;
    overflow-x: auto;
    page-break-inside: avoid;
}

table.pdf-table {
    width: 100%;
    border-collapse: collapse;
    margin: 0.5em 0;
    font-size: 0.9em;
}

table.pdf-table th,
table.pdf-table td {
    border: 1px solid #ddd;
    padding: 0.5em;
    text-align: left;
    vertical-align: top;
}

table.pdf-table th {
    background-color: #f5f5f5;
    font-weight: bold;
    text-align: center;
}

table.pdf-table tr:nth-child(even) {
    background-color: #fafafa;
}

/* Images */
.image-container {
    text-align: center;
    margin: 1em 0;
    page-break-inside: avoid;
}

img.embedded-image {
    max-width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
}

/* Page breaks */
.page-break {
    page-break-after: always;
}

/* Code and monospace */
code, pre {
    font-family: "Courier New", monospace;
    font-size: 0.9em;
    background-color: #f5f5f5;
    padding: 0.2em 0.4em;
}

pre {
    padding: 0.5em;
    overflow-x: auto;
    white-space: pre-wrap;
}

/* Links */
a {
    color: #0066cc;
    text-decoration: underline;
}

/* Special formatting */
strong, b {
    font-weight: bold;
}

em, i {
    font-style: italic;
}

/* Kindle-specific optimizations */
@media amzn-kf8 {
    body {
        font-family: serif;
    }

    .text-block {
        text-align: left;
    }
}

@media amzn-mobi {
    body {
        font-family: serif;
    }
}
'''

    def _escape_html(self, text: str) -> str:
        """
        Escape HTML special characters.
        """
        if not text:
            return ""

        text = self._clean_text(text)

        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        text = text.replace("'", '&#39;')
        return text

    def _clean_text(self, text: str) -> str:
        """
        Remove control characters that are invalid in XML/HTML.
        """
        if not text:
            return ""
        # Strip non-printable control chars except common whitespace
        return re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]', '', text)


# Usage example
def convert_pdf_to_epub_example(pdf_path: str, output_path: str):
    """
    Example usage of the PDF to EPUB converter.

    Args:
        pdf_path: Path to input PDF file
        output_path: Path for output EPUB file
    """
    # Read PDF file
    with open(pdf_path, 'rb') as f:
        pdf_content = f.read()

    # Create converter
    converter = PDFtoEPUBConverter(min_image_size=256)

    # Convert (you can extract metadata from PDF if needed)
    output_file = converter.convert_pdf_to_epub(
        pdf_content=pdf_content,
        output_filename=output_path,
        title="My Converted Book",
        author="Author Name",
        language="en",
        include_images=True,
        include_tables=True
    )

    print(f"EPUB created successfully: {output_file}")
    return output_file


if __name__ == "__main__":
    # Example usage
    import sys

    if len(sys.argv) < 3:
        print("Usage: python pdf_to_epub_converter.py <input.pdf> <output.epub>")
        sys.exit(1)

    input_pdf = sys.argv[1]
    output_epub = sys.argv[2]

    convert_pdf_to_epub_example(input_pdf, output_epub)
