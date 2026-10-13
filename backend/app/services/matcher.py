"""
matcher.py
----------
NLP matching engine for SmartMatch AI.

This module does two independent things:
  1. Text similarity  — uses TF-IDF vectors + cosine similarity to produce
                        a float in [0, 1] showing how "vocabulary-close"
                        the resume and job description are.
  2. Skill matching   — checks both texts against a configurable dictionary
                        of common entry-level technical skills and returns
                        which skills were found in each document.

Why TF-IDF + cosine similarity?
  * Requires no internet connection or external API.
  * Ships with scikit-learn, which is a standard data-science library.
  * Fast enough to run synchronously inside a web request.
  * Easy to understand: words that appear often in one document but rarely
    everywhere else are weighted higher; then we measure the "angle" between
    the two weighted word-bags.

Limitations (mentioned in the API response so users aren't misled):
  * TF-IDF ignores word order and meaning (e.g. "Python" the language and
    "python" the snake are the same token).
  * Very short texts produce unreliable similarity scores.
  * Skill detection is keyword-based — it cannot infer implicit knowledge.
"""

import re
from typing import TypedDict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# ---------------------------------------------------------------------------
# Skill dictionary
# ---------------------------------------------------------------------------
# Each entry maps a canonical display name → a list of patterns that count
# as a match (all matched case-insensitively, as whole words / phrases).
#
# "Whole word" matching is enforced with word-boundary anchors (\b) so that,
# for example, "C" does not match inside "scikit-learn" or "react".

SKILL_ALIASES: dict[str, list[str]] = {
    # --- Languages ---
    "Python":           [r"python"],
    "C":                [r"\bc\b"],          # exact letter C
    "C++":              [r"c\+\+", r"cpp"],
    "C#":               [r"c#", r"c sharp"],
    "Java":             [r"\bjava\b"],        # \b avoids matching "javascript"
    "JavaScript":       [r"javascript", r"\bjs\b"],
    "TypeScript":       [r"typescript", r"\bts\b"],
    "Go":               [r"\bgo\b", r"golang"],
    "Rust":             [r"\brust\b"],
    "Kotlin":           [r"kotlin"],
    "Swift":            [r"\bswift\b"],
    "PHP":              [r"\bphp\b"],
    "Ruby":             [r"\bruby\b"],
    "R":                [r"\br\b"],

    # --- Web / Frontend ---
    "React":            [r"\breact\b", r"react\.js", r"reactjs"],
    "Angular":          [r"angular"],
    "Vue.js":           [r"vue\.js", r"vuejs", r"\bvue\b"],
    "HTML":             [r"\bhtml\b"],
    "CSS":              [r"\bcss\b"],
    "Bootstrap":        [r"bootstrap"],
    "Tailwind CSS":     [r"tailwind"],

    # --- Backend / Frameworks ---
    "Node.js":          [r"node\.js", r"nodejs", r"\bnode\b"],
    "FastAPI":          [r"fastapi"],
    "Django":           [r"django"],
    "Flask":            [r"flask"],
    "Spring Boot":      [r"spring boot", r"springboot"],
    "Express.js":       [r"express\.js", r"expressjs", r"\bexpress\b"],
    "REST APIs":        [r"rest api", r"restful", r"rest\b"],
    "GraphQL":          [r"graphql"],

    # --- Databases ---
    "SQL":              [r"\bsql\b"],
    "PostgreSQL":       [r"postgresql", r"postgres"],
    "MySQL":            [r"mysql"],
    "MongoDB":          [r"mongodb", r"mongo\b"],
    "SQLite":           [r"sqlite"],
    "Redis":            [r"\bredis\b"],

    # --- DevOps / Tools ---
    "Git":              [r"\bgit\b"],
    "GitHub":           [r"github"],
    "GitLab":           [r"gitlab"],
    "Docker":           [r"docker"],
    "Kubernetes":       [r"kubernetes", r"\bk8s\b"],
    "Linux":            [r"linux"],
    "Bash":             [r"\bbash\b"],
    "CI/CD":            [r"ci/cd", r"\bcicd\b", r"continuous integration",
                         r"continuous deployment"],

    # --- Cloud ---
    "AWS":              [r"\baws\b", r"amazon web services"],
    "Azure":            [r"\bazure\b"],
    "GCP":              [r"\bgcp\b", r"google cloud"],

    # --- Data / ML ---
    "Machine Learning": [r"machine learning", r"\bml\b"],
    "Deep Learning":    [r"deep learning"],
    "TensorFlow":       [r"tensorflow"],
    "PyTorch":          [r"pytorch"],
    "Scikit-learn":     [r"scikit-learn", r"sklearn"],
    "Pandas":           [r"pandas"],
    "NumPy":            [r"numpy"],
    "Data Analysis":    [r"data analysis", r"data analytics"],
    "NLP":              [r"\bnlp\b", r"natural language processing"],
    "Computer Vision":  [r"computer vision"],

    # --- Other ---
    "Agile":            [r"agile", r"\bscrum\b"],
    "OOP":              [r"\boop\b", r"object.oriented"],
    "Data Structures":  [r"data structures", r"algorithms"],
}

