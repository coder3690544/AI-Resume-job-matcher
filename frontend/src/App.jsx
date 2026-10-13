/**
 * App.jsx — SmartMatch AI
 * -----------------------
 * Single-page React application for the AI Resume–Job Matcher.
 *
 * State:
 *   pdfFile         — the File object selected by the user (or null)
 *   jobDescription  — text in the job description textarea
 *   status          — 'idle' | 'loading' | 'success' | 'error'
 *   result          — parsed JSON from the backend (or null)
 *   errorMessage    — error string to show in the error banner (or null)
 *   usedSample      — whether the JD was populated from the sample button
 *   isDragOver      — tracks drag-and-drop state for the file zone
 *
 * Design decisions:
 *   - All state lives in App; no extra state library needed at this scale.
 *   - We format text_similarity and skill_coverage as percentages because
 *     both are confirmed 0-to-1 floats from the backend contract.
 *   - We never fabricate results; the results section only renders when
 *     status === 'success' and result is non-null.
 */

import { useCallback, useRef, useState } from 'react';
import './App.css';
import { analyzeResume } from './api';
import { SAMPLE_JD } from './sampleData';

// ---------------------------------------------------------------------------
// SVG icon components (inline — no icon-library dependency)
// ---------------------------------------------------------------------------

function IconDocument({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
      <polyline points="10 9 9 9 8 9" />
    </svg>
  );
}

function IconUpload({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <polyline points="16 16 12 12 8 16" />
      <line x1="12" y1="12" x2="12" y2="21" />
      <path d="M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3" />
    </svg>
  );
}

