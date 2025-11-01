import streamlit as st
import pdf2image
import io
import json
import base64
import os
import logging
import google.generativeai as genai
from typing import Optional, List, Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_FILE_TYPES = ["pdf"]
MAX_RETRIES = 3

# Initialize API key and model
def initialize_gemini() -> Optional[Any]:
    """Initialize Gemini API with proper error handling."""
    api_key = None
    
    try:
        api_key = st.secrets.get("GOOGLE_API_KEY")
    except Exception as e:
        logger.info(f"Secrets not available: {e}")
    
    if not api_key:
        api_key = os.getenv("GOOGLE_API_KEY")
    
    if not api_key:
        st.error(
            "🔑 Google API key not found. Please configure GOOGLE_API_KEY in environment variables or Streamlit secrets."
        )
        st.stop()
        return None
    
    try:
        genai.configure(api_key=api_key)
        return genai.GenerativeModel('gemini-2.0-flash')
    except Exception as e:
        logger.error(f"Failed to initialize Gemini: {e}")
        st.error(f"Failed to initialize AI model: {str(e)}")
        st.stop()
        return None

model = initialize_gemini()
# Define cached functions with proper error handling
@st.cache_data(show_spinner=False)
def get_gemini_response(input_text: str, pdf_content: List[Dict], prompt: str) -> str:
    """Get response from Gemini API with error handling."""
    if not model:
        return "ERROR: AI model not available."
    
    try:
        with st.spinner("Analyzing resume..."):
            response = model.generate_content([input_text, pdf_content[0], prompt])
            if not response or not response.text:
                return "ERROR: No response received from AI model."
            return response.text
    except Exception as e:
        logger.error(f"Gemini API error: {e}")
        return f"ERROR: Failed to analyze resume. Please try again."

@st.cache_data(show_spinner=False)
def get_gemini_response_keywords(input_text: str, pdf_content: List[Dict], prompt: str) -> Optional[Dict]:
    """Get keywords response from Gemini API with JSON parsing."""
    if not model:
        return None
    
    try:
        with st.spinner("Extracting keywords..."):
            response = model.generate_content([input_text, pdf_content[0], prompt])
            if not response or not response.text:
                return None
            
            # Try to parse JSON from response
            response_text = response.text.strip()
            
            # Remove markdown code blocks if present
            if response_text.startswith('```json'):
                response_text = response_text[7:-3]
            elif response_text.startswith('```'):
                response_text = response_text[3:-3]
            
            return json.loads(response_text)
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing error: {e}")
        return None
    except Exception as e:
        logger.error(f"Keywords extraction error: {e}")
        return None

@st.cache_data(show_spinner=False)
def input_pdf_setup(uploaded_file) -> Optional[List[Dict]]:
    """Process uploaded PDF with validation and error handling."""
    if not uploaded_file:
        raise ValueError("No file uploaded")
    
    # Validate file size
    if uploaded_file.size > MAX_FILE_SIZE:
        raise ValueError(f"File size exceeds {MAX_FILE_SIZE // (1024*1024)}MB limit")
    
    try:
        with st.spinner("Processing PDF..."):
            # Read file content
            file_bytes = uploaded_file.read()
            
            # Convert PDF to image
            images = pdf2image.convert_from_bytes(file_bytes)
            if not images:
                raise ValueError("Could not extract pages from PDF")
            
            first_page = images[0]
            
            # Convert to JPEG
            img_byte_arr = io.BytesIO()
            first_page.save(img_byte_arr, format='JPEG', quality=85, optimize=True)
            img_data = img_byte_arr.getvalue()
            
            # Clean up
            img_byte_arr.close()
            
            return [{
                "mime_type": "image/jpeg",
                "data": base64.b64encode(img_data).decode()
            }]
            
    except Exception as e:
        logger.error(f"PDF processing error: {e}")
        raise ValueError(f"Failed to process PDF: {str(e)}")

def validate_inputs(job_description: str, uploaded_file) -> bool:
    """Validate user inputs."""
    if not job_description or len(job_description.strip()) < 10:
        st.error("Please provide a detailed job description (minimum 10 characters).")
        return False
    
    if not uploaded_file:
        st.error("Please upload a PDF resume.")
        return False
    
    return True