# Pre-compile all patterns once at import time for speed.
# Structure: list of (canonical_name, compiled_pattern) pairs.
_COMPILED_SKILLS: list[tuple[str, re.Pattern]] = []
for _skill_name, _patterns in SKILL_ALIASES.items():
    combined = "|".join(f"(?:{p})" for p in _patterns)
    _COMPILED_SKILLS.append(
        (_skill_name, re.compile(combined, re.IGNORECASE))
    )


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------

class MatchResult(TypedDict):
    text_similarity: float          # 0.0 – 1.0
    skill_coverage: float | None    # 0.0 – 1.0, or None if JD has no skills
    matched_skills: list[str]       # skills in both resume and JD
    missing_skills: list[str]       # skills in JD but not resume
    resume_only_skills: list[str]   # skills in resume but not JD
    notes: list[str]                # human-readable caveats


# ---------------------------------------------------------------------------
# Text similarity
# ---------------------------------------------------------------------------

def compute_text_similarity(text_a: str, text_b: str) -> float:
    """
    Return a cosine similarity score in [0.0, 1.0] for two text strings.

    Returns 0.0 if either string is empty or has no usable vocabulary
    (e.g. consists only of numbers or stop-words that TF-IDF ignores).

    How it works:
      1. TfidfVectorizer converts each text into a vector where each
         dimension represents a word and its value is that word's TF-IDF
         weight (how distinctive the word is in this document).
      2. cosine_similarity measures the angle between the two vectors.
         An angle of 0° → score 1.0 (identical vocabulary distribution).
         An angle of 90° → score 0.0 (no vocabulary overlap at all).
    """
    a = text_a.strip()
    b = text_b.strip()
    if not a or not b:
        return 0.0

    try:
        # sublinear_tf=True dampens the effect of very frequent words.
        # stop_words="english" removes common words like "the", "and", "is".
        vectorizer = TfidfVectorizer(sublinear_tf=True, stop_words="english")
        tfidf_matrix = vectorizer.fit_transform([a, b])
    except ValueError:
        # Raised when the vocabulary is empty after stop-word removal
        # (e.g. the text is only "the the the").
        return 0.0

    score = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
    # Round to 4 decimal places so JSON output is tidy.
    return round(float(score), 4)


# ---------------------------------------------------------------------------
# Skill extraction
# ---------------------------------------------------------------------------

def extract_skills(text: str) -> set[str]:
    """
    Return the set of canonical skill names detected in `text`.

    Detection is case-insensitive and uses whole-word / phrase patterns
    to avoid false positives like matching "C" inside "scikit-learn".
    """
    found: set[str] = set()
    for skill_name, pattern in _COMPILED_SKILLS:
        if pattern.search(text):
            found.add(skill_name)
    return found


# ---------------------------------------------------------------------------
# Main matching function
# ---------------------------------------------------------------------------

def match_resume_to_job(resume_text: str, job_description: str) -> MatchResult:
    """
    Compare a resume against a job description and return a MatchResult dict.

    Args:
        resume_text:     Full text extracted from the uploaded PDF resume.
        job_description: The job description entered by the user.

    Returns:
        A MatchResult TypedDict with similarity scores, skill lists, and notes.
    """
    notes: list[str] = []

    # --- Text similarity ---
    similarity = compute_text_similarity(resume_text, job_description)

    # Warn when either input is very short (scores become less reliable).
    if len(resume_text.split()) < 30:
        notes.append(
            "The resume text is very short (fewer than 30 words). "
            "The text similarity score may not be reliable."
        )
    if len(job_description.split()) < 10:
        notes.append(
            "The job description is very short (fewer than 10 words). "
            "The text similarity score may not be reliable."
        )

    # --- Skill extraction ---
    resume_skills = extract_skills(resume_text)
    jd_skills     = extract_skills(job_description)

    matched_skills      = sorted(resume_skills & jd_skills)   # in both
    missing_skills      = sorted(jd_skills - resume_skills)   # in JD, not resume
    resume_only_skills  = sorted(resume_skills - jd_skills)   # in resume, not JD

    # --- Skill coverage ---
    # = (how many JD skills appear in the resume) / (total JD skills)
    if jd_skills:
        skill_coverage = round(len(matched_skills) / len(jd_skills), 4)
    else:
        skill_coverage = None
        notes.append(
            "No recognised technical skills were found in the job description, "
            "so skill_coverage could not be calculated."
        )

    # --- Standard disclaimers ---
    notes.append(
        "text_similarity is based on shared vocabulary (TF-IDF + cosine similarity). "
        "It does not measure experience, seniority, or cultural fit."
    )
    notes.append(
        "missing_skills means those skills were not detected in the resume text. "
        "The candidate may still have the skill but used different wording."
    )

    return MatchResult(
        text_similarity=similarity,
        skill_coverage=skill_coverage,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        resume_only_skills=resume_only_skills,
        notes=notes,
    )
