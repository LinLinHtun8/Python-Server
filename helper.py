import pandas as pd
from docx import Document as docx
from PyPDF2 import PdfReader as PyPDF2
import os

def read_csv(file_path):
    df = pd.read_csv(file_path)
    return '\n'.join([f"Scam Number: {row['PhoneNumber']}" for index, row in df.iterrows()])

def read_txt(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()


def read_docx(file_path):
    doc = docx.Document(file_path)
    return '\n'.join([para.text for para in doc.paragraphs])

def read_pdf(file_path):
    with open(file_path, 'rb') as f:
        reader = PyPDF2.PdfReader(f)
        text = ''
        for page in reader.pages:
            text += page.extract_text() + '\n'
        return text

def load_all_documents():
    folder = "files"
    combined_text = ""
    for filename in os.listdir(folder):
        path = os.path.join(folder, filename)
        if filename.endswith('.csv'):
            combined_text += read_csv(path) + "\n"
        elif filename.endswith('.docx'):
            combined_text += read_docx(path) + "\n"
        elif filename.endswith('.pdf'):
            combined_text += read_pdf(path) + "\n"
        elif filename.endswith('.txt'):
            combined_text += read_txt(path) + "\n"
    return combined_text
