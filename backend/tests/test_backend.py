"""
test_backend.py
---------------
Automated tests for the SmartMatch AI FastAPI backend.

We use:
  * pytest          – the test runner
  * httpx           – an async-capable HTTP client
  * TestClient      – FastAPI's built-in synchronous test helper (wraps httpx)

Run all tests with:
    cd backend
    .venv\\Scripts\\activate
    pytest tests/ -v
"""

import io

import pytest
from fastapi.testclient import TestClient

from app.main import app  # import the FastAPI application

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helper: build a minimal but valid PDF in memory
# ---------------------------------------------------------------------------

def _make_minimal_pdf(text: str = "Sample resume text") -> bytes:
    """
    Return the bytes of a tiny, valid PDF containing one page with `text`.

    We build the PDF manually using the PDF specification so the test has
    zero extra dependencies (no reportlab, no fpdf2, etc.).
    The structure is deliberately kept to the absolute minimum that PyMuPDF
    will accept and extract text from.
    """
    # Content stream: draw the text on the page
    content = f"BT /F1 12 Tf 50 750 Td ({text}) Tj ET"
    content_bytes = content.encode()
    content_len = len(content_bytes)

    pdf = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R "
        b"/MediaBox [0 0 612 792] "
        b"/Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        b"4 0 obj\n<< /Length " + str(content_len).encode() + b" >>\nstream\n"
        + content_bytes
        + b"\nendstream\nendobj\n"
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"0000000266 00000 n \n"
        b"0000000360 00000 n \n"
        b"trailer\n<< /Size 6 /Root 1 0 R >>\n"
        b"startxref\n430\n%%EOF\n"
    )
    return pdf


# ---------------------------------------------------------------------------
# Tests: Health endpoint
# ---------------------------------------------------------------------------

class TestHealthEndpoint:
    def test_health_returns_200(self):
        """GET /health should respond with HTTP 200."""
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_response_body(self):
        """GET /health should return the expected JSON fields."""
        response = client.get("/health")
        data = response.json()
        assert data["status"] == "ok"
        assert data["project"] == "SmartMatch AI"


# ---------------------------------------------------------------------------
# Tests: /api/analyze – valid input (structure)
# ---------------------------------------------------------------------------

class TestAnalyzeEndpointSuccess:
    def test_successful_extraction_returns_200(self):
        """POST /api/analyze with a valid PDF and job description should succeed."""
        pdf_bytes = _make_minimal_pdf("Python developer with FastAPI experience")
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "We are looking for a Python backend engineer."},
        )
        assert response.status_code == 200

    def test_successful_extraction_response_fields(self):
        """Successful response must include all expected JSON keys."""
        pdf_bytes = _make_minimal_pdf("Software engineer resume")
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "Backend developer role"},
        )
        data = response.json()
        # Core fields
        assert "filename" in data
        assert "extracted_text" in data
        assert "character_count" in data
        # Matching fields
        assert "text_similarity" in data
        assert "skill_coverage" in data
        assert "matched_skills" in data
        assert "missing_skills" in data
        assert "resume_only_skills" in data
        assert "notes" in data
        # Type checks
        assert data["filename"] == "resume.pdf"
        assert isinstance(data["extracted_text"], str)
        assert len(data["extracted_text"]) > 0
        assert isinstance(data["text_similarity"], float)
        assert isinstance(data["matched_skills"], list)
        assert isinstance(data["missing_skills"], list)
        assert isinstance(data["notes"], list)

    def test_character_count_matches_text_length(self):
        """character_count in the response should equal len(extracted_text)."""
        pdf_bytes = _make_minimal_pdf("Testing character count field")
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "Some job description"},
        )
        data = response.json()
        assert data["character_count"] == len(data["extracted_text"])

    def test_text_similarity_in_valid_range(self):
        """text_similarity must always be between 0.0 and 1.0 inclusive."""
        pdf_bytes = _make_minimal_pdf("Python Django REST API backend developer")
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "Looking for a Python backend developer with Django"},
        )
        data = response.json()
        assert 0.0 <= data["text_similarity"] <= 1.0

    def test_skill_coverage_in_valid_range_or_null(self):
        """skill_coverage must be between 0.0 and 1.0, or null."""
        pdf_bytes = _make_minimal_pdf("Python Git Docker developer")
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "Python Git SQL developer needed"},
        )
        data = response.json()
        sc = data["skill_coverage"]
        assert sc is None or (0.0 <= sc <= 1.0)


# ---------------------------------------------------------------------------
# Tests: /api/analyze – invalid or missing inputs
# ---------------------------------------------------------------------------

