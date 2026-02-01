"""
Test and demo script for PDF to EPUB converter
Creates a sample PDF and converts it to EPUB to demonstrate functionality
"""

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from PIL import Image as PILImage
import io
from pdf_to_epub_converter import PDFtoEPUBConverter


def create_sample_pdf(filename="sample_document.pdf"):
    """
    Create a sample PDF with text, tables, and images for testing
    """
    print(f"Creating sample PDF: {filename}")
    
    # Create document
    doc = SimpleDocTemplate(filename, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []
    
    # Add title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1a1a1a'),
        spaceAfter=30,
        alignment=1  # Center
    )
    story.append(Paragraph("Sample Document for EPUB Conversion", title_style))
    story.append(Spacer(1, 12))
    
    # Add introduction
    story.append(Paragraph("Chapter 1: Introduction", styles['Heading2']))
    story.append(Spacer(1, 12))
    
    intro_text = """
    This is a sample PDF document created to demonstrate the PDF to EPUB conversion capabilities.
    It includes various elements such as text paragraphs, headings, tables, and images to showcase
    how well the converter handles different content types.
    """
    story.append(Paragraph(intro_text, styles['Normal']))
    story.append(Spacer(1, 12))
    
    # Add list
    story.append(Paragraph("Key Features:", styles['Heading3']))
    list_items = [
        "Text extraction with proper formatting",
        "Table conversion to HTML tables",
        "Image embedding with optimization",
        "Automatic heading detection",
        "Kindle-friendly styling"
    ]
    for item in list_items:
        story.append(Paragraph(f"• {item}", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Add a table
    story.append(Paragraph("Chapter 2: Sample Table", styles['Heading2']))
    story.append(Spacer(1, 12))
    
    table_data = [
        ['Feature', 'Status', 'Priority'],
        ['Text Extraction', 'Complete', 'High'],
        ['Image Processing', 'Complete', 'High'],
        ['Table Conversion', 'Complete', 'Medium'],
        ['CSS Styling', 'Complete', 'High'],
        ['Metadata Support', 'Complete', 'Medium']
    ]
    
    table = Table(table_data, colWidths=[2*inch, 1.5*inch, 1.5*inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(table)
    story.append(Spacer(1, 20))
    
    # Add image
    story.append(Paragraph("Chapter 3: Sample Image", styles['Heading2']))
    story.append(Spacer(1, 12))
    
    # Create a simple colored rectangle as sample image
    img_width, img_height = 400, 300
    img = PILImage.new('RGB', (img_width, img_height), color='lightblue')
    from PIL import ImageDraw, ImageFont
    draw = ImageDraw.Draw(img)
    
    # Draw some shapes
    draw.rectangle([50, 50, 350, 250], outline='darkblue', width=5)
    draw.ellipse([100, 100, 300, 200], fill='yellow', outline='orange', width=3)
    
    # Add text
    try:
        # Try to use default font
        draw.text((150, 135), "Sample Image", fill='black')
    except:
        pass
    
    # Save to bytes
    img_buffer = io.BytesIO()
    img.save(img_buffer, format='PNG')
    img_buffer.seek(0)
    
    # Add to PDF
    story.append(Paragraph("Below is a sample image that will be embedded in the EPUB:", styles['Normal']))
    story.append(Spacer(1, 12))
    story.append(Image(img_buffer, width=4*inch, height=3*inch))
    story.append(Spacer(1, 20))
    
    # Add more content
    story.append(PageBreak())
    story.append(Paragraph("Chapter 4: Conclusion", styles['Heading2']))
    story.append(Spacer(1, 12))
    
    conclusion_text = """
    This sample document demonstrates the various capabilities of the PDF to EPUB converter.
    The converter successfully handles text formatting, tables, images, and document structure,
    making it suitable for creating Kindle-friendly EPUB files from PDF sources.
    
    The resulting EPUB file will maintain readability with proper styling optimized for e-readers,
    including Kindle devices and apps. Tables are converted to responsive HTML tables, and images
    are embedded with appropriate sizing and format conversion.
    """
    story.append(Paragraph(conclusion_text, styles['Normal']))
    story.append(Spacer(1, 12))
    
    # Add technical details
    story.append(Paragraph("Technical Details", styles['Heading3']))
    story.append(Spacer(1, 12))
    
    tech_details = [
        "Output Format: EPUB 3.0",
        "Text Encoding: UTF-8",
        "Image Format: JPEG (optimized)",
        "CSS Framework: Custom responsive styles",
        "Compatibility: Kindle, Apple Books, Google Play Books"
    ]
    for detail in tech_details:
        story.append(Paragraph(f"• {detail}", styles['Normal']))
    
    # Build PDF
    doc.build(story)
    print(f"✓ Sample PDF created: {filename}")
    return filename


def test_conversion():
    """
    Test the PDF to EPUB conversion with the sample PDF
    """
    print("\n" + "="*60)
    print("PDF to EPUB Converter Test")
    print("="*60 + "\n")
    
    # Create sample PDF
    pdf_file = create_sample_pdf("sample_document.pdf")
    
    # Read PDF
    print("\nReading PDF file...")
    with open(pdf_file, 'rb') as f:
        pdf_content = f.read()
    
    # Create converter
    print("Initializing converter...")
    converter = PDFtoEPUBConverter(min_image_size=100)  # Lower threshold for demo
    
    # Convert to EPUB
    print("Converting to EPUB...")
    output_file = "sample_document.epub"
    
    try:
        converter.convert_pdf_to_epub(
            pdf_content=pdf_content,
            output_filename=output_file,
            title="Sample Document",
            author="PDF to EPUB Converter Demo",
            language="en",
            include_images=True,
            include_tables=True,
            use_first_page_as_cover=True  # Use first page as cover
        )
        
        print(f"\n{'='*60}")
        print("✓ Conversion Successful!")
        print(f"{'='*60}")
        print(f"\nOutput files created:")
        print(f"  1. PDF: {pdf_file}")
        print(f"  2. EPUB: {output_file}")
        print(f"\nYou can now:")
        print(f"  • Open {output_file} in Calibre")
        print(f"  • Send to your Kindle device")
        print(f"  • Open in Apple Books or Google Play Books")
        print(f"  • Validate with EPUBCheck")
        
        # Show file sizes
        import os
        pdf_size = os.path.getsize(pdf_file) / 1024
        epub_size = os.path.getsize(output_file) / 1024
        print(f"\nFile sizes:")
        print(f"  PDF:  {pdf_size:.2f} KB")
        print(f"  EPUB: {epub_size:.2f} KB")
        
    except Exception as e:
        print(f"\n✗ Conversion failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_conversion()