function IconSearch({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}

function IconChartBar({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10" />
      <line x1="12" y1="20" x2="12" y2="4" />
      <line x1="6" y1="20" x2="6" y2="14" />
      <line x1="2" y1="20" x2="22" y2="20" />
    </svg>
  );
}

function IconInfo({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <line x1="12" y1="16" x2="12" y2="12" />
      <line x1="12" y1="8" x2="12.01" y2="8" />
    </svg>
  );
}

function IconAlertCircle({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <line x1="12" y1="8" x2="12" y2="12" />
      <line x1="12" y1="16" x2="12.01" y2="16" />
    </svg>
  );
}

function IconZap({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
    </svg>
  );
}

function IconCheck({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

function IconWarning({ className }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
      <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="17" x2="12.01" y2="17" />
    </svg>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Format a 0-to-1 float as a percentage string, e.g. 0.743 → "74.3%" */
function fmtPct(value) {
  if (value == null) return 'N/A';
  return `${(value * 100).toFixed(1)}%`;
}

/** Human-readable file size. */
function fmtBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

// ---------------------------------------------------------------------------
// ScoreCard
// ---------------------------------------------------------------------------

function ScoreCard({ label, value, sublabel }) {
  const pct = value != null ? Math.round(value * 100) : null;
  return (
    <div className="score-card">
      <div className="score-card__label">{label}</div>
      <div className={`score-card__value ${value == null ? 'score-card__value--na' : ''}`}>
        {value == null ? 'N / A' : fmtPct(value)}
      </div>
      {value != null && (
        <div className="progress-bar">
          <div
            className="progress-bar__fill"
            style={{ width: `${pct}%` }}
            role="progressbar"
            aria-valuenow={pct}
            aria-valuemin={0}
            aria-valuemax={100}
          />
        </div>
      )}
      {sublabel && <div className="score-card__sublabel">{sublabel}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// SkillsSection
// ---------------------------------------------------------------------------

function SkillsSection({ title, skills, variant, emptyText }) {
  const count = skills?.length ?? 0;
  const badgeClass = `skills-section__count badge--${variant}`;
  const tagClass = `tag tag--${variant}`;

  return (
    <div className={`skills-section ${count === 0 ? 'skills-section--empty' : ''}`}>
      <div className="skills-section__header">
        <div className="skills-section__title">
          {variant === 'matched' && <IconCheck className="card__title-icon" />}
          {variant === 'missing' && <IconAlertCircle className="card__title-icon" />}
          {variant === 'extra' && <IconInfo className="card__title-icon" />}
          {title}
        </div>
        <span className={badgeClass}>{count}</span>
      </div>
      <div className="skills-section__body">
        {count === 0 ? (
          <span>{emptyText}</span>
        ) : (
          <div className="tag-list">
            {skills.map((skill) => (
              <span key={skill} className={tagClass}>{skill}</span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// EmptyState
// ---------------------------------------------------------------------------

function EmptyState() {
  return (
    <div className="empty-state">
      <IconChartBar className="empty-state__icon" />
      <h2 className="empty-state__title">No analysis yet</h2>
      <p className="empty-state__desc">
        Fill in the form on the left and click <strong>Analyse Resume</strong> to see your results here.
      </p>
      <ol className="empty-state__steps">
        <li className="empty-state__step">
          <span className="step-num">1</span>
          Upload your PDF resume (max 5 MB)
        </li>
        <li className="empty-state__step">
          <span className="step-num">2</span>
          Paste the target job description
        </li>
        <li className="empty-state__step">
          <span className="step-num">3</span>
          Click <strong>Analyse Resume</strong>
        </li>
      </ol>
    </div>
  );
}

// ---------------------------------------------------------------------------
// ResultsPanel
// ---------------------------------------------------------------------------

function ResultsPanel({ result, usedSample }) {
  return (
    <div className="results">
      {usedSample && (
        <div className="sample-notice">
          <IconWarning style={{ width: 14, height: 14, flexShrink: 0 }} />
          Sample job description was used — results reflect the sample, not a real posting.
        </div>
      )}

      <div className="results__header">
        <p className="results__filename">
          Resume: <span>{result.filename}</span>
          {' · '}
          <span>{result.character_count.toLocaleString()} chars extracted</span>
        </p>
      </div>

      {/* Scores */}
      <div className="scores-grid">
        <ScoreCard
          label="Text Similarity"
          value={result.text_similarity}
          sublabel="Vocabulary overlap (TF-IDF)"
        />
        <ScoreCard
          label="Skill Coverage"
          value={result.skill_coverage}
          sublabel={result.skill_coverage == null ? 'No skills detected in JD' : 'JD skills found in resume'}
        />
      </div>

      {/* Skill lists */}
      <SkillsSection
        title="Matched Skills"
        skills={result.matched_skills}
        variant="matched"
        emptyText="No recognised technical skills matched between the resume and job description."
      />

      <SkillsSection
        title="Missing from Resume"
        skills={result.missing_skills}
        variant="missing"
        emptyText="No skill gaps detected — all recognised JD skills appear in the resume."
      />

      <SkillsSection
        title="Additional Resume Skills"
        skills={result.resume_only_skills}
        variant="extra"
        emptyText="No extra skills detected in the resume beyond those listed in the JD."
      />

      {/* Notes from the backend */}
      {result.notes && result.notes.length > 0 && (
        <div>
          <div className="card__title" style={{ fontSize: 'var(--font-size-sm)', marginBottom: 'var(--space-2)' }}>
            <IconInfo className="card__title-icon" /> Notes
          </div>
          <div className="notes-list">
            {result.notes.map((note, i) => (
              <div key={i} className="note-item">
                <IconInfo />
                <span>{note}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main App
// ---------------------------------------------------------------------------

export default function App() {
  const [pdfFile, setPdfFile]               = useState(null);
  const [jobDescription, setJobDescription] = useState('');
  const [status, setStatus]                 = useState('idle');   // idle | loading | success | error
  const [result, setResult]                 = useState(null);
  const [errorMessage, setErrorMessage]     = useState(null);
  const [usedSample, setUsedSample]         = useState(false);
  const [isDragOver, setIsDragOver]         = useState(false);
  const [validationError, setValidationError] = useState(null);

  const fileInputRef = useRef(null);

  // ---- File handling ----

  const handleFileChange = useCallback((file) => {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setValidationError('Please select a PDF file (.pdf extension required).');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setValidationError('The selected file is larger than 5 MB. Please choose a smaller PDF.');
      return;
    }
    setValidationError(null);
    setPdfFile(file);
  }, []);

  const handleInputChange = (e) => {
    handleFileChange(e.target.files?.[0]);
  };

  const handleRemoveFile = () => {
    setPdfFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const handleDragLeave = () => setIsDragOver(false);

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragOver(false);
    handleFileChange(e.dataTransfer.files?.[0]);
  };

  // ---- Sample JD ----

  const handleUseSample = () => {
    setJobDescription(SAMPLE_JD);
    setUsedSample(true);
  };

  const handleJdChange = (e) => {
    setJobDescription(e.target.value);
    if (usedSample) setUsedSample(false);
  };

  // ---- Submission ----

  const handleSubmit = async (e) => {
    e.preventDefault();
    setValidationError(null);

    if (!pdfFile) {
      setValidationError('Please upload a PDF resume before analysing.');
      return;
    }
    if (!jobDescription.trim()) {
      setValidationError('Please enter a job description.');
      return;
    }

    setStatus('loading');
    setResult(null);
    setErrorMessage(null);

    try {
      const data = await analyzeResume(pdfFile, jobDescription);
      setResult(data);
      setStatus('success');
    } catch (err) {
      setErrorMessage(err.message);
      setStatus('error');
    }
  };

  const isLoading = status === 'loading';

  // ---- Render ----

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <div className="header__inner">
          <div className="header__logo" aria-hidden="true">
            <IconZap style={{ width: 18, height: 18, color: 'white' }} />
          </div>
          <h1 className="header__title">SmartMatch AI</h1>
          <span className="header__subtitle">Resume & Job Description Analyser</span>
        </div>
      </header>

      {/* Main workspace */}
      <main className="main">
        <div className="workspace">

          {/* ---- Left: Input panel ---- */}
          <section aria-label="Resume analysis input">
            <form onSubmit={handleSubmit} noValidate>

              {/* Resume upload */}
              <div className="card" style={{ marginBottom: 'var(--space-5)' }}>
                <h2 className="card__title">
                  <IconDocument className="card__title-icon" />
                  Resume
                </h2>

                <div className="form-group">
                  <label className="form-label">
                    PDF File<span className="required">*</span>
                  </label>

                  {!pdfFile ? (
                    <div
                      className={`file-zone ${isDragOver ? 'file-zone--dragover' : ''}`}
                      onDragOver={handleDragOver}
                      onDragLeave={handleDragLeave}
                      onDrop={handleDrop}
                      onClick={() => fileInputRef.current?.click()}
                      role="button"
                      tabIndex={0}
                      aria-label="Upload PDF resume"
                      onKeyDown={(e) => e.key === 'Enter' && fileInputRef.current?.click()}
                    >
                      <input
                        ref={fileInputRef}
                        id="resume-input"
                        type="file"
                        accept=".pdf"
                        className="file-zone__input"
                        onChange={handleInputChange}
                        disabled={isLoading}
                        aria-label="Select PDF resume"
                      />
                      <IconUpload className="file-zone__icon" />
                      <p className="file-zone__label">Click to upload or drag & drop</p>
                      <p className="file-zone__hint">PDF only · Max 5 MB</p>
                    </div>
                  ) : (
                    <div className="file-zone file-zone--has-file">
                      <div className="file-zone__selected">
                        <IconDocument className="file-zone__file-icon" />
                        <div className="file-zone__file-info">
                          <div className="file-zone__filename">{pdfFile.name}</div>
                          <div className="file-zone__filesize">{fmtBytes(pdfFile.size)}</div>
                        </div>
                        <button
                          type="button"
                          className="file-zone__remove"
                          onClick={handleRemoveFile}
                          disabled={isLoading}
                          aria-label="Remove selected file"
                        >
                          Change file
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Job description */}
              <div className="card">
                <h2 className="card__title">
                  <IconSearch className="card__title-icon" />
                  Job Description
                </h2>

                <div className="form-group">
                  <label htmlFor="job-desc" className="form-label">
                    Paste the full job description<span className="required">*</span>
                  </label>
                  <textarea
                    id="job-desc"
                    className="textarea"
                    placeholder="Paste the job description here — the more detail, the better the analysis…"
                    value={jobDescription}
                    onChange={handleJdChange}
                    disabled={isLoading}
                    aria-label="Job description"
                    aria-required="true"
                  />
                  <div className="textarea-footer">
                    <span className="char-count">
                      {jobDescription.length.toLocaleString()} characters
                    </span>
                    <button
                      type="button"
                      className="sample-btn"
                      onClick={handleUseSample}
                      disabled={isLoading}
                      aria-label="Load a sample job description"
                    >
                      Use sample JD
                    </button>
                  </div>
                </div>

                {/* Validation error */}
                {validationError && (
                  <div className="error-banner" role="alert">
                    <IconAlertCircle />
                    <span>{validationError}</span>
                  </div>
                )}

                {/* API error */}
                {status === 'error' && errorMessage && (
                  <div className="error-banner" role="alert">
                    <IconAlertCircle />
                    <span>{errorMessage}</span>
                  </div>
                )}

                <button
                  type="submit"
                  id="analyze-btn"
                  className="btn-analyze"
                  disabled={isLoading}
                  aria-busy={isLoading}
                >
                  {isLoading ? (
                    <>
                      <span className="spinner" aria-hidden="true" />
                      Analysing…
                    </>
                  ) : (
                    <>
                      <IconZap style={{ width: 18, height: 18 }} />
                      Analyse Resume
                    </>
                  )}
                </button>
              </div>

            </form>
          </section>

          {/* ---- Right: Results panel ---- */}
          <section aria-label="Analysis results" aria-live="polite">
            <div className="card">
              <h2 className="card__title">
                <IconChartBar className="card__title-icon" />
                Results
              </h2>

              {status === 'idle' && <EmptyState />}
              {status === 'loading' && <EmptyState />}
              {status === 'success' && result && (
                <ResultsPanel result={result} usedSample={usedSample} />
              )}
            </div>
          </section>

        </div>
      </main>

      {/* Footer */}
      <footer className="footer">
        SmartMatch AI · Fresher Interview Project · Results are generated by NLP keyword matching and are not a hiring assessment.
      </footer>
    </div>
  );
}
