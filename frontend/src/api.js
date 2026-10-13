/**
 * api.js
 * -------
 * Thin wrapper around the SmartMatch AI backend HTTP API.
 *
 * The API base URL is read from the Vite environment variable
 * VITE_API_BASE_URL (set in .env). If the variable is not set,
 * we fall back to the default local-development address.
 *
 * We do NOT set a manual Content-Type header when using FormData —
 * the browser sets it automatically with the correct multipart boundary.
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000';

/**
 * Send a PDF resume and job description to the backend for analysis.
 *
 * @param {File}   pdfFile        - The PDF file selected by the user.
 * @param {string} jobDescription - The job description text.
 * @returns {Promise<object>}     - The parsed JSON response from the backend.
 * @throws {Error}               - With a human-readable message on failure.
 */
export async function analyzeResume(pdfFile, jobDescription) {
  const formData = new FormData();
  // Field names must match the FastAPI endpoint parameter names exactly.
  formData.append('resume', pdfFile);
  formData.append('job_description', jobDescription);

  let response;
  try {
    response = await fetch(`${API_BASE}/api/analyze`, {
      method: 'POST',
      body: formData,
      // ⚠️  Do NOT set Content-Type here — the browser adds the multipart
      //     boundary automatically when using FormData.
    });
  } catch (networkError) {
    throw new Error(
      'Cannot reach the backend. Make sure the FastAPI server is running at ' +
      API_BASE + ' and try again.'
    );
  }

  // Parse the JSON body regardless of status so we can read error details.
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(`Server returned an unexpected response (HTTP ${response.status}).`);
  }

  if (!response.ok) {
    // FastAPI error responses look like { "detail": "..." }
    const message = data?.detail ?? `Request failed with status ${response.status}.`;
    throw new Error(message);
  }

  return data;
}

/**
 * Ping the health endpoint so the UI can warn the user if the backend is down.
 *
 * @returns {Promise<boolean>} - true if the backend responds OK, false otherwise.
 */
export async function checkHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    return res.ok;
  } catch {
    return false;
  }
}
