# 🎓 AI-Powered Study Buddy

An intelligent personal learning assistant that uses **Retrieval-Augmented Generation (RAG)** to answer questions grounded in your own uploaded study materials.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📤 Document Upload | PDF, TXT, DOCX, PPTX — up to 20MB |
| 🤖 AI Tutor | RAG-powered chat grounded in your notes |
| 📝 Summarization | Short, detailed, bullet, exam revision formats |
| ✏️ Quiz Generator | MCQ, True/False, Short Answer from your notes |
| 🃏 Flashcards | Auto-generated with flip animation and progress tracking |
| 📊 Progress Analytics | Topic performance, weak topic detection |
| 🎯 Recommendations | Personalized AI study recommendations |
| 🔒 User Isolation | Each user's documents are strictly private |

---

## 🏗️ Architecture

```
USER UPLOADS DOCUMENT
        ↓
  Document Validation
        ↓
  Text Extraction (PyMuPDF / python-docx / python-pptx)
        ↓
  Text Cleaning + Chunking (500-800 tokens, 75 token overlap)
        ↓
  Embedding Generation (all-MiniLM-L6-v2)
        ↓
  FAISS Vector Index (IndexFlatIP — cosine similarity)
        ↓
  Metadata Storage (parallel pickle file)

USER ASKS QUESTION
        ↓
  Query Embedding
        ↓
  FAISS Similarity Search (Top-K × 2 candidates)
        ↓
  Filter by user_id (strict isolation)
        ↓
  Score threshold filter (≥ 0.25)
        ↓
  Deduplicate chunks
        ↓
  Build context string
        ↓
  Build RAG prompt (system + context + question + mode)
        ↓
  Google Gemini 1.5 Flash
        ↓
  Answer + Source Citations
```

---

## 🛠️ Technology Stack

**Frontend:** HTML5, CSS3, Vanilla JavaScript, Firebase JS SDK  
**Backend:** Python 3.11+, Flask 3.0, Flask-CORS  
**AI:** Google Gemini 1.5 Flash (configurable)  
**Embeddings:** Sentence Transformers (`all-MiniLM-L6-v2`)  
**Vector Store:** FAISS (IndexFlatIP)  
**Document Processing:** PyMuPDF, python-docx, python-pptx  
**Database:** Firebase Firestore  
**Auth:** Firebase Authentication  

---

## 📁 Project Structure

```
AI-Study-Buddy/
├── frontend/
│   ├── index.html              # Entry point (redirects to login/dashboard)
│   ├── css/style.css           # Global design system
│   ├── js/app.js               # Shared utilities, API client, sidebar
│   └── pages/
│       ├── login.html
│       ├── register.html
│       ├── dashboard.html
│       ├── tutor.html          # AI Tutor chat
│       ├── notes.html          # Document upload + summarization
│       ├── quiz.html           # Quiz generation + taking + results
│       ├── flashcards.html     # Flashcard generation + study
│       ├── progress.html       # Analytics + recommendations
│       └── settings.html
│
├── backend/
│   ├── app.py                  # Flask app factory
│   ├── ai/
│   │   ├── llm_service.py      # LLM provider abstraction (Gemini)
│   │   └── prompt_templates.py # All prompt builders
│   ├── rag/
│   │   ├── loaders/
│   │   │   ├── pdf_loader.py
│   │   │   ├── txt_loader.py
│   │   │   ├── docx_loader.py
│   │   │   └── pptx_loader.py
│   │   ├── chunker.py          # Sentence-aware chunking with overlap
│   │   ├── embeddings.py       # Sentence Transformers wrapper
│   │   ├── vector_store.py     # FAISS index management
│   │   ├── retriever.py        # Query → chunks pipeline
│   │   └── rag_pipeline.py     # Orchestrates ingestion + answering
│   ├── quiz/
│   │   └── quiz_generator.py
│   ├── flashcards/
│   │   └── flashcard_generator.py
│   ├── database/
│   │   └── firebase.py         # All Firestore operations
│   ├── routes/
│   │   ├── auth_middleware.py  # Bearer token verification decorator
│   │   ├── auth_routes.py
│   │   ├── document_routes.py
│   │   ├── chat_routes.py
│   │   └── quiz_routes.py, flashcard_routes.py, progress_routes.py
│   └── utils/
│       ├── logger.py
│       └── validators.py
│
├── tests/
│   └── test_rag_pipeline.py
├── data/
│   ├── uploads/                # User uploaded files (gitignored)
│   ├── indexes/                # FAISS index files (gitignored)
│   └── sample_notes/           # Demo data
│       ├── Machine_Learning.txt
│       ├── Software_Testing.txt
│       └── Python.txt
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 🚀 Installation

### Prerequisites
- Python 3.11+
- A Google Gemini API key
- A Firebase project

### 1. Clone and set up environment

```bash
cd AI-Study-Buddy
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
FIREBASE_SERVICE_ACCOUNT={"type":"service_account","project_id":"..."}
FLASK_SECRET_KEY=your_random_secret_key
```

### 3. Firebase Setup

1. Go to [Firebase Console](https://console.firebase.google.com)
2. Create a new project
3. Enable **Authentication** → Email/Password
4. Enable **Firestore Database** (start in test mode)
5. Go to **Project Settings** → **Service Accounts** → **Generate new private key**
6. Copy the JSON content and paste it as the value of `FIREBASE_SERVICE_ACCOUNT` in `.env`
7. Copy your Firebase web config (apiKey, authDomain, projectId) for the frontend

### 4. Configure Frontend Firebase

Open `frontend/pages/login.html` and `register.html` and replace:

```javascript
const firebaseConfig = {
  apiKey: "YOUR_FIREBASE_API_KEY",
  authDomain: "YOUR_PROJECT.firebaseapp.com",
  projectId: "YOUR_PROJECT_ID",
};
```

Or use the Settings page in the app to save the config to localStorage.

### 5. Get a Gemini API Key

1. Go to [Google AI Studio](https://aistudio.google.com)
2. Create an API key
3. Add it to `.env` as `GEMINI_API_KEY`

---

## ▶️ Running the Application

### Start the backend

```bash
# From the AI-Study-Buddy directory
python -m backend.app
```

The backend starts at `http://localhost:5000`

