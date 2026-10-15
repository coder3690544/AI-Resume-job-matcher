# SmartMatch AI — Resume–Job Matcher

SmartMatch AI is a full-stack, TF-IDF-based resume and job description matching application. It extracts plain text from uploaded PDF resumes in memory, computes textual similarity against job descriptions using **TF-IDF vectorization and cosine similarity**, and performs technical skill gap analysis using regex pattern matching with alias resolution.

---

## ⚙️ How It Works

1. **In-Memory Text Extraction**: PyMuPDF reads the raw byte stream of the uploaded PDF to extract digital text without writing the file to disk.
2. **TF-IDF Vectorization & Cosine Similarity**: Scikit-learn transforms both the extracted resume text and the job description into TF-IDF (Term Frequency–Inverse Document Frequency) vectors, which weigh terms by how distinctive they are rather than raw frequency. Cosine similarity then calculates the geometric angle between the two vectors, outputting a vocabulary overlap score between `0.0` (no shared terms) and `1.0` (identical distribution).
3. **Skill Extraction & Gap Analysis**: A curated catalog of technical skills is matched against both texts using word boundary regexes (`\b`) to prevent false positives (e.g., distinguishing `C` from words, `Java` from `JavaScript`), along with alias resolution (e.g., `postgres` → `PostgreSQL`).
4. **Coverage Metric**: Skill coverage is calculated as the ratio of job description skills present in the resume (`len(matched_skills) / len(jd_skills)`), alongside breakdown lists of matched, missing, and additional skills.

---

## 🔒 Privacy & Data Handling

- **Zero Disk Persistence**: Uploaded PDFs are parsed directly in memory from byte buffers and discarded once the response is sent.
- **No Database**: The application operates statelessly. No resume text, contact details, or job descriptions are stored or logged.

---

## 🚀 Key Features

- **In-Memory PDF Parsing**: Fast PDF text extraction using PyMuPDF (`fitz`) without disk I/O.
- **NLP Text Similarity**: TF-IDF document vectorization and cosine similarity for vocabulary overlap.
- **Skill Extraction Engine**: Regex pattern matching with word boundary protection (`\b`) and common tech aliases (`js`, `ts`, `py`, `postgres`, `k8s`, `ml`).
- **Skill Gap Categorization**:
  - 🟢 **Matched Skills**: Requirements present in both resume and job description.
  - 🟡 **Missing Skills**: Job description requirements not detected in the resume.
  - 🔵 **Additional Skills**: Candidate skills not mentioned in the job description.
- **Input Validation**: Enforces 5 MB file size limit, checks PDF signature magic bytes (`%PDF-`), validates `.pdf` extensions, and rejects empty or whitespace-only job descriptions.
- **Interactive UI**: Drag-and-drop file uploader, one-click sample job description loader, score gauges, collapsible extracted text inspector, and transparent caveat notes.
- **Automated Test Suite**: 46 automated tests covering API endpoints, validation logic, PDF parsing, TF-IDF calculations, regex boundaries, and error handling.

---

## ⚠️ Known Limitations

- **Vocabulary Overlap vs. Hiring Probability**: The text similarity metric measures lexical overlap using TF-IDF and cosine similarity. It does not measure candidate seniority, depth of experience, problem-solving capability, cultural fit, or actual likelihood of being hired.
- **Keyword & Pattern Detection**: A "missing" skill only means that the skill was not detected using the current predefined dictionary and regex rules. The candidate may possess the skill under alternative wording, non-standard terminology, or context that regex patterns do not capture.
- **Scanned & Image-Only PDFs**: Text extraction requires digital text streams. Scanned documents or image-only PDFs lacking an OCR (Optical Character Recognition) layer are not supported and return an `HTTP 422` error indicating that no extractable text was found.

---

## 📡 API Reference

### 1. Health Check

- **Endpoint**: `GET /health`
- **Response** (`200 OK`):
  ```json
  {
    "status": "ok",
    "project": "SmartMatch AI"
  }
  ```

### 2. Analyze Resume

- **Endpoint**: `POST /api/analyze`
- **Content-Type**: `multipart/form-data`
- **Request Parameters**:
  - `resume` *(file, required)*: PDF resume file (maximum 5 MB).
  - `job_description` *(string, required)*: Non-empty target job description text.
