"""
PDF 发票 A4 排版工具  |  PDF Invoice A4 Layout Tool
将多张 PDF 发票排列在 A4/Letter 纸上，支持自动/手动布局、一式多份、同比例缩放、中英文切换、直接打印。
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import math
import threading
import json
import fitz
from reportlab.lib.pagesizes import A4, LETTER, landscape as rl_landscape
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.utils import ImageReader
from PIL import Image, ImageTk, ImageDraw
import io
import tempfile
import ctypes

# ── Paper sizes (pt) ───────────────────────────────────────────────────────
PAPER_SIZES = {
    "A4":        A4,
    "Letter":     LETTER,
}
PREVIEW_DPI = 96

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             ".invoice_layout_settings.json")

# ── Translations ────────────────────────────────────────────────────────────
T = {
    "zh": {
        "title":              "PDF 发票排版工具",
        "add_btn":           "添加 PDF",
        "clear_btn":         "清空",
        "export_btn":        "导出 PDF",
        "print_btn":         "打印",
        "list_label":        " 已添加的发票 ",
        "remove_btn":       "删除选中",
        "settings_label":    " 排版设置 ",
        "mode_label":        "布局：",
        "mode_auto":         "自动",
        "mode_manual":      "手动",
        "rows_label":        "行数",
        "cols_label":        "列数",
        "copies_label":      "每张份数",
        "copies_suffix":     "份",
        "margin_label":      "边距(mm)",
        "gap_label":         "间距(mm)",
        "scale_label":       "缩放",
        "paper_label":       "纸张",
        "orientation_label":  "方向",
        "preview_btn":       "刷新预览",
        "preview_title":     "预览（首页）",
        "print_prev_title":  "打印预览",
        "status_0":         "共 0 张发票",
        "status_fmt":       "{n} 张发票 × {copies} 份 = {slots} 格位  |  约 {pages} 页",
        "export_title":      "保存排版 PDF",
        "export_warn":       "请先添加发票 PDF！",
        "export_gen":        "正在生成 PDF...",
        "export_progress":   "处理中... {done}/{total}",
        "export_done":       "导出完成：{name}",
        "export_fail":       "导出失败",
        "export_ask":       "PDF 已保存到：\n{path}\n\n是否打开？",
        "select_pdf":        "选择发票 PDF 文件",
        "pdf_filter":        "PDF 文件",
        "all_filter":        "所有文件",
        "lang_label":        "语言",
        "error_preview":     "预览错误",
        "error_export":      "导出失败",
        "print_ask":        "即将打印 {pages} 页，是否继续？",
        "printing":          "正在发送到打印机...",
        "print_done":        "已发送到打印机",
        "print_error":       "打印失败：{err}",
        "preview_full":      "预览（全部 {pages} 页）",
        "print_dlg_print":   "打印",
        "print_dlg_cancel":  "取消",
        "print_dlg_page":    "第 {cur}/{total} 页",
    },
    "en": {
        "title":              "PDF Invoice Layout",
        "add_btn":           "Add PDFs",
        "clear_btn":         "Clear",
        "export_btn":        "Export PDF",
        "print_btn":         "Print",
        "list_label":        " Invoices ",
        "remove_btn":        "Remove",
        "settings_label":    " Layout Settings ",
        "mode_label":        "Mode:",
        "mode_auto":         "Auto",
        "mode_manual":       "Manual",
        "rows_label":        "Rows",
        "cols_label":        "Cols",
        "copies_label":      "Copies",
        "copies_suffix":     "/invoice",
        "margin_label":       "Margin(mm)",
        "gap_label":          "Gap(mm)",
        "scale_label":        "Scale",
        "paper_label":        "Paper",
        "orientation_label":   "Orient.",
        "preview_btn":        "Refresh",
        "preview_title":      "Preview (Page 1)",
        "print_prev_title":   "Print Preview",
        "status_0":          "0 invoices",
        "status_fmt":        "{n} invoices × {copies} copies = {slots} slots  |  ~{pages} page(s)",
        "export_title":       "Save Layout PDF",
        "export_warn":        "Please add invoice PDFs first!",
        "export_gen":         "Generating PDF...",
        "export_progress":    "Processing... {done}/{total}",
        "export_done":        "Done: {name}",
        "export_fail":        "Export failed",
        "export_ask":         "PDF saved to:\n{path}\n\nOpen now?",
        "select_pdf":         "Select Invoice PDFs",
        "pdf_filter":         "PDF Files",
        "all_filter":         "All Files",
        "lang_label":         "Lang",
        "error_preview":      "Preview Error",
        "error_export":       "Export Failed",
        "print_ask":         "About to print {pages} page(s). Continue?",
        "printing":           "Sending to printer...",
        "print_done":         "Sent to printer",
        "print_error":        "Print failed: {err}",
        "preview_full":       "Preview (all {pages} page(s))",
        "print_dlg_print":    "Print",
        "print_dlg_cancel":   "Cancel",
        "print_dlg_page":     "Page {cur}/{total}",
    },
}

def t(lang, key, **fmt):
    text = T.get(lang, T["en"]).get(key, key)
    if fmt:
        text = text.format(**fmt)
    return text


def load_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
            return d
    except Exception:
        return {"lang": "zh", "paper": "A4", "orientation": "portrait"}


def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _paper_wh(paper_size, orientation):
    """Return (width_pt, height_pt) for given paper size and orientation."""
    pw, ph = PAPER_SIZES.get(paper_size, A4)
    if orientation == "landscape":
        pw, ph = ph, pw
    return pw, ph


def pdf_page_to_pil(pdf_path, page_num=0, dpi=72):
    doc = fitz.open(pdf_path)
    page = doc[page_num]
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    doc.close()
    return img


def compute_auto_layout(n):
    if n == 0:
        return 1, 1
    cols = math.ceil(math.sqrt(n))
    rows = math.ceil(n / cols)
    return rows, cols


def layout_invoices(pdf_paths, rows, cols, margin_mm=5.0, gap_mm=3.0,
                    copies=1, scale_percent=100, paper_size="A4",
                    orientation="portrait", output_path="", progress_callback=None):
    """Generate layout PDF."""
    expanded_paths = []
    for p in pdf_paths:
        for _ in range(max(1, copies)):
            expanded_paths.append(p)

    pw, ph = _paper_wh(paper_size, orientation)
    page_size = (pw, ph)

    mm2pt = 72 / 25.4
    margin = margin_mm * mm2pt
    gap = gap_mm * mm2pt
    cell_w = (pw - 2 * margin - (cols - 1) * gap) / cols
    cell_h = (ph - 2 * margin - (rows - 1) * gap) / rows
    scale_factor = scale_percent / 100.0

    c = rl_canvas.Canvas(output_path, pagesize=page_size)
    total = len(expanded_paths)
    per_page = rows * cols
    page_count = math.ceil(total / per_page)
    render_cache = {}
    render_dpi = 200

    for page_idx in range(page_count):
        if page_idx > 0:
            c.showPage()
        batch = expanded_paths[page_idx * per_page : (page_idx + 1) * per_page]
        for idx, pdf_path in enumerate(batch):
            overall_idx = page_idx * per_page + idx
            if progress_callback:
                progress_callback(overall_idx + 1, total)
            r = idx // cols
            col = idx % cols
            x = margin + col * (cell_w + gap)
            y = ph - margin - (r + 1) * cell_h - r * gap
            try:
                if pdf_path not in render_cache:
                    render_cache[pdf_path] = pdf_page_to_pil(pdf_path, dpi=render_dpi)
                img = render_cache[pdf_path]
                iw, ih = img.size
                pt_per_px = 72.0 / render_dpi
                img_w_pt = iw * pt_per_px
                img_h_pt = ih * pt_per_px
                fit_scale = min(cell_w / img_w_pt, cell_h / img_h_pt)
                final_scale = fit_scale * scale_factor
                draw_w = max(img_w_pt * final_scale, 1)
                draw_h = max(img_h_pt * final_scale, 1)
                if draw_w > cell_w or draw_h > cell_h:
                    clamp_scale = min(cell_w / draw_w, cell_h / draw_h)
                    draw_w *= clamp_scale
                    draw_h *= clamp_scale
                dx = (cell_w - draw_w) / 2
                dy = (cell_h - draw_h) / 2
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                buf.seek(0)
                c.drawImage(ImageReader(buf), x + dx, y + dy,
                            width=draw_w, height=draw_h, preserveAspectRatio=True)
            except Exception:
                c.setFont("Helvetica", 8)
                c.drawString(x + 2, y + cell_h / 2,
                             f"Error: {os.path.basename(pdf_path)}")
        filled = len(batch)
        if filled > 0:
            c.setStrokeColorRGB(0.85, 0.85, 0.85)
            c.setLineWidth(0.3)
            for idx in range(filled):
                r = idx // cols
                col = idx % cols
                sx = margin + col * (cell_w + gap)
                sy = ph - margin - (r + 1) * cell_h - r * gap
                c.rect(sx, sy, cell_w, cell_h)
    c.save()
    if progress_callback:
        progress_callback(total, total)


def render_preview(pdf_paths, rows, cols, margin_mm=5.0, gap_mm=3.0,
                   copies=1, scale_percent=100, paper_size="A4",
                   orientation="portrait"):
    """Render a preview image of the layout (all pages, tiled vertically)."""
    expanded = []
    for p in pdf_paths:
        for _ in range(max(1, copies)):
            expanded.append(p)
    pw, ph = _paper_wh(paper_size, orientation)
    preview_w = int(pw * PREVIEW_DPI / 72)
    preview_h = int(ph * PREVIEW_DPI / 72)
    preview_scale = preview_w / pw

    mm2pt = 72 / 25.4
    margin = margin_mm * mm2pt
    gap = gap_mm * mm2pt
    cell_w = (pw - 2 * margin - (cols - 1) * gap) / cols
    cell_h = (ph - 2 * margin - (rows - 1) * gap) / rows
    scale_factor = scale_percent / 100.0
    per_page = rows * cols
    total_slots = len(expanded)
    page_count = math.ceil(total_slots / per_page) if total_slots > 0 else 1

    # Canvas: concatenate all pages vertically
    canvas_h = preview_h * page_count
    canvas_img = Image.new("RGB", (preview_w, canvas_h), "white")
    draw_all = ImageDraw.Draw(canvas_img)

    for pg in range(page_count):
        offset_y = pg * preview_h
        batch = expanded[pg * per_page : (pg + 1) * per_page]
        for idx, pdf_path in enumerate(batch):
            r = idx // cols
            col = idx % cols
            x_pt = margin + col * (cell_w + gap)
            y_pt = margin + r * (cell_h + gap)
            px_x = int(x_pt * preview_scale)
            px_y = int(y_pt * preview_scale) + offset_y
            px_w = int(cell_w * preview_scale)
            px_h = int(cell_h * preview_scale)
            try:
                img = pdf_page_to_pil(pdf_path, dpi=96)
                iw, ih = img.size
                pt_per_px = 72.0 / 96.0
                img_w_pt = iw * pt_per_px
                img_h_pt = ih * pt_per_px
                fit_scale = min(cell_w / img_w_pt, cell_h / img_h_pt)
                final_scale = fit_scale * scale_factor
                draw_w_pt = img_w_pt * final_scale
                draw_h_pt = img_h_pt * final_scale
                if draw_w_pt > cell_w or draw_h_pt > cell_h:
                    clamp = min(cell_w / draw_w_pt, cell_h / draw_h_pt)
                    draw_w_pt *= clamp
                    draw_h_pt *= clamp
                draw_px_w = int(draw_w_pt * preview_scale)
                draw_px_h = int(draw_h_pt * preview_scale)
                disp = img.resize((draw_px_w, draw_px_h), Image.LANCZOS)
                ox = px_x + (px_w - draw_px_w) // 2
                oy = px_y + (px_h - draw_px_h) // 2
                canvas_img.paste(disp, (ox, oy))
            except Exception:
                pass
            draw_all.rectangle(
                [px_x, px_y, px_x + px_w - 1, px_y + px_h - 1],
                outline=(180, 180, 180), width=1)
        # Page separator
        if pg < page_count - 1:
            y_sep = offset_y + preview_h - 1
            draw_all.line([(0, y_sep), (preview_w, y_sep)],
                         fill=(200, 200, 200), width=1)
    return canvas_img


# ── Windows shell print helper ────────────────────────────────────────────────
SHELL32 = ctypes.windll.shell32 if os.name == "nt" else None

def windows_print_file(path):
    """Show system Print dialog for a file (Windows only)."""
    if SHELL32 is None:
        os.startfile(path)
        return
    # ShellExecuteW(hwnd, "print", path, NULL, NULL, SW_SHOWNORMAL)
    SHELL32.ShellExecuteW(0, "print", path, None, None, 1)


# ── Print Preview Dialog ───────────────────────────────────────────────────────
class PrintPreviewDialog(tk.Toplevel):
    def __init__(self, parent, pdf_path, total_pages, lang, print_callback):
        super().__init__(parent)
        self.parent = parent
        self.pdf_path = pdf_path
        self.total_pages = total_pages
        self.lang = lang
        self.print_callback = print_callback
        self.current_page = 0
        self._tk_img = None

        self.title(t(lang, "print_prev_title"))
        self.configure(bg="#555555")
        self.resizable(True, True)
        self.minsize(400, 500)

        # Preview area with scrollbar
        outer = tk.Frame(self, bg="#555555")
        outer.pack(fill=tk.BOTH, expand=True, padx=10, pady=(10, 0))

        self.canvas = tk.Canvas(outer, bg="#444444", highlightthickness=0)
        vsb = tk.Scrollbar(outer, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Button bar
        bar = tk.Frame(self, bg="#2c3e50", height=48)
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        bar.pack_propagate(False)

        self.btn_print = tk.Button(bar, font=("Microsoft YaHei", 10, "bold"),
                                   bg="#27ae60", fg="white", relief=tk.FLAT,
                                   padx=18, pady=6, cursor="hand2",
                                   command=self._on_print)
        self.btn_print.pack(side=tk.LEFT, padx=(16, 8), pady=8)

        self.btn_cancel = tk.Button(bar, font=("Microsoft YaHei", 10),
                                    bg="#95a5a6", fg="white", relief=tk.FLAT,
                                    padx=18, pady=6, cursor="hand2",
                                    command=self.destroy)
        self.btn_cancel.pack(side=tk.LEFT, padx=4, pady=8)

        # Page nav
        self.lbl_page = tk.Label(bar, font=("Microsoft YaHei", 9),
                                   bg="#2c3e50", fg="white")
        self.lbl_page.pack(side=tk.LEFT, padx=20)

        self._render_preview()
        self._update_labels()

        # Center on parent
        self.update_idletasks()
        pw = self.winfo_reqwidth()
        ph = self.winfo_reqheight()
        x = parent.winfo_rootx() + (parent.winfo_width() - pw) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - ph) // 2
        self.geometry(f"+{max(x,0)}+{max(y,0)}")

    def _render_preview(self):
        try:
            from PIL import Image as PILImage
            import fitz
            doc = fitz.open(self.pdf_path)
            pw, ph = _paper_wh("A4", "portrait")  # preview uses A4 always
            scale = 0.4
            img_w = int(pw * scale)
            img_h = int(ph * scale)
            combined = PILImage.new("RGB", (img_w, img_h * min(self.total_pages, 5)),
                                   "white")
            for i in range(min(self.total_pages, 5)):
                page = doc[i]
                mat = fitz.Matrix(scale * 72 / 72, scale * 72 / 72)
                pix = page.get_pixmap(matrix=mat, alpha=False)
                pimg = PILImage.frombytes("RGB", [pix.width, pix.height], pix.samples)
                combined.paste(pimg, (0, i * img_h))
            doc.close()
            self._tk_img = ImageTk.PhotoImage(combined)
            self.canvas.delete("all")
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self._tk_img)
            self.canvas.config(scrollregion=(0, 0, img_w, img_h * min(self.total_pages, 5)))
        except Exception as e:
            print(f"Preview render error: {e}")

    def _update_labels(self):
        self.btn_print.config(text=t(self.lang, "print_dlg_print"))
        self.btn_cancel.config(text=t(self.lang, "print_dlg_cancel"))
        self.lbl_page.config(text=t(self.lang, "print_dlg_page",
                                       cur=min(5, self.total_pages),
                                       total=self.total_pages))

    def _on_print(self):
        self.destroy()
        self.print_callback()


# ── Main Application ─────────────────────────────────────────────────────────
class InvoiceLayoutApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.settings = load_settings()
        self.lang = self.settings.get("lang", "zh")
        self.resizable(True, True)
        self.minsize(950, 680)
        self.configure(bg="#f5f5f5")
        self.pdf_paths = []
        self._preview_img = None
        self._preview_tk = None
        self.paper_var = tk.StringVar(value=self.settings.get("paper", "A4"))
        self.orientation_var = tk.StringVar(
            value=self.settings.get("orientation", "portrait"))
        self._build_ui()
        self._update_layout_options()

    # ── Language helpers ───────────────────────────────────────────────────
    def _(self, key, **fmt):
        return t(self.lang, key, **fmt)

    def _set_lang(self, lang):
        self.lang = lang
        self.settings["lang"] = lang
        save_settings(self.settings)
        self._apply_lang()

    def _apply_lang(self):
        self.lbl_title.config(text=self._("title"))
        self.btn_add.config(text=self._("add_btn"))
        self.btn_clear.config(text=self._("clear_btn"))
        self.btn_export.config(text=self._("export_btn"))
        self.btn_print.config(text=self._("print_btn"))
        self.list_frame.config(text=self._("list_label"))
        self.btn_remove.config(text=self._("remove_btn"))
        self.settings_frame.config(text=self._("settings_label"))
        self.lbl_mode.config(text=self._("mode_label"))
        self.rb_auto.config(text=self._("mode_auto"))
        self.rb_manual.config(text=self._("mode_manual"))
        self.lbl_rows.config(text=self._("rows_label"))
        self.lbl_cols.config(text=self._("cols_label"))
        self.lbl_copies.config(text=self._("copies_label"))
        self.lbl_copies_suffix.config(text=self._("copies_suffix"))
        self.lbl_margin.config(text=self._("margin_label"))
        self.lbl_gap.config(text=self._("gap_label"))
        self.lbl_scale.config(text=self._("scale_label"))
        self.lbl_paper.config(text=self._("paper_label"))
        self.lbl_orientation.config(text=self._("orientation_label"))
        self.btn_preview.config(text=self._("preview_btn"))
        self.lbl_preview_title.config(text=self._("preview_title"))

        for btn, lang in [(self.btn_zh, "zh"), (self.btn_en, "en")]:
            if self.lang == lang:
                btn.config(bg="#3498db", fg="white")
            else:
                btn.config(bg="#34495e", fg="#bdc3c7")

        self._update_status()
        self._update_layout_options()

    # ── UI build ───────────────────────────────────────────────────────────
    def _build_ui(self):
        # -- toolbar --
        toolbar = tk.Frame(self, bg="#2c3e50", pady=8)
        toolbar.pack(fill=tk.X)

        self.lbl_title = tk.Label(toolbar, font=("Microsoft YaHei", 14, "bold"),
                                  fg="white", bg="#2c3e50")
        self.lbl_title.pack(side=tk.LEFT, padx=16)

        self.btn_add = tk.Button(toolbar, font=("Microsoft YaHei", 10),
                                 bg="#27ae60", fg="white", relief=tk.FLAT,
                                 padx=12, pady=4, cursor="hand2",
                                 command=self._add_files)
        self.btn_add.pack(side=tk.LEFT, padx=8)

        self.btn_clear = tk.Button(toolbar, font=("Microsoft YaHei", 10),
                                   bg="#e74c3c", fg="white", relief=tk.FLAT,
                                   padx=12, pady=4, cursor="hand2",
                                   command=self._clear_files)
        self.btn_clear.pack(side=tk.LEFT, padx=4)

        # Language toggle
        lang_frame = tk.Frame(toolbar, bg="#2c3e50")
        lang_frame.pack(side=tk.RIGHT, padx=(0, 16))
        self.btn_zh = tk.Button(lang_frame, text="中",
                                font=("Microsoft YaHei", 9, "bold"),
                                width=2, relief=tk.FLAT, cursor="hand2",
                                command=lambda: self._set_lang("zh"))
        self.btn_zh.pack(side=tk.LEFT, padx=1)
        self.btn_en = tk.Button(lang_frame, text="EN",
                                font=("Microsoft YaHei", 9, "bold"),
                                width=2, relief=tk.FLAT, cursor="hand2",
                                command=lambda: self._set_lang("en"))
        self.btn_en.pack(side=tk.LEFT, padx=1)

        # Print button (right side, before export)
        self.btn_print = tk.Button(toolbar, font=("Microsoft YaHei", 10, "bold"),
                                    bg="#8e44ad", fg="white", relief=tk.FLAT,
                                    padx=14, pady=4, cursor="hand2",
                                    command=self._print)
        self.btn_print.pack(side=tk.RIGHT, padx=(0, 4))

        self.btn_export = tk.Button(toolbar, font=("Microsoft YaHei", 10, "bold"),
                                    bg="#2980b9", fg="white", relief=tk.FLAT,
                                    padx=16, pady=4, cursor="hand2",
                                    command=self._export)
        self.btn_export.pack(side=tk.RIGHT, padx=16)

        # -- main area --
        main = tk.Frame(self, bg="#f5f5f5")
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        left = tk.Frame(main, bg="#f5f5f5", width=320)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        left.pack_propagate(False)

        # File list
        self.list_frame = tk.LabelFrame(left, font=("Microsoft YaHei", 9, "bold"),
                                        bg="#f5f5f5", fg="#2c3e50")
        self.list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        self.file_listbox = tk.Listbox(self.list_frame, font=("Microsoft YaHei", 9),
                                       selectmode=tk.EXTENDED, bg="white",
                                       fg="#2c3e50",
                                       selectbackground="#2980b9", relief=tk.FLAT,
                                       borderwidth=1, activestyle="none")
        sb = tk.Scrollbar(self.list_frame, orient=tk.VERTICAL,
                          command=self.file_listbox.yview)
        self.file_listbox.config(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.file_listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self.btn_remove = tk.Button(self.list_frame, font=("Microsoft YaHei", 9),
                                    bg="#95a5a6", fg="white", relief=tk.FLAT,
                                    padx=8, pady=2, cursor="hand2",
                                    command=self._remove_selected)
        self.btn_remove.pack(pady=(0, 4))

        # Settings
        self.settings_frame = tk.LabelFrame(left, font=("Microsoft YaHei", 9, "bold"),
                                            bg="#f5f5f5", fg="#2c3e50")
        self.settings_frame.pack(fill=tk.X, pady=(0, 8))

        # Mode
        mode_frame = tk.Frame(self.settings_frame, bg="#f5f5f5")
        mode_frame.pack(fill=tk.X, padx=8, pady=(6, 2))
        self.lbl_mode = tk.Label(mode_frame, font=("Microsoft YaHei", 9),
                                bg="#f5f5f5")
        self.lbl_mode.pack(side=tk.LEFT)
        self.mode_var = tk.StringVar(value="auto")
        self.rb_auto = tk.Radiobutton(mode_frame, variable=self.mode_var,
                                       value="auto", font=("Microsoft YaHei", 9),
                                       bg="#f5f5f5",
                                       command=self._update_layout_options)
        self.rb_auto.pack(side=tk.LEFT, padx=4)
        self.rb_manual = tk.Radiobutton(mode_frame, variable=self.mode_var,
                                         value="manual",
                                         font=("Microsoft YaHei", 9),
                                         bg="#f5f5f5",
                                         command=self._update_layout_options)
        self.rb_manual.pack(side=tk.LEFT)

        # Grid
        grid_frame = tk.Frame(self.settings_frame, bg="#f5f5f5")
        grid_frame.pack(fill=tk.X, padx=8, pady=2)
        self.lbl_rows = tk.Label(grid_frame, font=("Microsoft YaHei", 9),
                                bg="#f5f5f5")
        self.lbl_rows.grid(row=0, column=0, sticky=tk.W, pady=1)
        self.rows_var = tk.IntVar(value=2)
        self.rows_spin = tk.Spinbox(grid_frame, from_=1, to=10,
                                    textvariable=self.rows_var,
                                    font=("Microsoft YaHei", 9), width=5,
                                    command=self._on_setting_change)
        self.rows_spin.grid(row=0, column=1, padx=8, pady=1, sticky=tk.W)
        self.lbl_cols = tk.Label(grid_frame, font=("Microsoft YaHei", 9),
                                bg="#f5f5f5")
        self.lbl_cols.grid(row=0, column=2, sticky=tk.W, padx=(12, 0), pady=1)
        self.cols_var = tk.IntVar(value=2)
        self.cols_spin = tk.Spinbox(grid_frame, from_=1, to=10,
                                    textvariable=self.cols_var,
                                    font=("Microsoft YaHei", 9), width=5,
                                    command=self._on_setting_change)
        self.cols_spin.grid(row=0, column=3, padx=8, pady=1, sticky=tk.W)

        # Copies
        copies_frame = tk.Frame(self.settings_frame, bg="#f5f5f5")
        copies_frame.pack(fill=tk.X, padx=8, pady=2)
        self.lbl_copies = tk.Label(copies_frame,
                                   font=("Microsoft YaHei", 9, "bold"),
                                   bg="#f5f5f5", fg="#e74c3c")
        self.lbl_copies.pack(side=tk.LEFT)
        self.copies_var = tk.IntVar(value=1)
        tk.Spinbox(copies_frame, from_=1, to=99,
                    textvariable=self.copies_var, font=("Microsoft YaHei", 9),
                    width=5, command=self._on_setting_change
                    ).pack(side=tk.LEFT, padx=8)
        self.lbl_copies_suffix = tk.Label(copies_frame,
                                          font=("Microsoft YaHei", 8),
                                          bg="#f5f5f5", fg="#7f8c8d")
        self.lbl_copies_suffix.pack(side=tk.LEFT)

        # Margins
        margin_frame = tk.Frame(self.settings_frame, bg="#f5f5f5")
        margin_frame.pack(fill=tk.X, padx=8, pady=2)
        self.lbl_margin = tk.Label(margin_frame, font=("Microsoft YaHei", 9),
                                   bg="#f5f5f5")
        self.lbl_margin.grid(row=0, column=0, sticky=tk.W, pady=1)
        self.margin_var = tk.DoubleVar(value=5.0)
        tk.Spinbox(margin_frame, from_=0, to=30, increment=1.0,
                    textvariable=self.margin_var, font=("Microsoft YaHei", 9),
                    width=5, command=self._on_setting_change
                    ).grid(row=0, column=1, padx=8, pady=1, sticky=tk.W)
        self.lbl_gap = tk.Label(margin_frame, font=("Microsoft YaHei", 9),
                                bg="#f5f5f5")
        self.lbl_gap.grid(row=0, column=2, padx=(12, 0), sticky=tk.W, pady=1)
        self.gap_var = tk.DoubleVar(value=3.0)
        tk.Spinbox(margin_frame, from_=0, to=20, increment=1.0,
                    textvariable=self.gap_var, font=("Microsoft YaHei", 9),
                    width=5, command=self._on_setting_change
                    ).grid(row=0, column=3, padx=8, pady=1, sticky=tk.W)

        # Scale
        scale_frame = tk.Frame(self.settings_frame, bg="#f5f5f5")
        scale_frame.pack(fill=tk.X, padx=8, pady=(6, 2))
        self.lbl_scale = tk.Label(scale_frame,
                                 font=("Microsoft YaHei", 9, "bold"),
                                 bg="#f5f5f5", fg="#2980b9")
        self.lbl_scale.pack(side=tk.LEFT)
        self.scale_var = tk.IntVar(value=100)
        self.scale_slider = tk.Scale(
            scale_frame, from_=50, to=150, orient=tk.HORIZONTAL,
            variable=self.scale_var, length=120, bg="#f5f5f5",
            highlightthickness=0, font=("Microsoft YaHei", 8),
            command=lambda v: self._on_setting_change())
        self.scale_slider.pack(side=tk.LEFT, padx=4)
        self.lbl_scale_val = tk.Label(scale_frame, text="100%",
                                      font=("Microsoft YaHei", 9, "bold"),
                                      bg="#f5f5f5", fg="#2980b9", width=6)
        self.lbl_scale_val.pack(side=tk.LEFT)

        # Paper size & orientation
        paper_frame = tk.Frame(self.settings_frame, bg="#f5f5f5")
        paper_frame.pack(fill=tk.X, padx=8, pady=(4, 2))
        self.lbl_paper = tk.Label(paper_frame, font=("Microsoft YaHei", 9),
                                  bg="#f5f5f5")
        self.lbl_paper.pack(side=tk.LEFT)
        self.opt_paper = tk.OptionMenu(paper_frame, self.paper_var,
                                        "A4", "Letter")
        self.opt_paper.config(font=("Microsoft YaHei", 9), bg="#f5f5f5",
                              highlightthickness=0, width=6)
        self.opt_paper.pack(side=tk.LEFT, padx=(4, 12))
        self.lbl_orientation = tk.Label(paper_frame, font=("Microsoft YaHei", 9),
                                        bg="#f5f5f5")
        self.lbl_orientation.pack(side=tk.LEFT)
        self.opt_orient = tk.OptionMenu(paper_frame, self.orientation_var,
                                          "portrait", "landscape")
        self.opt_orient.config(font=("Microsoft YaHei", 9), bg="#f5f5f5",
                               highlightthickness=0, width=9)
        self.opt_orient.pack(side=tk.LEFT, padx=4)
        # Trace changes to update preview
        self.orientation_var.trace_add("write",
             lambda *a: self._on_setting_change())
        self.paper_var.trace_add("write",
             lambda *a: self._on_setting_change())

        # Refresh button
        self.btn_preview = tk.Button(self.settings_frame,
                                     font=("Microsoft YaHei", 9),
                                     bg="#8e44ad", fg="white", relief=tk.FLAT,
                                     padx=10, pady=3, cursor="hand2",
                                     command=self._refresh_preview)
        self.btn_preview.pack(pady=(6, 8))

        # Status
        self.status_lbl = tk.Label(left, font=("Microsoft YaHei", 9),
                                   fg="#7f8c8d", bg="#f5f5f5")
        self.status_lbl.pack()

        # Right: preview
        right = tk.Frame(main, bg="#ecf0f1", relief=tk.SUNKEN, bd=1)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.lbl_preview_title = tk.Label(right, font=("Microsoft YaHei", 10),
                                          fg="#7f8c8d", bg="#ecf0f1")
        self.lbl_preview_title.pack(pady=(8, 0))
        self.preview_canvas = tk.Canvas(right, bg="#dfe6e9",
                                         highlightthickness=0)
        self.preview_canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.preview_canvas.bind("<Configure>", self._on_canvas_resize)

        # Progress
        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill=tk.X, padx=10, pady=(0, 6))
        self.progress_lbl = tk.Label(self, font=("Microsoft YaHei", 9),
                                     fg="#2c3e50", bg="#f5f5f5")
        self.progress_lbl.pack(pady=(0, 4))

        self._apply_lang()

    # ── Logic ───────────────────────────────────────────────────────────────
    def _update_layout_options(self):
        is_manual = self.mode_var.get() == "manual"
        state = tk.NORMAL if is_manual else tk.DISABLED
        self.rows_spin.config(state=state)
        self.cols_spin.config(state=state)
        if not is_manual:
            n = len(self.pdf_paths) * max(1, int(self.copies_var.get()))
            rows, cols = compute_auto_layout(n if n > 0 else 4)
            self.rows_var.set(rows)
            self.cols_var.set(cols)

    def _get_layout(self):
        if self.mode_var.get() == "auto":
            n = len(self.pdf_paths) * max(1, int(self.copies_var.get()))
            return compute_auto_layout(max(n, 1))
        return int(self.rows_var.get()), int(self.cols_var.get())

    def _add_files(self):
        paths = filedialog.askopenfilenames(
            title=self._("select_pdf"),
            filetypes=[(self._("pdf_filter"), "*.pdf"),
                       (self._("all_filter"), "*.*")])
        for p in paths:
            if p not in self.pdf_paths:
                self.pdf_paths.append(p)
                self.file_listbox.insert(tk.END, os.path.basename(p))
        self._update_layout_options()
        self._update_status()
        self._refresh_preview()

    def _remove_selected(self):
        selected = list(self.file_listbox.curselection())
        for idx in reversed(selected):
            self.file_listbox.delete(idx)
            self.pdf_paths.pop(idx)
        self._update_layout_options()
        self._update_status()
        self._refresh_preview()

    def _clear_files(self):
        self.pdf_paths.clear()
        self.file_listbox.delete(0, tk.END)
        self._update_layout_options()
        self._update_status()
        self.preview_canvas.delete("all")
        self._preview_img = None

    def _update_status(self):
        n = len(self.pdf_paths)
        copies = max(1, int(self.copies_var.get()))
        total_slots = n * copies
        rows, cols = self._get_layout()
        pages = math.ceil(total_slots / max(rows * cols, 1)) if total_slots > 0 else 0
        if total_slots == 0:
            self.status_lbl.config(text=self._("status_0"))
        else:
            self.status_lbl.config(text=self._("status_fmt",
                n=n, copies=copies, slots=total_slots, pages=pages))

    def _on_setting_change(self, *_):
        val = self.scale_var.get()
        self.lbl_scale_val.config(text=f"{val}%")
        # Save paper/orientation preference
        self.settings["paper"] = self.paper_var.get()
        self.settings["orientation"] = self.orientation_var.get()
        save_settings(self.settings)
        self._update_status()
        self._refresh_preview()

    def _on_canvas_resize(self, event):
        if self._preview_img:
            self._draw_preview(self._preview_img)

    def _refresh_preview(self):
        if not self.pdf_paths:
            self.preview_canvas.delete("all")
            self._preview_img = None
            return
        rows, cols = self._get_layout()
        margin  = float(self.margin_var.get())
        gap    = float(self.gap_var.get())
        copies  = max(1, int(self.copies_var.get()))
        scale_pct = self.scale_var.get()
        paper      = self.paper_var.get()
        orientation = self.orientation_var.get()

        def do_render():
            try:
                img = render_preview(self.pdf_paths, rows, cols, margin, gap,
                                     copies=copies, scale_percent=scale_pct,
                                     paper_size=paper, orientation=orientation)
                self._preview_img = img
                self.after(0, lambda: self._draw_preview(img))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror(
                    self._("error_preview"), str(e)))
        threading.Thread(target=do_render, daemon=True).start()

    def _draw_preview(self, img):
        cw = self.preview_canvas.winfo_width()
        ch = self.preview_canvas.winfo_height()
        if cw < 10 or ch < 10:
            return
        scale = min(cw / img.width, ch / img.height) * 0.95
        nw, nh = int(img.width * scale), int(img.height * scale)
        disp   = img.resize((nw, nh), Image.LANCZOS)
        shadow = Image.new("RGB", (nw + 6, nh + 6), "#b2bec3")
        shadow.paste(disp, (3, 3))
        self._preview_tk = ImageTk.PhotoImage(shadow)
        self.preview_canvas.delete("all")
        self.preview_canvas.create_image(
            (cw - nw - 6) // 2, (ch - nh - 6) // 2,
            anchor=tk.NW, image=self._preview_tk)

    # ── Export ──────────────────────────────────────────────────────────────
    def _export(self):
        if not self.pdf_paths:
            messagebox.showwarning("Warning", self._("export_warn"))
            return
        output_path = filedialog.asksaveasfilename(
            title=self._("export_title"), defaultextension=".pdf",
            filetypes=[(self._("pdf_filter"), "*.pdf")],
            initialfile="invoice_layout.pdf")
        if not output_path:
            return
        rows, cols   = self._get_layout()
        margin      = float(self.margin_var.get())
        gap         = float(self.gap_var.get())
        copies      = max(1, int(self.copies_var.get()))
        scale_pct   = self.scale_var.get()
        paper       = self.paper_var.get()
        orientation = self.orientation_var.get()
        total_slots = len(self.pdf_paths) * copies
        self.progress["value"]    = 0
        self.progress["maximum"]  = total_slots
        self.progress_lbl.config(text=self._("export_gen"))

        def do_export():
            try:
                def on_progress(done, total):
                    self.after(0, lambda: self._update_progress(done, total))
                layout_invoices(self.pdf_paths, rows, cols,
                                margin_mm=margin, gap_mm=gap,
                                copies=copies, scale_percent=scale_pct,
                                paper_size=paper, orientation=orientation,
                                output_path=output_path,
                                progress_callback=on_progress)
                self.after(0, lambda: self._on_export_done(output_path))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror(
                    self._("error_export"), str(e)))
                self.after(0, lambda: self.progress_lbl.config(
                    text=self._("export_fail")))
        threading.Thread(target=do_export, daemon=True).start()

    def _update_progress(self, done, total):
        self.progress["value"] = done
        self.progress_lbl.config(text=self._("export_progress",
                                            done=done, total=total))

    def _on_export_done(self, output_path):
        self.progress["value"] = self.progress["maximum"]
        self.progress_lbl.config(text=self._("export_done",
            name=os.path.basename(output_path)))
        if messagebox.askyesno("OK", self._("export_ask",
                                              path=output_path)):
            os.startfile(output_path)

    # ── Print ───────────────────────────────────────────────────────────────
    def _print(self):
        """Generate temp PDF then show print preview dialog."""
        if not self.pdf_paths:
            messagebox.showwarning("Warning", self._("export_warn"))
            return
        rows, cols   = self._get_layout()
        margin      = float(self.margin_var.get())
        gap         = float(self.gap_var.get())
        copies      = max(1, int(self.copies_var.get()))
        scale_pct   = self.scale_var.get()
        paper       = self.paper_var.get()
        orientation = self.orientation_var.get()
        total_slots = len(self.pdf_paths) * copies
        per_page    = rows * cols
        page_count  = math.ceil(total_slots / per_page) if total_slots > 0 else 1

        # Ask confirmation
        if not messagebox.askyesno("Print",
                                    self._("print_ask", pages=page_count)):
            return

        self.progress["value"]   = 0
        self.progress["maximum"] = total_slots
        self.progress_lbl.config(text=self._("printing"))

        def do_print():
            try:
                tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
                tmp.close()
                tmp_path = tmp.name

                def on_progress(done, total):
                    self.after(0, lambda: self._update_progress(done, total))

                layout_invoices(self.pdf_paths, rows, cols,
                                margin_mm=margin, gap_mm=gap,
                                copies=copies, scale_percent=scale_pct,
                                paper_size=paper, orientation=orientation,
                                output_path=tmp_path,
                                progress_callback=on_progress)

                self.after(0, lambda: self._on_print_ready(tmp_path, page_count))
            except Exception as e:
                err = str(e)
                self.after(0, lambda: messagebox.showerror(
                    "Print", self._("print_error", err=err)))
                self.after(0, lambda: self.progress_lbl.config(
                    text=self._("print_error", err=err)))

        threading.Thread(target=do_print, daemon=True).start()

    def _on_print_ready(self, tmp_path, page_count):
        """Temp PDF ready — open system native print dialog directly."""
        try:
            os.startfile(tmp_path, "print")
        except Exception as e:
            messagebox.showerror("Print",
                                self._("print_error", err=str(e)))


# ── Entry point ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    try:
        app = InvoiceLayoutApp()
        app.mainloop()
    except Exception as exc:
        import traceback, pathlib
        log_path = pathlib.Path(__file__).with_suffix(".crash.log")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("=== Crash Log ===\n")
            f.write(f"Time: {traceback.format_exc()}\n")
            f.write("Full traceback:\n")
            traceback.print_exc(file=f)
        try:
            import tkinter.messagebox as mb
            mb.showerror("启动失败",
                         f"程序启动失败：\n{exc}\n\n错误日志已保存至：\n{log_path}")
        except Exception:
            pass
        raise