### Open the frontend

Open `http://localhost:5000` in your browser (Flask serves the frontend).

Or open `frontend/pages/login.html` directly with Live Server (VS Code extension).

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

Tests cover:
- Text chunking and metadata
- TXT loader
- Prompt template builders
- Input validators
- Retriever logic
- Quiz scoring

---

## 📡 API Reference

### Authentication
```
POST /api/auth/register    { name, email, password }
POST /api/auth/login       { idToken }
POST /api/auth/verify      { idToken }
POST /api/auth/logout
```

### Documents
```
POST   /api/documents      multipart/form-data: file, subject
GET    /api/documents
DELETE /api/documents/<id>
```

### Chat & Summarization
```
POST /api/chat             { question, mode }
GET  /api/chat/history
POST /api/chat/clear
POST /api/summarize        { topic, summary_type, document_id? }
```

### Quiz
```
POST /api/quiz             { topic, difficulty, num_questions, question_type }
POST /api/quiz/submit      { quiz_id, topic, answers, questions, difficulty }
```

### Flashcards
```
POST /api/flashcards       { topic, num_cards }
GET  /api/flashcards
```

### Progress
```
GET /api/progress
GET /api/progress/recommendations
```

---

## 🎮 Demo Walkthrough (5 minutes)

1. Register an account
2. Upload `data/sample_notes/Machine_Learning.txt`
3. Go to **AI Tutor** → Ask: *"What is supervised learning?"*
4. See RAG answer with source citation
5. Click **Simpler** for a beginner explanation
6. Click **Quiz Me** → generates 5 MCQs from your notes
7. Complete the quiz → see score and weak topic detection
8. Go to **Flashcards** → generate cards for "Decision Trees"
9. Study the flashcards with flip animation
10. Check **Progress** for performance analytics

---

## 🔍 How RAG Works in This Project

**RAG = Retrieval-Augmented Generation**

Instead of asking the AI to answer from general knowledge, we:

1. **Document** — User uploads a PDF/TXT/DOCX/PPTX
2. **Chunk** — Split into ~600-token overlapping segments (sentence-aware)
3. **Embed** — Convert each chunk to a 384-dim vector using `all-MiniLM-L6-v2`
4. **FAISS** — Store vectors in a flat inner-product index (cosine similarity on normalized vectors)
5. **Retrieve** — On user question: embed query → search FAISS → filter by user_id → score threshold → top-5 chunks
6. **Context** — Concatenate retrieved chunks with source metadata
7. **LLM** — Send: system prompt + context + question to Gemini
8. **Answer** — Return AI response + source citations (filename + page)

This ensures answers are **grounded in the student's own notes**, not hallucinated from general training data.

---

## 🔒 Security

- Firebase ID tokens verified on every protected API call
- User documents are strictly isolated by `user_id` in FAISS search
- File type validation + size limits on upload
- No API keys stored in frontend code
- `.env` is gitignored

---

## 🐛 Troubleshooting

| Problem | Solution |
|---|---|
| `GEMINI_API_KEY not set` | Add key to `.env` file |
| `Firebase initialization failed` | Check `FIREBASE_SERVICE_ACCOUNT` JSON is valid |
| `No relevant study material found` | Upload notes first, then ask questions |
| FAISS index not loading | Delete `data/indexes/` and restart |
| CORS error | Ensure backend is running on port 5000 |
| Embedding model slow first load | Model downloads on first run (~90MB) |

---

## 🔮 Future Improvements

- [ ] Hybrid BM25 + vector retrieval
- [ ] Cross-encoder reranking
- [ ] PDF page image preview
- [ ] Study streak tracking
- [ ] Spaced repetition for flashcards
- [ ] Export quiz results as PDF
- [ ] Multi-language support
- [ ] Voice input for AI Tutor
- [ ] Collaborative study rooms
