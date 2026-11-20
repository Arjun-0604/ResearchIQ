import pypdf
from PIL import Image, ImageDraw
from pathlib import Path

def create_scanned_pdf():
    out_dir = Path(__file__).resolve().parent / "pdfs"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / "true_scanned_image.pdf"

    # Create a 1000x500 white canvas
    img = Image.new("RGB", (1000, 500), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Render clear text into the pixel bitmap
    draw.text((60, 150), "CONFIDENTIAL RESEARCH REPORT OCR VERIFICATION TOKEN 99281", fill=(0, 0, 0))
    draw.text((60, 220), "Aggregate liability indemnification clause is fully approved.", fill=(0, 0, 0))

    # Save directly as an image-only PDF
    img.save(str(pdf_path), "PDF")
    
    # Verify pypdf extracts zero text from this raster image PDF
    reader = pypdf.PdfReader(str(pdf_path))
    raw_text = "".join(p.extract_text() or "" for p in reader.pages)
    assert len(raw_text.strip()) == 0, f"Expected 0 text from raster image, got: {raw_text}"
    print(f"Fixture created successfully at {pdf_path}: 0 extractable text characters via pypdf.")

if __name__ == "__main__":
    create_scanned_pdf()
