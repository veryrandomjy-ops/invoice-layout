# 发票排版工具

在 A4 纸上自动排列多张 PDF 格式发票，支持打印输出。

## 功能

- **自动/手动排版** — 自动均分排列，或手动指定行列数
- **多份打印** — 一式多份，自定义打印份数
- **同比例缩放** — 50%~150% 无极缩放，内容清晰不截断
- **纸张选择** — 支持 A4 / Letter，纵向 / 横向
- **中英双语** — 一键切换界面语言
- **直接打印** — 一键调用 Windows 系统打印对话框

## 运行环境

- Windows 7 / 10 / 11
- 无需安装 Python，直接运行 `dist2/InvoiceLayout.exe`

## 使用方式

### 方式一：运行 exe

直接双击 `dist2/InvoiceLayout.exe`

### 方式二：从源码运行

```bash
pip install pymupdf reportlab pillow
python invoice_layout.py
```

## 打包

```bash
pip install pyinstaller
python build.py
```

打包产物在 `dist2/` 目录下。
