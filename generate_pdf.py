import os
import glob
from fpdf import FPDF

class ProjectPDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)
        
    def header(self):
        if self.page_no() == 1:
            # Skip header on cover page
            return
        self.set_font('helvetica', 'B', 8)
        self.set_text_color(100, 100, 100)
        self.cell(0, 10, 'AI BRAVO - TECHNICAL DOCUMENTATION AND USER MANUAL', border=0, ln=1, align='L')
        self.line(10, 17, 200, 17)
        self.ln(5)

    def footer(self):
        if self.page_no() == 1:
            # Skip footer on cover page
            return
        self.set_y(-15)
        self.set_font('helvetica', 'I', 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f'Page {self.page_no()}', border=0, align='C')

def clean_text(text):
    """Filters out any characters that cannot be encoded in Latin-1 to prevent FPDF errors."""
    cleaned = []
    for char in text:
        try:
            char.encode('latin-1')
            cleaned.append(char)
        except UnicodeEncodeError:
            # Skip unsupported characters (emojis, mathematical symbols, etc.)
            pass
    return "".join(cleaned)

def render_markdown_file(pdf, file_path):
    if not os.path.exists(file_path):
        return

    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    in_code_block = False
    
    for line in lines:
        raw_line = line
        line = line.strip('\r\n')
        
        # 1. Handle Code Blocks
        if line.strip().startswith('```'):
            in_code_block = not in_code_block
            if in_code_block:
                pdf.set_font('courier', '', 8.5)
                pdf.set_text_color(60, 60, 60)
                pdf.set_fill_color(245, 245, 245)
            else:
                pdf.set_font('helvetica', '', 10)
                pdf.set_text_color(0, 0, 0)
            continue
            
        if in_code_block:
            display_line = raw_line.replace('\t', '    ').rstrip('\r\n')
            pdf.cell(0, 4.5, clean_text(display_line), ln=1, fill=True)
            continue

        # Skip big ASCII banners
        if '██' in line or '══' in line or '╔═' in line or '╚═' in line or ' ║ ' in line:
            continue

        # 2. Headings
        if line.startswith('# '):
            pdf.ln(6)
            pdf.set_font('helvetica', 'B', 18)
            pdf.set_text_color(16, 44, 87) # Deep Blue
            pdf.cell(0, 10, clean_text(line[2:]), ln=1)
            pdf.set_text_color(0, 0, 0)
            pdf.ln(3)
            continue
        elif line.startswith('## '):
            pdf.ln(5)
            pdf.set_font('helvetica', 'B', 13)
            pdf.set_text_color(30, 80, 120)
            pdf.cell(0, 8, clean_text(line[3:]), ln=1)
            pdf.set_text_color(0, 0, 0)
            pdf.ln(2)
            continue
        elif line.startswith('### '):
            pdf.ln(4)
            pdf.set_font('helvetica', 'B', 10.5)
            pdf.cell(0, 6, clean_text(line[4:]), ln=1)
            pdf.ln(1)
            continue

        # 3. Horizontal Rule
        if line.strip() == '---':
            pdf.ln(3)
            pdf.line(pdf.get_x(), pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
            continue

        # 4. Bullet lists
        if line.strip().startswith('* ') or line.strip().startswith('- '):
            content = line.strip()[2:]
            pdf.set_font('helvetica', '', 10)
            pdf.set_x(15)
            pdf.cell(4, 5, chr(149), ln=0) # bullet character
            
            # Write content inline
            parts = content.split('**')
            is_bold = False
            for part in parts:
                if is_bold:
                    pdf.set_font('helvetica', 'B', 10)
                else:
                    pdf.set_font('helvetica', '', 10)
                
                subparts = part.split('`')
                is_code = False
                for subpart in subparts:
                    if is_code:
                        pdf.set_font('courier', '', 9.5)
                        pdf.set_text_color(160, 20, 50)
                    else:
                        pdf.set_font('helvetica', 'B' if is_bold else '', 10)
                        pdf.set_text_color(0, 0, 0)
                    pdf.write(5, clean_text(subpart))
                    is_code = not is_code
                is_bold = not is_bold
            pdf.ln(5)
            pdf.set_x(10)
            continue

        # 5. Empty lines
        if not line.strip():
            pdf.ln(3)
            continue

        # 6. Skip image tags since we embed the image directly later
        if line.strip().startswith('![') or line.strip().startswith('<img'):
            continue

        # 7. Standard Paragraphs
        pdf.set_font('helvetica', '', 10)
        parts = line.split('**')
        is_bold = False
        for part in parts:
            if is_bold:
                pdf.set_font('helvetica', 'B', 10)
            else:
                pdf.set_font('helvetica', '', 10)
            
            subparts = part.split('`')
            is_code = False
            for subpart in subparts:
                if is_code:
                    pdf.set_font('courier', '', 9.5)
                    pdf.set_text_color(160, 20, 50)
                else:
                    pdf.set_font('helvetica', 'B' if is_bold else '', 10)
                    pdf.set_text_color(0, 0, 0)
                pdf.write(5, clean_text(subpart))
                is_code = not is_code
            is_bold = not is_bold
        pdf.ln(5)

def main():
    pdf = ProjectPDF()
    
    # ─── COVER PAGE ───
    pdf.add_page()
    pdf.set_fill_color(18, 30, 49) # Deep background
    pdf.rect(0, 0, 210, 297, 'F')
    
    pdf.set_text_color(255, 255, 255)
    pdf.ln(40)
    pdf.set_font('helvetica', 'B', 32)
    pdf.cell(0, 15, 'AI BRAVO', ln=1, align='C')
    
    pdf.set_font('helvetica', 'B', 14)
    pdf.set_text_color(0, 200, 180) # Neon Teal Accent
    pdf.cell(0, 10, 'Advanced AI Trading & Financial Intelligence Engine', ln=1, align='C')
    
    pdf.ln(30)
    pdf.set_font('helvetica', '', 12)
    pdf.set_text_color(220, 220, 220)
    pdf.cell(0, 8, 'Comprehensive Technical Manual & User Guide', ln=1, align='C')
    pdf.cell(0, 8, 'Enabling Event-Driven Quant Strategy Execution with MT5 & Hermes Agent', ln=1, align='C')
    
    pdf.ln(80)
    pdf.set_font('helvetica', 'I', 10)
    pdf.set_text_color(180, 180, 180)
    pdf.cell(0, 6, 'Prepared for Project M5 System Architecture', ln=1, align='C')
    pdf.cell(0, 6, 'Date: May 24, 2026', ln=1, align='C')
    pdf.cell(0, 6, 'Status: Active Deployment (v2.0)', ln=1, align='C')
    
    # ─── MOCKUP IMAGE PAGE ───
    pdf.add_page()
    pdf.set_font('helvetica', 'B', 14)
    pdf.set_text_color(16, 44, 87)
    pdf.cell(0, 10, 'AI Bravo Platform Dashboard UI Preview', ln=1, align='C')
    pdf.ln(5)
    
    # Find generated mockup image
    brain_dir = "/Users/dhanush/.gemini/antigravity-ide/brain/5e16e77d-227e-49d4-b008-b411e2032492"
    image_paths = glob.glob(os.path.join(brain_dir, "ai_bravo_dashboard_mockup*.png"))
    
    if image_paths:
        mockup_image = image_paths[0]
        pdf.image(mockup_image, x=15, y=35, w=180)
        pdf.set_y(220)
        pdf.set_font('helvetica', 'I', 9)
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(0, 4.5, "Figure 1: AI Bravo central dashboard mockup. Built with Next.js, FastAPI, and WebSockets. Displays AI pipeline health, real-time performance curves, dynamic Kelly sizing scales, and active trade toggles.", align='C')
    else:
        pdf.cell(0, 10, '[Visual Dashboard Mockup Image Not Found]', ln=1, align='C')
        
    # ─── SECTION 1: README.md ───
    pdf.add_page()
    pdf.set_font('helvetica', 'B', 22)
    pdf.set_text_color(16, 44, 87)
    pdf.cell(0, 15, 'Section 1: Technical Documentation', ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)
    render_markdown_file(pdf, 'README.md')
    
    # ─── SECTION 2: MANUAL.md ───
    pdf.add_page()
    pdf.set_font('helvetica', 'B', 22)
    pdf.set_text_color(16, 44, 87)
    pdf.cell(0, 15, 'Section 2: User Manual & Quickstart', ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)
    render_markdown_file(pdf, 'MANUAL.md')
    
    # ─── SECTION 3: AI_SUBSCRIPTIONS.md ───
    pdf.add_page()
    pdf.set_font('helvetica', 'B', 22)
    pdf.set_text_color(16, 44, 87)
    pdf.cell(0, 15, 'Section 3: AI Subscriptions & API Keys', ln=1)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)
    render_markdown_file(pdf, 'AI_SUBSCRIPTIONS.md')
    
    # Output to file
    output_filename = 'Project_Documentation.pdf'
    pdf.output(output_filename)
    print(f"Success: Generated PDF saved as '{output_filename}'")

if __name__ == '__main__':
    main()
