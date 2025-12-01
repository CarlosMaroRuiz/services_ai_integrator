import os
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
import uuid

class DocumentBuilder:
    def __init__(self, output_dir="uploads/generated"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def create_docx(self, content: dict, filename: str) -> str:
        doc = Document()
        doc.add_heading(content.get("title", "Documento Generado"), 0)

        for key, value in content.items():
            if key == "title":
                continue
            
            doc.add_heading(key.replace("_", " ").title(), level=1)
            
            if isinstance(value, list):
                for item in value:
                    doc.add_paragraph(str(item), style='List Bullet')
            elif isinstance(value, str):
                doc.add_paragraph(value)
            else:
                doc.add_paragraph(str(value))

        file_path = os.path.join(self.output_dir, f"{filename}.docx")
        doc.save(file_path)
        return file_path

    def create_pdf(self, content: dict, filename: str) -> str:
        file_path = os.path.join(self.output_dir, f"{filename}.pdf")
        c = canvas.Canvas(file_path, pagesize=letter)
        width, height = letter
        
        y = height - 50
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, y, content.get("title", "Documento Generado"))
        y -= 30
        
        c.setFont("Helvetica", 12)
        
        for key, value in content.items():
            if key == "title":
                continue
                
            if y < 50:
                c.showPage()
                y = height - 50
                
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, y, key.replace("_", " ").title())
            y -= 20
            c.setFont("Helvetica", 12)
            
            text_content = ""
            if isinstance(value, list):
                text_content = "\n".join([f"- {item}" for item in value])
            else:
                text_content = str(value)
                
            lines = simpleSplit(text_content, "Helvetica", 12, width - 100)
            for line in lines:
                if y < 50:
                    c.showPage()
                    y = height - 50
                c.drawString(50, y, line)
                y -= 15
            y -= 10

        c.save()
        return file_path