- **Sample Request (cURL)**:
  ```bash
  curl -X POST "http://localhost:8000/api/analyze" \
    -F "resume=@resume.pdf;type=application/pdf" \
    -F "job_description=Looking for a Python backend engineer experienced in FastAPI and PostgreSQL."
  ```
- **Sample Response** (`200 OK`):
  ```json
  {
    "filename": "resume.pdf",
    "extracted_text": "Software engineer with 4 years building APIs using Python, FastAPI, and PostgreSQL...",
    "character_count": 842,
    "text_similarity": 0.7421,
    "skill_coverage": 1.0,
    "matched_skills": [
      "FastAPI",
      "PostgreSQL",
      "Python"
    ],
    "missing_skills": [],
    "resume_only_skills": [
      "Docker",
      "Git"
    ],
    "notes": [
      "text_similarity is based on shared vocabulary (TF-IDF + cosine similarity). It does not measure experience, seniority, or cultural fit.",
      "missing_skills means those skills were not detected in the resume text. The candidate may still have the skill but used different wording."
    ]
  }
  ```
- **Error Responses**:
  - `400 Bad Request`: Empty job description, non-PDF file extension, or invalid PDF magic bytes signature.
  - `413 Payload Too Large`: Resume file exceeds 5 MB.
  - `422 Unprocessable Entity`: Scanned or image-only PDF with no extractable text layer.

---

## 🛠️ Tech Stack

- **Backend**: Python 3.11+, [FastAPI](https://fastapi.tiangolo.com/), Uvicorn, [PyMuPDF](https://pymupdf.readthedocs.io/), [scikit-learn](https://scikit-learn.org/), pytest, httpx.
- **Frontend**: React 19, Vite 8, Vanilla CSS design system.

---

## 📂 Project Structure

```
smartmatch-ai/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI endpoints, CORS, and file validation
│   │   └── services/
│   │       ├── matcher.py          # TF-IDF similarity & regex skill extraction
│   │       └── pdf_parser.py       # PyMuPDF in-memory text extraction
│   ├── tests/
│   │   └── test_backend.py         # 46 automated pytest test cases
│   ├── conftest.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api.js                  # Frontend API client
│   │   ├── App.jsx                 # Dashboard UI component
│   │   ├── App.css                 # Application styling
│   │   ├── index.css               # Global theme & CSS variables
│   │   └── sampleData.js           # Sample job descriptions
│   ├── .env.example            # Environment configuration template
│   ├── index.html
│   └── package.json
├── worked_till_now.md              # Detailed project history & architecture report
└── README.md
```

---

## ⚡ Quick Start

### Prerequisites
- **Python**: 3.11 or higher (tested on 3.14.6)
- **Node.js**: `^20.19.0` or `>=22.12.0` (as required by Vite 8; tested on v24.16.0)

### 1. Backend Setup

```bash
cd backend
python -m venv .venv
```

**Activate the virtual environment:**
- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\activate
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

**Install dependencies and start the server:**
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API server runs at: `http://localhost:8000`
- Interactive Swagger docs: `http://localhost:8000/docs`

### 2. Run Backend Tests

```bash
cd backend
# Windows:
.venv\Scripts\pytest tests/ -v
# macOS / Linux:
pytest tests/ -v
```

### 3. Frontend Setup

```bash
cd frontend
npm install
```

*(Optional)* Configure the backend URL if your API runs on a non-default host or port:
```bash
# Copy example environment configuration
cp .env.example .env
```
> **Note on `VITE_API_BASE_URL`**: By default, the frontend sends requests to `http://127.0.0.1:8000`. You can customize this by setting `VITE_API_BASE_URL` in `frontend/.env` (see [`frontend/.env.example`](frontend/.env.example)).

**Start the frontend development server:**
```bash
npm run dev
```
- Web application runs at: `http://localhost:5173`

---

## 📖 Detailed Work Log

For the comprehensive breakdown of implementation details, algorithms, regex design choices, and test matrices, refer to [worked_till_now.md](worked_till_now.md).
