import streamlit as st
import json
import os
from typing import List, Dict, Optional
import re
from io import BytesIO, StringIO
import csv
from datetime import datetime

# PDF and Excel imports
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import openai
except ImportError:
    openai = None

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib import colors
except ImportError:
    reportlab = None

# ============================================================================
# CONFIGURATION & INITIALIZATION
# ============================================================================

st.set_page_config(
    page_title="AI Flashcard Generator — Deep Dive",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Initialize session state
if "flashcards" not in st.session_state:
    st.session_state.flashcards = []

if "current_card" not in st.session_state:
    st.session_state.current_card = 0

if "show_answer" not in st.session_state:
    st.session_state.show_answer = False

if "quiz_mode" not in st.session_state:
    st.session_state.quiz_mode = False

if "quiz_index" not in st.session_state:
    st.session_state.quiz_index = 0

if "quiz_score" not in st.session_state:
    st.session_state.quiz_score = 0

if "quiz_done" not in st.session_state:
    st.session_state.quiz_done = []

if "quiz_answers" not in st.session_state:
    st.session_state.quiz_answers = {}

if "quiz_randomized" not in st.session_state:
    st.session_state.quiz_randomized = False

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract text from PDF using pypdf."""
    if PdfReader is None:
        st.error("pypdf not installed. Install with: pip install pypdf")
        return ""
    
    try:
        pdf_reader = PdfReader(BytesIO(pdf_bytes))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        return text
    except Exception as e:
        st.error(f"Error extracting PDF: {e}")
        return ""


def extract_text_from_file(file_obj) -> str:
    """Extract text from uploaded file (.txt or .pdf)."""
    if file_obj.type == "text/plain":
        return file_obj.getvalue().decode("utf-8")
    elif file_obj.type == "application/pdf":
        return extract_text_from_pdf(file_obj.getvalue())
    else:
        st.error("Unsupported file type. Please upload .txt or .pdf")
        return ""


def generate_flashcards_with_llm(
    text: str,
    num_cards: int,
    difficulty: str,
    api_key: Optional[str] = None
) -> List[Dict]:
    """
    Generate flashcards using OpenAI API.
    Falls back to mock data if API key is missing or API fails.
    """
    
    if not api_key:
        api_key = os.getenv("OPENAI_API_KEY", "")
    
    if not api_key:
        # Mock fallback
        st.warning("⚠️ No OpenAI API key found. Using mock flashcards for demo.")
        return generate_mock_flashcards(text, num_cards, difficulty)
    
    try:
        if openai is None:
            st.error("openai package not installed. Install with: pip install openai")
            return generate_mock_flashcards(text, num_cards, difficulty)
        
        # Use openai client
        client = openai.OpenAI(api_key=api_key)
        
        prompt = f"""
You are an expert educator creating flashcards for studying.

Based on the following text, create exactly {num_cards} flashcards at difficulty level: {difficulty}

Text:
{text[:2000]}

Create flashcards that:
- Are clear and concise
- Test key concepts
- Have factual answers
- Are at {difficulty} level (Easy=basic concepts, Medium=deeper understanding, Hard=critical thinking)

Return ONLY a valid JSON array with exactly {num_cards} objects. Each object must have:
{{"question": "...", "answer": "...", "difficulty": "{difficulty}"}}

No markdown, no explanations, just the JSON array.
"""
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=2000
        )
        
        response_text = response.choices[0].message.content.strip()
        flashcards = parse_flashcards_json(response_text)
        
        if not flashcards:
            st.warning("Failed to parse LLM response. Using mock flashcards.")
            return generate_mock_flashcards(text, num_cards, difficulty)
        
        return flashcards
    
    except Exception as e:
        st.error(f"LLM API Error: {e}")
        return generate_mock_flashcards(text, num_cards, difficulty)


def generate_mock_flashcards(text: str, num_cards: int, difficulty: str) -> List[Dict]:
    """Generate mock flashcards for demo/testing."""
    mock_cards = [
        {"question": "What is machine learning?", "answer": "A subset of AI that enables systems to learn and improve from experience.", "difficulty": "Easy"},
        {"question": "Define neural networks.", "answer": "Computing systems inspired by biological neural networks that adapt and learn from data.", "difficulty": "Medium"},
        {"question": "What is backpropagation?", "answer": "An algorithm for training neural networks by computing gradients and updating weights.", "difficulty": "Hard"},
        {"question": "Explain overfitting.", "answer": "When a model learns training data too well including noise, reducing generalization to new data.", "difficulty": "Medium"},
        {"question": "What is a hyperparameter?", "answer": "Configuration variables set before training that control the learning process.", "difficulty": "Easy"},
        {"question": "Define accuracy in machine learning.", "answer": "The proportion of correct predictions out of all predictions made.", "difficulty": "Easy"},
        {"question": "What is cross-validation?", "answer": "A technique to evaluate model performance by training/testing on different data subsets.", "difficulty": "Hard"},
        {"question": "Explain regularization.", "answer": "A technique adding penalty terms to prevent model overfitting and improve generalization.", "difficulty": "Medium"},
        {"question": "What is gradient descent?", "answer": "An optimization algorithm that iteratively reduces loss by moving opposite to gradient direction.", "difficulty": "Hard"},
        {"question": "Define precision and recall.", "answer": "Precision=correct positives/predicted positives. Recall=correct positives/actual positives.", "difficulty": "Hard"},
    ]
    
    return mock_cards[:num_cards]


def parse_flashcards_json(json_str: str) -> List[Dict]:
    """
    Parse JSON flashcard data safely.
    Attempts to extract JSON from markdown code blocks if needed.
    """
    try:
        # Try direct parsing first
        return json.loads(json_str)
    except json.JSONDecodeError:
        # Try extracting from markdown code block
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", json_str)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try extracting JSON array directly
        match = re.search(r"\[[\s\S]*\]", json_str)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        
        return []


def render_flashcard(card: Dict, index: int, total: int):
    """Render a single flashcard with flip animation."""
    col1, col2 = st.columns([3, 1])
    
    with col1:
        # Card container
        card_html = f"""
        <div style="
            background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
            border-radius: 15px;
            padding: 40px;
            border: 2px solid #00d9ff;
            text-align: center;
            min-height: 300px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            box-shadow: 0 8px 32px rgba(0, 217, 255, 0.1);
        ">
            <div style="font-size: 13px; color: #888; margin-bottom: 20px;">
                Card {index + 1} / {total} • {card.get('difficulty', 'Medium')}
            </div>
            <div style="font-size: 18px; color: #fff; margin-bottom: 30px; font-weight: 600;">
                {'❓ Question' if not st.session_state.show_answer else '✅ Answer'}
            </div>
            <div style="
                font-size: 20px;
                color: #00d9ff;
                line-height: 1.6;
                font-weight: 500;
                min-height: 100px;
                display: flex;
                align-items: center;
                justify-content: center;
            ">
                {card['question'] if not st.session_state.show_answer else card['answer']}
            </div>
        </div>
        """
        st.markdown(card_html, unsafe_allow_html=True)
    
    with col2:
        st.empty()


def render_quiz_question(card: Dict, index: int, total: int):
    """Render a quiz question."""
    col1 = st.container()
    
    with col1:
        quiz_html = f"""
        <div style="
            background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
            border-radius: 15px;
            padding: 40px;
            border: 2px solid #ff6b35;
            text-align: center;
            min-height: 300px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            box-shadow: 0 8px 32px rgba(255, 107, 53, 0.1);
        ">
            <div style="font-size: 13px; color: #888; margin-bottom: 20px;">
                Question {index + 1} / {total}
            </div>
            <div style="font-size: 18px; color: #ff6b35; margin-bottom: 30px; font-weight: 600;">
                🎯 Quiz Mode
            </div>
            <div style="
                font-size: 20px;
                color: #fff;
                line-height: 1.6;
                font-weight: 500;
                min-height: 100px;
                display: flex;
                align-items: center;
                justify-content: center;
            ">
                {card['question']}
            </div>
        </div>
        """
        st.markdown(quiz_html, unsafe_allow_html=True)


def render_results_screen(score: int, total: int):
    """Render the quiz results screen."""
    percentage = (score / total * 100) if total > 0 else 0
    
    # Determine emoji
    if percentage >= 80:
        emoji = "🏆"
        message = "Outstanding! You're a master!"
    elif percentage >= 50:
        emoji = "👍"
        message = "Great job! Keep it up!"
    else:
        emoji = "📚"
        message = "Keep studying! You'll improve!"
    
    results_html = f"""
    <div style="
        text-align: center;
        padding: 80px 40px;
        background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
        border-radius: 20px;
        border: 2px solid #00d9ff;
        margin: 40px 0;
    ">
        <div style="font-size: 100px; margin: 20px 0;">{emoji}</div>
        <div style="font-size: 36px; color: #00d9ff; font-weight: bold; margin: 20px 0;">
            {score} / {total}
        </div>
        <div style="font-size: 28px; color: #fff; font-weight: 600; margin: 20px 0;">
            {percentage:.1f}%
        </div>
        <div style="font-size: 18px; color: #aaa; margin: 20px 0;">
            {message}
        </div>
    </div>
    """
    st.markdown(results_html, unsafe_allow_html=True)


def export_csv(flashcards: List[Dict]) -> bytes:
    """Export flashcards as CSV."""
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=["question", "answer", "difficulty"])
    writer.writeheader()
    writer.writerows(flashcards)
    return output.getvalue().encode()


def export_pdf(flashcards: List[Dict]) -> bytes:
    """Export flashcards as PDF using reportlab."""
    if not reportlab:
        st.error("reportlab not installed. Install with: pip install reportlab")
        return b""
    
    buffer = BytesIO()
    
    try:
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.5*inch,
            leftMargin=0.5*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch,
        )
        
        story = []
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#00d9ff'),
            spaceAfter=30,
            alignment=1,
        )
        
        story.append(Paragraph("AI Flashcards", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        for idx, card in enumerate(flashcards, 1):
            story.append(Paragraph(f"<b>Card {idx}</b>", styles['Heading2']))
            story.append(Paragraph(f"<b>Q:</b> {card['question']}", styles['Normal']))
            story.append(Paragraph(f"<b>A:</b> {card['answer']}", styles['Normal']))
            story.append(Paragraph(f"<b>Difficulty:</b> {card.get('difficulty', 'Medium')}", styles['Normal']))
            story.append(Spacer(1, 0.2*inch))
        
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
    
    except Exception as e:
        st.error(f"PDF Export Error: {e}")
        return b""


# ============================================================================
# CUSTOM CSS
# ============================================================================

def apply_custom_css():
    """Apply dark theme CSS."""
    custom_css = """
    <style>
        body {
            background: linear-gradient(135deg, #0f0f1e 0%, #1a1a2e 100%);
            color: #e0e0e0;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        }
        
        .stButton > button {
            background: linear-gradient(135deg, #00d9ff 0%, #0099cc 100%);
            color: black !important;
            border: none;
            border-radius: 8px;
            padding: 12px 24px;
            font-weight: 600;
            font-size: 14px;
            cursor: pointer;
            transition: all 0.3s ease;
            box-shadow: 0 4px 15px rgba(0, 217, 255, 0.3);
        }
        
        .stButton > button:hover {
            box-shadow: 0 6px 20px rgba(0, 217, 255, 0.5);
            transform: translateY(-2px);
        }
        
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea {
            background: #1e1e2e !important;
            color: #e0e0e0 !important;
            border: 1px solid #00d9ff !important;
            border-radius: 8px !important;
        }
        
        .stSelectbox > div > div > select,
        .stNumberInput > div > div > input,
        .stSlider > div > div > div > input {
            background: #1e1e2e !important;
            color: #e0e0e0 !important;
            border: 1px solid #00d9ff !important;
        }
        
        .stFileUploader > div > div > div > button {
            background: #1e1e2e !important;
            border: 2px solid #00d9ff !important;
            color: #00d9ff !important;
            border-radius: 8px !important;
        }
        
        .info-box {
            background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
            border-left: 4px solid #00d9ff;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
            box-shadow: 0 4px 12px rgba(0, 217, 255, 0.1);
        }
        
        .feature-list {
            background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
            padding: 20px;
            border-radius: 8px;
            border: 1px solid #00d9ff;
            margin: 20px 0;
        }
    </style>
    """
    st.markdown(custom_css, unsafe_allow_html=True)


# ============================================================================
# MAIN APP LAYOUT
# ============================================================================

apply_custom_css()

# Main title
st.markdown("""
<div style="text-align: center; margin: 30px 0;">
    <h1 style="color: #00d9ff; font-size: 42px; margin: 0;">
        🎓 AI Flashcard Generator — Deep Dive
    </h1>
    <p style="color: #888; font-size: 16px; margin-top: 10px;">
        Create, study, and master any topic with AI-powered flashcards
    </p>
</div>
""", unsafe_allow_html=True)

# Two-column layout
left_col, right_col = st.columns([2, 1], gap="large")

# ============================================================================
# LEFT COLUMN - MAIN APP
# ============================================================================

with left_col:
    
    # How the Pipeline Works
    st.markdown("""
    <h2 style="color: #00d9ff; margin-top: 40px;">📋 How the Pipeline Works</h2>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="info-box">
        <div style="font-family: 'Courier New', monospace; font-size: 12px; line-height: 1.8; color: #00d9ff;">
            📝 User Input (text/PDF)<br>
            ↓<br>
            🔍 Text Extraction<br>
            ↓<br>
            🤖 LLM Prompt<br>
            ↓<br>
            🎯 Parse Q&A Pairs<br>
            ↓<br>
            📌 Display Flashcards<br>
            ↓<br>
            🎮 Quiz Mode & Scoring
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Features Section
    st.markdown("""
    <h3 style="color: #00d9ff;">✨ Features</h3>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div class="feature-list">
        <ul style="color: #e0e0e0; line-height: 2;">
            <li>📄 Paste text OR upload .txt / .pdf files</li>
            <li>🤖 LLM generates 5–15 flashcards as Q&A pairs</li>
            <li>🃏 Flip-card UI with click-to-reveal answers</li>
            <li>⚙️ Difficulty selector (Easy / Medium / Hard)</li>
            <li>🎯 Quiz mode with real-time score tracking</li>
            <li>💾 Export as CSV or PDF</li>
            <li>🎨 Sleek dark theme with smooth animations</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)
    
    # Input Section
    st.markdown("""
    <h3 style="color: #00d9ff; margin-top: 30px;">📥 Input</h3>
    """, unsafe_allow_html=True)
    
    # Text area
    input_text = st.text_area(
        "Paste your study material (notes, article, etc.):",
        height=150,
        placeholder="Type or paste your content here...",
        label_visibility="collapsed"
    )
    
    # File uploader
    uploaded_file = st.file_uploader(
        "Or upload a .txt or .pdf file:",
        type=["txt", "pdf"],
        label_visibility="collapsed"
    )
    
    # Extract text from file
    file_text = ""
    if uploaded_file:
        file_text = extract_text_from_file(uploaded_file)
        if file_text:
            st.success(f"✅ Extracted {len(file_text)} characters from {uploaded_file.name}")
    
    # Combine texts
    combined_text = (input_text + "\n" + file_text).strip()
    
    # Difficulty selector
    col1, col2, col3 = st.columns(3)
    
    with col1:
        difficulty = st.selectbox(
            "Difficulty Level:",
            ["Easy", "Medium", "Hard"],
            label_visibility="collapsed"
        )
    
    with col2:
        num_cards = st.slider(
            "Number of Flashcards:",
            min_value=5,
            max_value=15,
            value=8,
            label_visibility="collapsed"
        )
    
    with col3:
        api_key_input = st.text_input(
            "OpenAI API Key (optional):",
            type="password",
            placeholder="sk-...",
            label_visibility="collapsed"
        )
    
    # Generate button
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        generate_btn = st.button("🚀 Generate Flashcards", use_container_width=True)
    
    with col2:
        clear_btn = st.button("🔄 Clear All", use_container_width=True)
    
    if clear_btn:
        st.session_state.flashcards = []
        st.session_state.current_card = 0
        st.session_state.show_answer = False
        st.session_state.quiz_mode = False
        st.session_state.quiz_index = 0
        st.session_state.quiz_score = 0
        st.session_state.quiz_done = []
        st.rerun()
    
    if generate_btn:
        if not combined_text.strip():
            st.error("❌ Please provide text or upload a file first!")
        else:
            with st.spinner("🤔 Generating flashcards..."):
                flashcards = generate_flashcards_with_llm(
                    combined_text,
                    num_cards,
                    difficulty,
                    api_key_input or None
                )
                
                if flashcards:
                    st.session_state.flashcards = flashcards
                    st.session_state.current_card = 0
                    st.session_state.show_answer = False
                    st.session_state.quiz_mode = False
                    st.session_state.quiz_index = 0
                    st.session_state.quiz_score = 0
                    st.session_state.quiz_done = []
                    st.session_state.quiz_randomized = False
                    st.success(f"✅ Generated {len(flashcards)} flashcards!")
                    st.rerun()
                else:
                    st.error("❌ Failed to generate flashcards. Try again.")
    
    # ========================================================================
    # STUDY MODE
    # ========================================================================
    
    if st.session_state.flashcards and not st.session_state.quiz_mode:
        st.markdown("""
        <h3 style="color: #00d9ff; margin-top: 40px;">📚 Study Mode</h3>
        """, unsafe_allow_html=True)
        
        current_card = st.session_state.flashcards[st.session_state.current_card]
        total_cards = len(st.session_state.flashcards)
        
        # Display card
        render_flashcard(current_card, st.session_state.current_card, total_cards)
        
        # Controls
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            if st.button("⬅️ Previous", use_container_width=True):
                st.session_state.current_card = max(0, st.session_state.current_card - 1)
                st.session_state.show_answer = False
                st.rerun()
        
        with col2:
            if st.session_state.show_answer:
                if st.button("🙈 Hide Answer", use_container_width=True):
                    st.session_state.show_answer = False
                    st.rerun()
            else:
                if st.button("👁️ Show Answer", use_container_width=True):
                    st.session_state.show_answer = True
                    st.rerun()
        
        with col3:
            if st.button("Next ➡️", use_container_width=True):
                st.session_state.current_card = min(total_cards - 1, st.session_state.current_card + 1)
                st.session_state.show_answer = False
                st.rerun()
        
        with col4:
            st.empty()
        
        with col5:
            if st.button("🎯 Start Quiz", use_container_width=True):
                st.session_state.quiz_mode = True
                st.session_state.quiz_index = 0
                st.session_state.quiz_score = 0
                st.session_state.quiz_done = []
                st.session_state.quiz_randomized = False
                import random
                random.shuffle(st.session_state.flashcards)
                st.session_state.quiz_randomized = True
                st.rerun()
        
        # Export section
        st.markdown("""
        <h4 style="color: #00d9ff; margin-top: 30px;">💾 Export</h4>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            csv_data = export_csv(st.session_state.flashcards)
            st.download_button(
                "📥 Download as CSV",
                data=csv_data,
                file_name=f"flashcards_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        
        with col2:
            pdf_data = export_pdf(st.session_state.flashcards)
            if pdf_data:
                st.download_button(
                    "📄 Download as PDF",
                    data=pdf_data,
                    file_name=f"flashcards_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
    
    # ========================================================================
    # QUIZ MODE
    # ========================================================================
    
    if st.session_state.flashcards and st.session_state.quiz_mode:
        
        # Check if quiz is complete
        if st.session_state.quiz_index >= len(st.session_state.flashcards):
            st.markdown("""
            <h3 style="color: #00d9ff; margin-top: 40px;">🎉 Quiz Complete!</h3>
            """, unsafe_allow_html=True)
            
            render_results_screen(st.session_state.quiz_score, len(st.session_state.flashcards))
            
            col1, col2, col3 = st.columns([1, 1, 2])
            with col1:
                if st.button("📚 Back to Study", use_container_width=True):
                    st.session_state.quiz_mode = False
                    st.session_state.current_card = 0
                    st.session_state.show_answer = False
                    import random
                    random.shuffle(st.session_state.flashcards)
                    st.rerun()
            
            with col2:
                if st.button("🔄 Restart Quiz", use_container_width=True):
                    st.session_state.quiz_index = 0
                    st.session_state.quiz_score = 0
                    st.session_state.quiz_done = []
                    import random
                    random.shuffle(st.session_state.flashcards)
                    st.rerun()
        
        else:
            st.markdown("""
            <h3 style="color: #00d9ff; margin-top: 40px;">🎯 Quiz Mode</h3>
            """, unsafe_allow_html=True)
            
            quiz_card = st.session_state.flashcards[st.session_state.quiz_index]
            quiz_total = len(st.session_state.flashcards)
            
            # Progress bar
            progress = st.session_state.quiz_index / quiz_total
            st.progress(progress)
            
            # Display question
            render_quiz_question(quiz_card, st.session_state.quiz_index, quiz_total)
            
            # User answer
            st.markdown("""
            <div style="margin: 30px 0;">
                <h4 style="color: #fff;">Your Answer:</h4>
            </div>
            """, unsafe_allow_html=True)
            
            user_answer = st.text_input(
                "Type your answer:",
                placeholder="Enter your answer here...",
                label_visibility="collapsed"
            )
            
            col1, col2, col3 = st.columns([1, 1, 2])
            
            with col1:
                if st.button("Submit ✅", use_container_width=True):
                    if user_answer.strip():
                        # Check answer (simplified - contains check)
                        correct = user_answer.lower() in quiz_card["answer"].lower() or \
                                  quiz_card["answer"].lower() in user_answer.lower()
                        
                        st.session_state.quiz_answers[st.session_state.quiz_index] = {
                            "answer": user_answer,
                            "correct": correct
                        }
                        
                        if correct:
                            st.session_state.quiz_score += 1
                        
                        st.session_state.quiz_done.append(st.session_state.quiz_index)
                        st.session_state.quiz_index += 1
                        st.rerun()
                    else:
                        st.error("Please enter an answer!")
            
            with col2:
                if st.button("Skip ⏭️", use_container_width=True):
                    st.session_state.quiz_done.append(st.session_state.quiz_index)
                    st.session_state.quiz_index += 1
                    st.rerun()
            
            # Show current score
            st.markdown(f"""
            <div style="
                background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
                padding: 20px;
                border-radius: 8px;
                border-left: 4px solid #ff6b35;
                margin-top: 30px;
                text-align: center;
            ">
                <div style="font-size: 14px; color: #888; margin-bottom: 10px;">Current Score</div>
                <div style="font-size: 28px; color: #ff6b35; font-weight: bold;">
                    {st.session_state.quiz_score} / {len(st.session_state.quiz_done)}
                </div>
            </div>
            """, unsafe_allow_html=True)

# ============================================================================
# RIGHT COLUMN - CODE PANEL
# ============================================================================

with right_col:
    st.markdown("""
    <h3 style="color: #00d9ff; margin-top: 0;">💻 App.py</h3>
    """, unsafe_allow_html=True)
    
    # Show code snippet
    code_snippet = '''import streamlit as st
import json
from pypdf import PdfReader
import openai

# Initialize session state
if "flashcards" not in st.session_state:
    st.session_state.flashcards = []

# Extract PDF text
def extract_from_pdf(pdf):
    reader = PdfReader(pdf)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    return text

# Generate flashcards
def generate_flashcards(
    text, num, difficulty, api_key
):
    client = openai.OpenAI(
        api_key=api_key
    )
    prompt = f"""
Create {num} flashcards at 
{difficulty} level from:
{text[:2000]}

Return JSON array only.
"""
    response = (
        client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{
                "role": "user",
                "content": prompt
            }],
            temperature=0.7,
            max_tokens=2000
        )
    )
    return json.loads(
        response.choices[0]
        .message.content
    )

# Main app
st.title("AI Flashcards")

# ... rest of app
'''
    
    st.markdown("""
    <div style="
        background: #0f0f1e;
        border-radius: 8px;
        border: 1px solid #00d9ff;
        padding: 12px;
        overflow-x: auto;
        font-size: 11px;
        line-height: 1.4;
    ">
    <pre style="color: #00d9ff; margin: 0; font-family: 'Courier New', monospace;">""" +
    code_snippet.replace("<", "&lt;").replace(">", "&gt;") +
    """</pre>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("""
    <div style="margin-top: 20px; padding: 15px; background: #1e1e2e; border-radius: 8px; border-left: 4px solid #00d9ff;">
        <div style="font-size: 12px; color: #00d9ff; font-weight: 600; margin-bottom: 8px;">📋 Quick Start</div>
        <div style="font-size: 11px; color: #aaa; line-height: 1.6;">
            <code style="background: #0f0f1e; padding: 2px 4px; border-radius: 3px;">pip install streamlit openai pypdf reportlab pandas</code>
            <br><br>
            <code style="background: #0f0f1e; padding: 2px 4px; border-radius: 3px;">streamlit run app.py</code>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Stat cards
    st.markdown("""
    <div style="margin-top: 30px;">
        <div style="
            background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
            padding: 15px;
            border-radius: 8px;
            border: 1px solid #00d9ff;
            margin-bottom: 10px;
            text-align: center;
        ">
            <div style="font-size: 11px; color: #888;">Total Flashcards</div>
            <div style="font-size: 24px; color: #00d9ff; font-weight: bold;">""" +
            str(len(st.session_state.flashcards)) +
            """</div>
        </div>
        
        <div style="
            background: linear-gradient(135deg, #1e1e2e 0%, #282c34 100%);
            padding: 15px;
            border-radius: 8px;
            border: 1px solid #ff6b35;
            text-align: center;
        ">
            <div style="font-size: 11px; color: #888;">Quiz Score</div>
            <div style="font-size: 24px; color: #ff6b35; font-weight: bold;">""" +
            str(st.session_state.quiz_score) + " / " + str(len(st.session_state.flashcards)) +
            """</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

# ============================================================================
# FOOTER
# ============================================================================

st.markdown("""
<div style="
    text-align: center;
    padding: 40px 0;
    margin-top: 60px;
    border-top: 1px solid #333;
    color: #666;
    font-size: 12px;
">
    <p>🎓 AI Flashcard Generator — Built with Streamlit & OpenAI</p>
    <p style="font-size: 10px;">Made with ❤️ for learners everywhere</p>
</div>
""", unsafe_allow_html=True)
