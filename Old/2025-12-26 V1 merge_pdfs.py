import os
import io
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from PIL import Image
from pypdf import PdfReader, PdfWriter, PageObject, Transformation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

# Standard A4 Dimensions
A4_WIDTH, A4_HEIGHT = A4
TOP_MARGIN = 60 

def create_header_overlay(text):
    packet = io.BytesIO()
    can = canvas.Canvas(packet, pagesize=A4)
    can.setFillColorRGB(1, 1, 1) 
    can.rect(25, A4_HEIGHT - 40, 480, 25, fill=1, stroke=0)
    can.setFillColorRGB(1, 0, 0) 
    can.setFont("Helvetica-Bold", 10)
    can.drawString(30, A4_HEIGHT - 32, f"FILE: {text}")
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
        self.credit_label = tk.Label(root, text="Created by Enrique", fg="grey", font=("Arial", 7, "italic"))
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
            
            files = [f for f in os.listdir(target_folder) if f.lower().endswith(('.jpg', '.jpeg', '.pdf'))]
            all_files = sorted(files)
            
            if not all_files:
                raise Exception("No files found to process.")

            for filename in all_files:
                self.status_label.config(text=f"Processing: {filename}")
                self.log(f"Processing: {filename}")
                file_path = os.path.join(target_folder, filename)
                
                if filename.lower().endswith(('.jpg', '.jpeg')):
                    img = Image.open(file_path).convert('RGB')
                    img_w, img_h = img.size
                    ratio = min(A4_WIDTH / img_w, (A4_HEIGHT - TOP_MARGIN - 20) / img_h)
                    new_w, new_h = img_w * ratio, img_h * ratio
                    img_packet = io.BytesIO()
                    can = canvas.Canvas(img_packet, pagesize=A4)
                    can.drawInlineImage(img, (A4_WIDTH - new_w)/2, (A4_HEIGHT - TOP_MARGIN - new_h)/2, width=new_w, height=new_h)
                    can.save()
                    src_page = PdfReader(img_packet).pages[0]
                    new_page = PageObject.create_blank_page(width=A4_WIDTH, height=A4_HEIGHT)
                    new_page.merge_page(src_page)
                else:
                    temp_reader = PdfReader(file_path)
                    for page in temp_reader.pages:
                        new_page = PageObject.create_blank_page(width=A4_WIDTH, height=A4_HEIGHT)
                        src_w, src_h = float(page.mediabox.width), float(page.mediabox.height)
                        scale = min(A4_WIDTH / src_w, (A4_HEIGHT - TOP_MARGIN - 20) / src_h)
                        tx, ty = (A4_WIDTH - (src_w * scale)) / 2, (A4_HEIGHT - TOP_MARGIN - (src_h * scale)) / 2
                        new_page.merge_transformed_page(page, Transformation().scale(scale).translate(tx, ty))
                        new_page.merge_page(create_header_overlay(filename))
                        writer.add_page(new_page)
                    continue 

                new_page.merge_page(create_header_overlay(filename))
                writer.add_page(new_page)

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