import { useState, useRef, useCallback } from 'react';
import styles from './SetupPanel.module.css';
import { uploadResume, setJobDescription } from '../api';

export default function SetupPanel({ onSessionStart }) {
  const [file, setFile] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [uploadState, setUploadState] = useState('idle'); // idle|uploading|done|error
  const [uploadMsg, setUploadMsg] = useState('');
  const [jd, setJd] = useState('');
  const [starting, setStarting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef();

  const handleFile = useCallback(async (f) => {
    if (!f || !f.name.endsWith('.tex')) {
      setUploadMsg('Please select a .tex file');
      setUploadState('error');
      return;
    }
    setFile(f);
    setUploadState('uploading');
    setUploadMsg('Uploading…');
    try {
      const data = await uploadResume(f);
      setSessionId(data.session_id);
      setUploadState('done');
      setUploadMsg(`✓ ${data.filename} uploaded`);
    } catch (err) {
      setUploadState('error');
      setUploadMsg(`Error: ${err.message}`);
    }
  }, []);

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    handleFile(e.dataTransfer.files[0]);
  };

  const handleStart = async () => {
    if (!sessionId || !jd.trim()) return;
    setStarting(true);
    try {
      const data = await setJobDescription(sessionId, jd.trim());
      onSessionStart({
        sessionId,
        filename: file.name,
        openingMessage: data.opening_message,
      });
    } catch (err) {
      setStarting(false);
      setUploadMsg(`Failed to start: ${err.message}`);
    }
  };

  const canStart = uploadState === 'done' && jd.trim().length > 20 && !starting;

  return (
    <aside className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Session Setup</h2>
        <p className={styles.subtitle}>Upload your resume &amp; paste the job description</p>
      </div>

      {/* ── File Upload ── */}
      <div className={styles.section}>
        <span className={styles.label}>1 · Resume (.tex file)</span>
        <div
          className={`${styles.dropZone} ${dragOver ? styles.dragOver : ''} ${uploadState === 'done' ? styles.uploaded : ''}`}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
        >
          <span className={styles.dropIcon}>
            {uploadState === 'uploading' ? '⏳' : uploadState === 'done' ? '✅' : '📄'}
          </span>
          <span className={styles.dropText}>
            {file ? file.name : 'Drop your .tex file here or click to browse'}
          </span>
          <input
            ref={fileInputRef}
            type="file"
            accept=".tex"
            hidden
            onChange={(e) => handleFile(e.target.files[0])}
          />
        </div>
        {uploadMsg && (
          <p className={`${styles.uploadMsg} ${uploadState === 'error' ? styles.msgError : styles.msgOk}`}>
            {uploadMsg}
          </p>
        )}
      </div>

      {/* ── Job Description ── */}
      <div className={styles.section}>
        <label className={styles.label} htmlFor="jd">2 · Job Description</label>
        <textarea
          id="jd"
          className={styles.jdArea}
          placeholder="Paste the full job description — requirements, responsibilities, qualifications…"
          rows={11}
          value={jd}
          onChange={(e) => setJd(e.target.value)}
        />
        <p className={styles.charCount}>{jd.length} chars {jd.length < 20 && '(need more)'}</p>
      </div>

      {/* ── Start Button ── */}
      <div className={styles.startWrap}>
        <button
          className={`${styles.startBtn} ${canStart ? styles.startBtnActive : ''}`}
          disabled={!canStart}
          onClick={handleStart}
        >
          {starting ? (
            <><span className={styles.spinner} /> Starting…</>
          ) : (
            <><span>🚀</span> Start Tailoring Session</>
          )}
        </button>
      </div>

      {/* ── Tips ── */}
      <div className={styles.tips}>
        <div className={styles.tip}>
          <span className={styles.tipIcon}>🎯</span>
          <p>Alex asks <strong>one question at a time</strong> — surgical and specific</p>
        </div>
        <div className={styles.tip}>
          <span className={styles.tipIcon}>✏️</span>
          <p>Changes appear <strong>live</strong> in the LaTeX viewer on the right</p>
        </div>
        <div className={styles.tip}>
          <span className={styles.tipIcon}>📝</span>
          <p>Type <em>"draft a cover letter"</em> anytime to get one</p>
        </div>
      </div>
    </aside>
  );
}
