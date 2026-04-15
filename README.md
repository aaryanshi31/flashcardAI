# AI Flashcard Generator

A Streamlit-based application that generates flashcards from text or PDF using OpenAI's GPT-3.5-turbo.

## Features

- 📝 Paste text or upload `.txt`/`.pdf` files
- 🤖 AI-powered flashcard generation (5-15 cards)
- 🃏 Interactive flip-card study mode
- 🎯 Quiz mode with real-time scoring
- 💾 Export as CSV or PDF
- 🎨 Dark theme with sleek UI

## Local Setup

1. Clone or download this repository
2. Create a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Set your OpenAI API key (optional for demo mode):
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```
5. Run the app:
   ```bash
   streamlit run app.py
   ```

## Replit Deployment

### Quick Setup

1. **Create a new Replit project** and import this repository
2. **Add Environment Variable:**
   - Go to **Tools** → **Secrets** (lock icon)
   - Add: `OPENAI_API_KEY = your-api-key-here`
   - (Optional: the app works without it using mock flashcards)
3. **Run:** Click the **Run** button

The `.replit` file is already configured to start the Streamlit server.

### If You Don't Have an OpenAI API Key

The app includes a **demo mode** that generates mock flashcards. You can:
- Test all features without an API key
- Use it as a learning tool
- Add your own API key later via the UI or environment variables

## File Structure

```
├── app.py              # Main Streamlit application
├── requirements.txt    # Python dependencies
├── .replit            # Replit configuration
└── README.md          # This file
```

## Technology Stack

- **Streamlit** - Web framework for data apps
- **OpenAI API** - LLM for flashcard generation
- **pypdf** - PDF text extraction
- **reportlab** - PDF export
- **pandas** - Data handling

## Notes

- The app uses **gpt-3.5-turbo** model (cost-effective and fast)
- Answer validation in quiz mode is simplified (substring matching)
- PDF export requires reportlab library
- Maximum 2000 characters from input text are sent to the API (for cost optimization)

## Troubleshooting

**Issue: "pypdf not installed"**
- Solution: Run `pip install -r requirements.txt`

**Issue: "openai package not installed"**
- Solution: Run `pip install openai`

**Issue: Quiz answers not being marked correct**
- Current behavior: Answers are marked correct if they contain key words from the actual answer
- To improve: Implement semantic matching or GPT-4 validation

## License

MIT License - feel free to use and modify!
