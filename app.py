import json
import os
from dotenv import load_dotenv

import streamlit as st
from docx import Document
from pypdf import PdfReader

from google import genai

from config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client()

Report_sec = [
    ("strengths", "strengths"),
    ("gaps", "gaps"),
    ("missing_or_weak_skills", "Missing Or Weak Skills"),
    ("improvement_suggestions", "Improvement Suggestion"),
    ("overall_summary", "Overall Summery"),
]


def extract_resume_text(uploaded_file):
    """
    This will return plane text of uploaded pdf and docx resume.
    """
    file_name = uploaded_file.name.lower()

    if file_name.endswith("pdf"):
        reader = PdfReader(uploaded_file)
        pages = []
        for page in reader.pages:
            extracted_text = page.extract_text() or ""
            pages.append(extracted_text)

        whole_content = "\n".join(pages).strip()
        return whole_content

    if file_name.endswith("docx"):
        document_content = Document(uploaded_file)
        paragraphs = []

        for paragraph in document_content.paragraphs:
            paragraphs.append(paragraph.text or "")

        whole_content = "\n".join(paragraphs).strip()
        return whole_content

    return "No input has Given as CV, Please upload your CV"


def analyze_resume(resume_text, job_description):
    """
    LLM CALL NO 1 : Turn resume/cv anf JD as sturtured json
    """
    instruction = """ 
    You compare the resume against the job description provided.
    Reply with Json only With the exact keys I am going to provide you. Every value will be list of short strings.
    {
     candidate_skills : []
     candidate_experience : []
     candidate_qualification : []
     required_skills : []
     preferred_skills : []
     matching_skills : []
     missing_skills : []
     gap : []
    }
    Rules:
    - Use only information that Is actually there in the resume and job description.
    - Do not invent new skills, employers, job titles, dates etc
    - "missing_skills" Means the job description asks for it but the resume does not have it
    - Leave a list of empty When the text give Nothing to put in it.
    """
    user_message = f"""
    You compare the resume against the job description provided and reply with Json.
    Resume: {resume_text}
    Job_Description : {job_description}
    """
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=user_message,
        config={
            "system_instruction": instruction,
            "response_mime_type": "application/json",
        },
    )

    # The model replies with JSON text, so turn it into a Python dictionary.
    # return response
    json.loads(response.text)


def generate_final_report(structured_analysis):
    """LLM call #2: turn the structured JSON into a readable report."""

    instruction = """You write short, honest resume feedback for a candidate.
    You receive JSON that was built from a resume and a job description.
    Reply with JSON only, using exactly these keys. Every value is a string.
    {
      "strengths": "",
      "gaps": "",
      "missing_or_weak_skills": "",
      "improvement_suggestions": "",
      "overall_summary": ""
    }

    Rules:
    - Write the first four values as Markdown bullet lists, one point per line ("- point").
    - Write "overall_summary" as one short paragraph.
    - Never leave a value empty. If a section has nothing to report, say so in one bullet,
      such as "- Nothing further was identified from the provided resume."
    - Put specific tools and technologies in "missing_or_weak_skills", and put experience,
      qualifications and responsibilities in "gaps", so the two do not repeat each other.
    - Base everything on the JSON you are given, and do not invent anything new.
    - Never use the words "lacks", "lacking", "no experience", "no exposure",
      "does not know" or "does not have" anywhere, including the overall summary.
      You only know what this one resume mentions, not what the candidate can really do.
      Write "Apache Airflow was not identified in the provided resume" and
      "The resume does not show the 3+ years of analytics experience the role asks for".
    - Do not give a numeric score or a percentage.
    """

    # The output of the first call becomes the input of the second call.
    # The word "JSON" has to appear here too, for the same reason as above.
    user_message = f"""Turn this structured data into resume feedback and reply with JSON.
    {json.dumps(structured_analysis, indent=2)}
    """

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=user_message,
        config={
            "system_instruction": instruction,
            "response_mime_type": "application/json",
        },
    )

    report = json.loads(response.text)

    # The model is asked for strings, but it sometimes sends a list of points
    # instead. Tidy every section into a Markdown string here, so the rest of
    # the app can simply trust that all five sections are text.
    for key, _ in Report_sec:
        value = report.get(key)
        if isinstance(value, list):
            value = "\n".join("- " + str(point) for point in value)
        report[key] = value or "Nothing was reported for this section."
    return report


def create_downloadable_report(final_report):
    """Build the Markdown text for the resume_analysis.md download."""

    lines = ["# Resume Analysis"]

    for key, heading in Report_sec:
        lines.append(f"## {heading}")
        lines.append(final_report[key])
    return "\n\n".join(lines)


def main():
    st.set_page_config(page_title="AI Resume Analyzer")
    st.title("AI Resume Analyzer")
    st.write(
        "Upload your resume and paste a Job Description to identify strengths, "
        "gaps and improvement opportunities."
    )
    uploaded_file = st.file_uploader("Upload your resume", type=["pdf", "docx"])
    job_description = st.text_area("Paste the Job Description", height=250)

    if st.button("Analyze Resume"):
        # Check everything we need before spending money on an API call.
        # st.stop() ends this run of the script, so nothing below it happens.
        if uploaded_file is None:
            st.warning("Please upload your resume.")
            st.stop()

        if not job_description.strip():
            st.warning("Please paste the Job Description.")
            st.stop()

        # Step 1: Convert the uploaded resume into plain text
        resume_text = extract_resume_text(uploaded_file)

        if not resume_text:
            st.warning(
                "No text could be read from this file. This app works with "
                "text-based PDFs and DOCX files, not scanned or image-only PDFs."
            )
            st.stop()

        if not GEMINI_API_KEY:
            st.error(
                "No GEMINI API key found. Copy .env.example to .env and "
                "add your OPENAI_API_KEY."
            )
            st.stop()

        with st.spinner("Analyzing your resume..."):
            try:
                # Step 2: Ask the LLM to turn the resume and JD into structured information
                """
                {
                 candidate_skills : []
                 candidate_experience : []
                 candidate_qualification : []
                 required_skills : []
                 preferred_skills : []
                 matching_skills : []
                 missing_skills : []
                 gap : []
                }
                """
                structured_analysis = analyze_resume(
                    resume_text=resume_text, job_description=job_description
                )

                # Step 3: Use that structured information to write a readable report
                """
                {
                  "strengths": "",
                  "gaps": "",
                  "missing_or_weak_skills": "",
                  "improvement_suggestions": "",
                  "overall_summary": ""
                }
                """
                final_report = generate_final_report(structured_analysis)

            except Exception as error:
                st.error(f"The analysis failed: {error}")
                st.stop()

            # Streamlit re-runs this file on every click, including the download
            # click, so keep the report here instead of losing it.
            st.session_state["final_report"] = final_report

    # Step 4: Display the results
    if "final_report" in st.session_state:
        final_report = st.session_state["final_report"]

        st.divider()
        st.subheader("Analysis Results")

        for key, heading in Report_sec:
            st.markdown("### " + heading)
            st.markdown(final_report[key])

        #     st.download_button(
        #         "Download Report",
        #         data=create_downloadable_report(final_report),
        #         file_name="resume_analysis.md",
        #     )

        file_name = f"{os.path.splitext(uploaded_file.name)[0]}_Resume_Analysis.md"

        def download_callback():
            st.balloons()
            st.toast("Report download initiated!")

        st.download_button(
            label="Download Report",
            file_name=file_name,
            data=create_downloadable_report(final_report=final_report),
            on_click=download_callback,
            mime="text/markdown",
        )


if __name__ == "__main__":
    main()
