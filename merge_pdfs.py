"""
merge_pdfs.py
A tool to merge images and PDFs into a single PDF report.

Revisions:
v1.0 - Initial release by Enrique.
v2.0 - Fixed "Unexpected end of stream" error for Google Pixel (PXL) images 
       by implementing memory re-encoding.
v2.1 - Added version constant and dynamic credit string concatenation.
       Fixed header hebrew file names
v2.2 - Added dynamic page numbering at the footer with RTL support and 
       adjusted image/PDF scaling to prevent overlap.
v2.3 - Migrate to venv.
"""

import os
import io
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from PIL import Image, ImageFile, ImageOps
from pypdf import PdfReader, PdfWriter, PageObject, Transformation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from bidi.algorithm import get_display

# Version
MERGER_VER = "v2.2" # Current revision
CREDIT = "Created by Enrique"
CREDIT_TEXT = f"{MERGER_VER} - {CREDIT}"

# Standard A4 Dimensions
A4_WIDTH, A4_HEIGHT = A4
TOP_MARGIN = 60 
BOTTOM_MARGIN = 40
SIDE_MARGIN = 40

# avoid Unexpected end of stream error
ImageFile.LOAD_TRUNCATED_IMAGES = True

def get_hebrew_font():
    # Finds a valid Unicode font on the system to support Hebrew
    # Common Windows paths for Arial
    paths = [
        "C:/Windows/Fonts/arialbd.ttf", # Arial Bold
        "C:/Windows/Fonts/arial.ttf",   # Arial Regular
        "C:/Windows/Fonts/msgothic.ttc" # Fallback
    ]
    
    for path in paths:
        if os.path.exists(path):
            try:
                font_tag = "HebrewFont"
                pdfmetrics.registerFont(TTFont(font_tag, path))
                return font_tag
            except:
                continue
    return "Helvetica-Bold" # Absolute fallback if no Unicode font found

HEADER_FONT = get_hebrew_font()

def create_header_overlay(text):
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=A4)
    
    # Header Background
    can.setFillColorRGB(1, 1, 1) 
    can.rect(25, A4_HEIGHT - 40, 480, 25, fill=1, stroke=0)
    
    # Header Text
    can.setFillColorRGB(1, 0, 0) 
    can.setFont(HEADER_FONT, 10)
    
    # get_display() will flip the Hebrew characters to the correct visual order
    visual_text = get_display(f"FILE: {text}")
    
    can.drawString(30, A4_HEIGHT - 32, visual_text)
    can.save()
    packet.seek(0)
    return PdfReader(packet).pages[0]

def create_footer_overlay(page_num, total_pages):
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=A4)
    can.setFont(HEADER_FONT, 8)
    can.setFillColorRGB(0.5, 0.5, 0.5)  # Grey color for footer
    
    footer_text = f"Page {page_num} of {total_pages}"
    # get_display is used here as well to ensure "of" and numbers align correctly
    visual_footer = get_display(footer_text)
    
    # Center the text at the bottom (A4 width is ~595 points)
    can.drawCentredString(A4_WIDTH / 2, 20, visual_footer)
    can.save()
    packet.seek(0)
    return PdfReader(packet).pages[0]

class ExpenseApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ExpenseMerger")
        self.root.geometry("500x400") 
        
        # --- WINDOW ICON FIX ---
        # This looks for the icon in the same folder as the script/exe
        try:
            icon_path = "merge_pdfs.ico"
            if not os.path.isabs(icon_path):
                # Handles paths correctly when running as an EXE
                base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
                icon_path = os.path.join(base_path, icon_path)
            self.root.iconbitmap(icon_path)
        except:
            pass # App will still run with default icon if file is missing
        
        # 1. Main Action Button
        self.btn = tk.Button(root, text="Select Folder & Start Merging", command=self.start_process, 
                             height=2, bg="#0078D7", fg="white", font=("Arial", 10, "bold"))
        self.btn.pack(pady=(10, 2), padx=20, fill=tk.X)
        
        # 2. Auto-open checkbox
        self.auto_open_var = tk.BooleanVar(value=True)
        self.chk_open = tk.Checkbutton(root, text="Open PDF automatically when finished", variable=self.auto_open_var)
        self.chk_open.pack(pady=2)

        # 3. Status Label
        self.status_label = tk.Label(root, text="Status: Ready", fg="blue")
        self.status_label.pack()

        # 4. Log Area - 12 lines
        self.log_area = scrolledtext.ScrolledText(root, width=60, height=12, font=("Consolas", 9))
        self.log_area.pack(pady=5, padx=10)

        # 5. Exit Button - Directly below log
        self.exit_btn = tk.Button(root, text="Exit", command=root.quit, 
                                  bg="#0078D7", fg="white", font=("Arial", 9),
                                  padx=20)
        self.exit_btn.pack(pady=(2, 0))

        # 6. Credit Line
        self.credit_label = tk.Label(root, text = CREDIT_TEXT, fg="grey", font=("Arial", 7, "italic"))
        self.credit_label.pack(side=tk.BOTTOM, pady=(0, 2))

    def log(self, message):
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.root.update_idletasks()

    def start_process(self):
        target_folder = filedialog.askdirectory(title="Select Folder with Receipts")
        if not target_folder:
            return

        self.btn.config(state=tk.DISABLED)
        self.log_area.delete(1.0, tk.END)
        
        try:
            writer = PdfWriter()
            folder_name = os.path.basename(target_folder)
            output_filename = os.path.normpath(os.path.join(target_folder, f"{folder_name}.pdf"))
            
            if os.path.exists(output_filename):
                self.log(f"Removing existing file: {output_filename}")
                os.remove(output_filename)

            files = [f for f in os.listdir(target_folder) if f.lower().endswith(('.jpg', '.jpeg', '.png', '.pdf'))]            
            all_files = sorted(files)
            
            if not all_files:
                raise Exception("No files found to process.")

            processed_pages = []

            for filename in all_files:
                self.status_label.config(text=f"Processing: {filename}")
                self.log(f"Processing: {filename}")
                file_path = os.path.join(target_folder, filename)
                if filename.lower().endswith(('.jpg', '.jpeg', '.png')):
                    try:
                        # 1. Open and force-load the image data
                        with Image.open(file_path) as img_raw:
                            img_raw.load()
                            # Fix orientation from EXIF before we strip metadata
                            img_clean = ImageOps.exif_transpose(img_raw).convert('RGB')
                        
                        # 2. RE-ENCODE 
                        # We save the image to a temporary buffer as a fresh JPEG.
                        # This removes all the "End of Stream" garbage from the original file.
                        temp_buffer = io.BytesIO()
                        img_clean.save(temp_buffer, format="JPEG", quality=95)
                        temp_buffer.seek(0)
                        
                        # 3. Use the fresh, clean image for the PDF
                        final_img = Image.open(temp_buffer)
                        
                        img_w, img_h = final_img.size

                        available_width = A4_WIDTH - (SIDE_MARGIN * 2)
                        available_height = A4_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN

                        # Calculate ratio based on the new restricted width
                        ratio = min(available_width / img_w, available_height / img_h)
                        new_w, new_h = img_w * ratio, img_h * ratio

                        img_packet = io.BytesIO()
                        can = canvas.Canvas(img_packet, pagesize=A4)

                        # Center the image horizontally within the available width
                        # and vertically within the vertical margins
                        x_position = (A4_WIDTH - new_w) / 2
                        y_position = (available_height - new_h) / 2 + BOTTOM_MARGIN

                        can.drawInlineImage(final_img, x_position, y_position, width=new_w, height=new_h)
                        can.save()
                        src_page = PdfReader(img_packet).pages[0]
                        new_page = PageObject.create_blank_page(width=A4_WIDTH, height=A4_HEIGHT)
                        new_page.merge_page(src_page)
                    except Exception as img_err:
                        self.log(f"Error on {filename}: {img_err}")
                        continue
                else:
                    temp_reader = PdfReader(file_path)
                    for page in temp_reader.pages:
                        new_page = PageObject.create_blank_page(width=A4_WIDTH, height=A4_HEIGHT)
                        src_w, src_h = float(page.mediabox.width), float(page.mediabox.height)
                        available_height = A4_HEIGHT - TOP_MARGIN - BOTTOM_MARGIN
                        scale = min(A4_WIDTH / src_w, (available_height) / src_h)
                        tx, ty = (A4_WIDTH - (src_w * scale)) / 2, (A4_HEIGHT - TOP_MARGIN - (src_h * scale)) / 2
                        new_page.merge_transformed_page(page, Transformation().scale(scale).translate(tx, ty))
                        new_page.merge_page(create_header_overlay(filename))
                        processed_pages.append(new_page)
                    continue
                new_page.merge_page(create_header_overlay(filename))
                processed_pages.append(new_page)

            total_pages = len(processed_pages)
            self.log(f"Finalizing {total_pages} pages with page numbers...")
            
            for i, page in enumerate(processed_pages):
                page_num = i + 1
                # Merge the footer onto the already processed page
                page.merge_page(create_footer_overlay(page_num, total_pages))
                writer.add_page(page)

            with open(output_filename, "wb") as f:
                writer.write(f)

            self.status_label.config(text="Status: Finished!", fg="green")
            self.log(f"\nSuccess! Created: {output_filename}")
            
            if self.auto_open_var.get():
                os.startfile(output_filename)
            else:
                messagebox.showinfo("Done", "PDF Report Created Successfully!")

        except Exception as e:
            self.log(f"Error: {e}")
            messagebox.showerror("Error", f"Failed: {e}")
        
        finally:
            self.btn.config(state=tk.NORMAL)

if __name__ == "__main__":
    root = tk.Tk()
    app = ExpenseApp(root)
    root.mainloop()