import sys
import argparse
from pathlib import Path
from pdf2epub import PDFtoEPUBConverter


def main():
    parser = argparse.ArgumentParser(
        description='Convert PDF files to Kindle-friendly EPUB format',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic conversion
  python convert_pdf.py input.pdf output.epub
  
  # With custom metadata
  python convert_pdf.py input.pdf output.epub --title "My Book" --author "John Doe"
  
  # Without images
  python convert_pdf.py input.pdf output.epub --no-images
  
  # Without cover from first page
  python convert_pdf.py input.pdf output.epub --no-cover
  
  # Adjust minimum image size
  python convert_pdf.py input.pdf output.epub --min-image-size 200
        """
    )
    
    parser.add_argument(
        'input_pdf',
        help='Input PDF file path'
    )
    
    parser.add_argument(
        'output_epub',
        help='Output EPUB file path'
    )
    
    parser.add_argument(
        '--title',
        default=None,
        help='Book title (default: derived from filename)'
    )
    
    parser.add_argument(
        '--author',
        default='Unknown Author',
        help='Book author (default: Unknown Author)'
    )
    
    parser.add_argument(
        '--language',
        default='en',
        help='Book language code (default: en)'
    )
    
    parser.add_argument(
        '--no-images',
        action='store_true',
        help='Exclude images from conversion'
    )
    
    parser.add_argument(
        '--no-tables',
        action='store_true',
        help='Exclude tables from conversion'
    )
    
    parser.add_argument(
        '--no-cover',
        action='store_true',
        help='Do not use first page as book cover'
    )
    
    parser.add_argument(
        '--min-image-size',
        type=int,
        default=256,
        help='Minimum image size in pixels (default: 256)'
    )
    
    args = parser.parse_args()
    
    # Check if input file exists
    input_path = Path(args.input_pdf)
    if not input_path.exists():
        print(f"Error: Input file '{args.input_pdf}' not found", file=sys.stderr)
        return 1
    
    # Derive title from filename if not provided
    title = args.title if args.title else input_path.stem
    
    # Read PDF file
    print(f"Reading PDF: {args.input_pdf}")
    try:
        with open(args.input_pdf, 'rb') as f:
            pdf_content = f.read()
    except Exception as e:
        print(f"Error reading PDF: {e}", file=sys.stderr)
        return 1
    
    # Create converter
    print(f"Initializing converter (min image size: {args.min_image_size}px)")
    converter = PDFtoEPUBConverter(min_image_size=args.min_image_size)
    
    # Convert to EPUB
    print(f"Converting to EPUB...")
    print(f"  Title: {title}")
    print(f"  Author: {args.author}")
    print(f"  Language: {args.language}")
    print(f"  Include images: {not args.no_images}")
    print(f"  Include tables: {not args.no_tables}")
    print(f"  Use first page as cover: {not args.no_cover}")
    
    try:
        output_file = converter.convert_pdf_to_epub(
            pdf_content=pdf_content,
            output_filename=args.output_epub,
            title=title,
            author=args.author,
            language=args.language,
            include_images=not args.no_images,
            include_tables=not args.no_tables,
            use_first_page_as_cover=not args.no_cover
        )
        
        print(f"\n✓ Successfully created: {output_file}")
        
        # Show file size
        output_size = Path(output_file).stat().st_size
        size_mb = output_size / (1024 * 1024)
        print(f"  File size: {size_mb:.2f} MB")
        
        return 0
        
    except ValueError as e:
        print(f"\n✗ Conversion failed: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
