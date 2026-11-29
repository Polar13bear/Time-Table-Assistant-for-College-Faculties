# import tabula

# pdf_path = "data/raw/TY-A.pdf"

# tables = tabula.read_pdf(pdf_path, pages='all', multiple_tables=True)

# if len(tables) == 0:
#     print("❌ No tables found in PDF")
# else:
#     df = tables[0]
#     df.to_csv("data/processed/TY-A.csv", index=False)
#     print("✅ CSV created successfully")

import pdfplumber

with pdfplumber.open("data/raw/TY-A.pdf") as pdf:
    page = pdf.pages[0]
    text = page.extract_text()
    print(text)