# Streamlit App Configuration
st.set_page_config(
    page_title="ATS Resume Scanner",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Header
st.title("🎯 ATS Resume Scanner")
st.markdown("*Analyze your resume against job descriptions using AI*")

# Initialize session state
if 'resume' not in st.session_state:
    st.session_state.resume = None
if 'analysis_count' not in st.session_state:
    st.session_state.analysis_count = 0

# Input section
with st.container():
    st.subheader("📝 Input Details")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        input_text = st.text_area(
            "Job Description",
            placeholder="Paste the complete job description here...",
            height=200,
            key="input",
            help="Provide a detailed job description for accurate analysis"
        )
    
    with col2:
        uploaded_file = st.file_uploader(
            "Upload Resume (PDF)",
            type=ALLOWED_FILE_TYPES,
            help=f"Maximum file size: {MAX_FILE_SIZE // (1024*1024)}MB"
        )
        
        if uploaded_file:
            st.success(f"✅ {uploaded_file.name} uploaded successfully")
            st.session_state.resume = uploaded_file
            
            # Display file info
            file_size = uploaded_file.size / 1024
            st.caption(f"File size: {file_size:.1f} KB")

# Analysis buttons
st.subheader("🔍 Analysis Options")

col1, col2, col3 = st.columns(3, gap="medium")

with col1:
    submit1 = st.button(
        "📊 Resume Analysis",
        help="Get detailed evaluation of resume against job requirements",
        use_container_width=True
    )

with col2:
    submit2 = st.button(
        "🔑 Extract Keywords",
        help="Identify missing skills and keywords",
        use_container_width=True
    )

with col3:
    submit3 = st.button(
        "📈 Match Percentage",
        help="Calculate resume-job description match score",
        use_container_width=True
    )

input_prompt1 = """
 You are an experienced Technical Human Resource Manager, your task is to review the provided resume against the job description. 
 Please share your professional evaluation on whether the candidate's profile aligns with the role. 
 Highlight the strengths and weaknesses of the applicant in relation to the specified job requirements.
"""

input_prompt2 = """
As an expert ATS (Applicant Tracking System) scanner with an in-depth understanding of AI and ATS functionality, 
your task is to evaluate a resume against a provided job description. Please identify the specific skills and keywords 
necessary to maximize the impact of the resume and provide response in json format as {Technical Skills:[], Analytical Skills:[], Soft Skills:[]}.
Note: Please do not make up the answer only answer from job description provided"""

input_prompt3 = """
You are a skilled ATS (Applicant Tracking System) scanner with a deep understanding of data science and ATS functionality, 
your task is to evaluate the resume against the provided job description. Give me the percentage of match if the resume matches
the job description. First the output should come as percentage and then keywords missing and last final thoughts.
"""

# Handle button clicks
if any([submit1, submit2, submit3]):
    if not validate_inputs(input_text, st.session_state.resume):
        st.stop()
    
    try:
        pdf_content = input_pdf_setup(st.session_state.resume)
        st.session_state.analysis_count += 1
        
        if submit1:
            st.subheader("📊 Resume Analysis Results")
            response = get_gemini_response(input_prompt1, pdf_content, input_text)
            if response.startswith("ERROR:"):
                st.error(response)
            else:
                st.markdown(response)
        
        elif submit2:
            st.subheader("🔑 Skills & Keywords Analysis")
            response = get_gemini_response_keywords(input_prompt2, pdf_content, input_text)
            
            if response:
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.markdown("**🔧 Technical Skills**")
                    if response.get('Technical Skills'):
                        for skill in response['Technical Skills']:
                            st.markdown(f"• {skill}")
                    else:
                        st.info("No technical skills identified")
                
                with col2:
                    st.markdown("**📈 Analytical Skills**")
                    if response.get('Analytical Skills'):
                        for skill in response['Analytical Skills']:
                            st.markdown(f"• {skill}")
                    else:
                        st.info("No analytical skills identified")
                
                with col3:
                    st.markdown("**🤝 Soft Skills**")
                    if response.get('Soft Skills'):
                        for skill in response['Soft Skills']:
                            st.markdown(f"• {skill}")
                    else:
                        st.info("No soft skills identified")
            else:
                st.error("Failed to extract keywords. Please try again.")
        
        elif submit3:
            st.subheader("📈 Match Analysis")
            response = get_gemini_response(input_prompt3, pdf_content, input_text)
            if response.startswith("ERROR:"):
                st.error(response)
            else:
                st.markdown(response)
    
    except Exception as e:
        logger.error(f"Analysis error: {e}")
        st.error(f"An error occurred during analysis: {str(e)}")

# Footer
st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: #666;'>" 
    "🤖 Powered by Google Gemini AI | Built with Streamlit" 
    "</div>", 
    unsafe_allow_html=True
)
