import json
import os
from dotenv import load_dotenv

import streamlit as st
from docx import Document
from pypdf import PdfReader

from google import genai

from config import GEMINI_API_KEY, GEMINI_MODEL

Reports = [
    ("strengths","strengths"),
    ("gaps","gaps"),
    ("missing_or_weak_skills","Missing Or Weak Skills"),
    ("improvement_suggestion","Improvement Suggestion"),
    ("overall_summery","Overall Summery"),
]

def extract_resume_text(uploaded_file):
    '''
    This will return plane text of uploaded pdf and docx resume.
    '''
    file_name = uploaded_file.name.lower()

    if(file_name.endswith("pdf")):
        pass
    if(file_name.endswith("docx")):
        pass
    