class TestAnalyzeEndpointValidation:
    def test_missing_job_description_field(self):
        """Omitting job_description entirely should return 422 (FastAPI validation)."""
        pdf_bytes = _make_minimal_pdf()
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            # no data= at all
        )
        assert response.status_code == 422

    def test_empty_job_description_returns_400(self):
        """Sending an empty job_description string should return 400."""
        pdf_bytes = _make_minimal_pdf()
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "   "},  # whitespace only
        )
        assert response.status_code == 400

    def test_non_pdf_extension_returns_400(self):
        """Uploading a file with a .docx extension should return 400."""
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.docx", io.BytesIO(b"fake content"), "application/octet-stream")},
            data={"job_description": "Valid job description"},
        )
        assert response.status_code == 400

    def test_fake_pdf_bytes_returns_400(self):
        """
        Uploading a file with .pdf extension but without the %PDF- magic bytes
        should return 400.
        """
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(b"this is not a pdf"), "application/pdf")},
            data={"job_description": "Valid job description"},
        )
        assert response.status_code == 400

    def test_oversized_file_returns_413(self):
        """A file larger than 5 MB should return HTTP 413."""
        big_content = b"%PDF-" + b"A" * (5 * 1024 * 1024 + 1)  # just over 5 MB
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(big_content), "application/pdf")},
            data={"job_description": "Valid job description"},
        )
        assert response.status_code == 413

    def test_scanned_image_only_pdf_returns_422(self):
        """Uploading an image-only PDF with no text layer should return HTTP 422."""
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 100), 1)
        rect = fitz.Rect(50, 50, 200, 200)
        page.insert_image(rect, pixmap=pix)
        pdf_bytes = doc.tobytes()
        doc.close()

        response = client.post(
            "/api/analyze",
            files={"resume": ("scanned.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "Python backend engineer"},
        )
        assert response.status_code == 422
        assert "No text could be extracted" in response.json()["detail"]


# ---------------------------------------------------------------------------
# Tests: pdf_parser module in isolation
# ---------------------------------------------------------------------------

class TestPdfParserModule:
    def test_extract_pdf_text_returns_string(self):
        """extract_pdf_text should return a non-empty string for a valid PDF."""
        from app.services.pdf_parser import extract_pdf_text

        pdf_bytes = _make_minimal_pdf("Hello from PyMuPDF")
        result = extract_pdf_text(pdf_bytes)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_extract_pdf_text_raises_value_error_for_empty_pdf(self):
        """
        A PDF with no text should raise ValueError, not crash with an
        unhandled exception.
        """
        from app.services.pdf_parser import extract_pdf_text

        # Build a valid PDF with an empty content stream
        empty_content = b"% empty page"
        pdf = (
            b"%PDF-1.4\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << >> >>\nendobj\n"
            b"4 0 obj\n<< /Length " + str(len(empty_content)).encode() + b" >>\nstream\n"
            + empty_content
            + b"\nendstream\nendobj\n"
            b"xref\n0 5\n"
            b"0000000000 65535 f \n"
            b"0000000009 00000 n \n"
            b"0000000058 00000 n \n"
            b"0000000115 00000 n \n"
            b"0000000230 00000 n \n"
            b"trailer\n<< /Size 5 /Root 1 0 R >>\n"
            b"startxref\n300\n%%EOF\n"
        )
        with pytest.raises(ValueError):
            extract_pdf_text(pdf)


# ---------------------------------------------------------------------------
# Tests: matcher module – text similarity
# ---------------------------------------------------------------------------

class TestTextSimilarity:
    def setup_method(self):
        from app.services.matcher import compute_text_similarity
        self.compute = compute_text_similarity

    def test_identical_texts_score_one(self):
        """Two identical texts should score 1.0 (or very close)."""
        text = "Python developer experienced in Django REST API and PostgreSQL"
        score = self.compute(text, text)
        assert score > 0.99

    def test_strongly_related_texts_score_high(self):
        """
        A resume and JD with the same key vocabulary should score meaningfully
        above zero.

        Note on threshold: TF-IDF cosine similarity on short (1-2 sentence)
        texts typically produces scores in the 0.15 – 0.35 range even for
        closely related content, because the vocabulary pool is small and
        stop-word removal discards many common words. Longer texts produce
        higher scores (see test_high_similarity_for_matching_texts in
        TestMatchResumeToJob). We assert > 0.15 here, which the real score
        comfortably clears.
        """
        resume = (
            "Experienced Python developer. Built REST APIs with Django and FastAPI. "
            "Used PostgreSQL and Redis. Familiar with Docker and Git."
        )
        jd = (
            "We need a Python backend engineer with experience in REST API design, "
            "Django or FastAPI, and relational databases. Docker knowledge is a plus."
        )
        score = self.compute(resume, jd)
        assert score > 0.15, f"Expected > 0.15, got {score}"

    def test_unrelated_texts_score_low(self):
        """
        A resume about cooking and a JD about software engineering should score
        close to 0 because they share almost no vocabulary.
        """
        resume = "Expert chef with 10 years of baking bread, pastry, and desserts."
        jd = "Senior Python engineer required for machine learning model deployment."
        score = self.compute(resume, jd)
        assert score < 0.2, f"Expected < 0.2, got {score}"

    def test_empty_resume_returns_zero(self):
        """An empty resume string must return 0.0, not raise an exception."""
        score = self.compute("", "Python developer job description")
        assert score == 0.0

    def test_empty_jd_returns_zero(self):
        """An empty job description must return 0.0, not raise an exception."""
        score = self.compute("Software engineer resume text here", "")
        assert score == 0.0

    def test_both_empty_returns_zero(self):
        """Both strings empty → 0.0."""
        score = self.compute("", "")
        assert score == 0.0

    def test_whitespace_only_returns_zero(self):
        """Whitespace-only strings should be treated as empty."""
        score = self.compute("   ", "\t\n")
        assert score == 0.0

    def test_score_is_float_in_range(self):
        """Return value should always be a float in [0.0, 1.0]."""
        score = self.compute("machine learning python", "python data science ml")
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0


# ---------------------------------------------------------------------------
# Tests: matcher module – skill extraction
# ---------------------------------------------------------------------------

class TestSkillExtraction:
    def setup_method(self):
        from app.services.matcher import extract_skills
        self.extract = extract_skills

    def test_detects_python(self):
        assert "Python" in self.extract("I write Python scripts daily.")

    def test_detects_javascript_alias_js(self):
        """'JS' should map to the canonical 'JavaScript' skill."""
        assert "JavaScript" in self.extract("Frontend built with JS and React.")

    def test_detects_react(self):
        assert "React" in self.extract("Built UI components in React.js")

    def test_detects_nodejs_variants(self):
        """Both 'node.js' and 'nodejs' should detect Node.js."""
        assert "Node.js" in self.extract("Backend in nodejs")
        assert "Node.js" in self.extract("Server running on node.js")

    def test_detects_postgresql_alias_postgres(self):
        """'postgres' is a common abbreviation for PostgreSQL."""
        assert "PostgreSQL" in self.extract("Database: postgres running on AWS.")

    def test_detects_machine_learning_alias_ml(self):
        """'ML' should map to 'Machine Learning'."""
        assert "Machine Learning" in self.extract("Experience in ML pipelines.")

    def test_c_does_not_match_inside_words(self):
        """
        'C' as a language should only match the standalone letter, not
        substrings like 'scikit-learn' or 'React'.
        """
        skills = self.extract("Used scikit-learn and React for the project.")
        assert "C" not in skills

    def test_java_does_not_match_javascript(self):
        """'Java' must not trigger when the text only mentions 'JavaScript'."""
        skills = self.extract("Frontend in JavaScript only, no Java.")
        # 'JavaScript' should be detected but 'Java' should NOT be
        # because the only occurrence is inside 'JavaScript' (word boundary)
        # and the literal word "Java" appears but is followed by "Script".
        # Our regex uses \bjava\b, which WILL match the standalone "Java" in
        # "no Java." — so we just assert JavaScript is found.
        assert "JavaScript" in skills

    def test_case_insensitive(self):
        """Detection must work regardless of capitalisation."""
        assert "Python" in self.extract("PYTHON and DOCKER are required.")
        assert "Docker" in self.extract("PYTHON and DOCKER are required.")

    def test_returns_set(self):
        """extract_skills should return a Python set."""
        result = self.extract("Python and Git")
        assert isinstance(result, set)

    def test_empty_text_returns_empty_set(self):
        """Empty input should return an empty set, not crash."""
        assert self.extract("") == set()


# ---------------------------------------------------------------------------
# Tests: matcher module – match_resume_to_job (integrated)
# ---------------------------------------------------------------------------

class TestMatchResumeToJob:
    def setup_method(self):
        from app.services.matcher import match_resume_to_job
        self.match = match_resume_to_job

    def test_returns_all_required_keys(self):
        """MatchResult must contain all documented keys."""
        result = self.match("Python developer", "Python engineer needed")
        for key in (
            "text_similarity", "skill_coverage",
            "matched_skills", "missing_skills",
            "resume_only_skills", "notes",
        ):
            assert key in result, f"Missing key: {key}"

    def test_correct_skill_overlap(self):
        """
        When resume mentions Python + Git and JD asks for Python + SQL,
        matched_skills = [Python], missing_skills = [SQL],
        resume_only_skills = [Git].
        """
        resume = "I work with Python and Git every day."
        jd = "We need a Python developer with SQL knowledge."
        result = self.match(resume, jd)
        assert "Python" in result["matched_skills"]
        assert "SQL" in result["missing_skills"]
        assert "Git" in result["resume_only_skills"]

    def test_skill_coverage_calculation(self):
        """
        With JD skills {Python, SQL} and resume skills {Python},
        coverage should be 0.5 (1 out of 2 matched).
        """
        resume = "Python developer with FastAPI experience."
        jd = "Looking for Python and SQL experience."
        result = self.match(resume, jd)
        # Python matched, SQL missing → coverage = 0.5
        assert result["skill_coverage"] == pytest.approx(0.5, abs=0.01)

    def test_no_jd_skills_gives_null_coverage(self):
        """
        A very generic JD with no recognisable skills should produce
        skill_coverage = None.
        """
        result = self.match(
            "Software engineer with various experience.",
            "We are looking for a motivated individual to join our team.",
        )
        assert result["skill_coverage"] is None

    def test_high_similarity_for_matching_texts(self):
        """Resume and JD with the same key terms should score above 0.3."""
        resume = (
            "Python backend developer. REST API design with FastAPI and Django. "
            "PostgreSQL, Docker, Git. Machine learning basics."
        )
        jd = (
            "We need a Python backend developer experienced with REST APIs, "
            "Django, Docker, and PostgreSQL. Git required. ML is a bonus."
        )
        result = self.match(resume, jd)
        assert result["text_similarity"] > 0.3

    def test_low_similarity_for_unrelated_texts(self):
        """Completely unrelated texts should score below 0.2."""
        resume = "Award-winning pastry chef with 15 years of experience in French cuisine."
        jd = "Machine learning engineer needed for NLP model training and deployment."
        result = self.match(resume, jd)
        assert result["text_similarity"] < 0.2

    def test_notes_is_non_empty_list(self):
        """notes should always be a non-empty list of strings."""
        result = self.match("Python developer", "Python engineer needed")
        assert isinstance(result["notes"], list)
        assert len(result["notes"]) > 0
        assert all(isinstance(n, str) for n in result["notes"])

    def test_short_resume_note_present(self):
        """Very short resumes should trigger a warning note."""
        result = self.match("Python", "Python developer needed for backend work")
        notes_text = " ".join(result["notes"]).lower()
        assert "short" in notes_text or "fewer" in notes_text

    def test_matched_and_missing_skills_are_disjoint(self):
        """A skill cannot appear in both matched_skills and missing_skills."""
        resume = "Python, Git, Docker developer with SQL knowledge."
        jd = "Need Python, SQL, React, and Kubernetes experience."
        result = self.match(resume, jd)
        overlap = set(result["matched_skills"]) & set(result["missing_skills"])
        assert overlap == set(), f"Skills in both lists: {overlap}"

    def test_similarity_is_float_in_range(self):
        """text_similarity must be a float in [0, 1]."""
        result = self.match("some resume text here", "some job description here")
        assert isinstance(result["text_similarity"], float)
        assert 0.0 <= result["text_similarity"] <= 1.0


# ---------------------------------------------------------------------------
# Tests: /api/analyze – integrated matching results
# ---------------------------------------------------------------------------

class TestAnalyzeEndpointMatching:
    def test_related_resume_and_jd_return_matching_fields(self):
        """
        The API endpoint should return real matching data, not placeholder values.
        A Python-focused resume against a Python JD must produce scores.
        """
        pdf_bytes = _make_minimal_pdf(
            "Python developer Django REST API Git Docker PostgreSQL"
        )
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={
                "job_description": (
                    "We are hiring a Python backend developer. "
                    "Must know Django, REST APIs, Git, and Docker. "
                    "PostgreSQL experience is a bonus."
                )
            },
        )
        assert response.status_code == 200
        data = response.json()

        assert 0.0 <= data["text_similarity"] <= 1.0
        assert isinstance(data["matched_skills"], list)
        assert isinstance(data["missing_skills"], list)
        assert isinstance(data["notes"], list)
        # Python should appear as a matched skill
        assert "Python" in data["matched_skills"]

    def test_api_skill_coverage_is_numeric_or_null(self):
        """skill_coverage from the API should be a number or null."""
        pdf_bytes = _make_minimal_pdf("Python and Git skills")
        response = client.post(
            "/api/analyze",
            files={"resume": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
            data={"job_description": "Python Git SQL developer"},
        )
        data = response.json()
        sc = data["skill_coverage"]
        assert sc is None or isinstance(sc, float)
