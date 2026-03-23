export const API = 'http://localhost:8000';

/**
 * Upload a .tex file and create a backend session.
 * @param {File} file
 * @returns {Promise<{session_id, filename, message}>}
 */
export async function uploadResume(file) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${API}/api/upload-resume`, { method: 'POST', body: form });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json();
}

/**
 * Send the job description to the backend for this session.
 * @param {string} sessionId
 * @param {string} jobDescription
 * @returns {Promise<{status, opening_message}>}
 */
export async function setJobDescription(sessionId, jobDescription) {
  const res = await fetch(`${API}/api/set-jd`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, job_description: jobDescription }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

/**
 * Fetch the current LaTeX content for a session.
 * @param {string} sessionId
 * @returns {Promise<{latex_content, filename}>}
 */
export async function getLatex(sessionId) {
  const res = await fetch(`${API}/api/latex/${sessionId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

/**
 * Stream agent response via SSE (ReadableStream).
 * @param {string} sessionId
 * @param {string} message
 * @returns {Promise<ReadableStreamDefaultReader>}
 */
export async function streamChat(sessionId, message) {
  const res = await fetch(`${API}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.body.getReader();
}
