import { useState, useEffect, useRef } from 'react';
import styles from './LatexPanel.module.css';

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export default function LatexPanel({ latexContent, prevLatexContent, filename }) {
  const [copied, setCopied] = useState(false);
  const codeRef = useRef(null);

  // Render Diff
  useEffect(() => {
    if (!codeRef.current) return;

    if (!prevLatexContent) {
      codeRef.current.innerHTML = escapeHtml(latexContent || '');
      return;
    }

    const oldLines = prevLatexContent.split('\n');
    const newLines = latexContent.split('\n');
    const result = [];

    const maxLen = Math.max(oldLines.length, newLines.length);
    for (let i = 0; i < maxLen; i++) {
      if (i >= newLines.length) continue;
      const line = escapeHtml(newLines[i] || '');
      
      if (i >= oldLines.length || newLines[i] !== oldLines[i]) {
        result.push(`<span class="${styles.lineAdded}">${line}</span>`);
      } else {
        result.push(line);
      }
    }

    codeRef.current.innerHTML = result.join('\n');

    // Scroll to diff
    const firstDiff = codeRef.current.querySelector(`.${styles.lineAdded}`);
    if (firstDiff) {
      firstDiff.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    // Clear highlight after 4s
    const timer = setTimeout(() => {
      if (codeRef.current) {
        codeRef.current.innerHTML = escapeHtml(latexContent);
      }
    }, 4000);

    return () => clearTimeout(timer);
  }, [latexContent, prevLatexContent]);

  const handleCopy = () => {
    if (!latexContent) return;
    navigator.clipboard.writeText(latexContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = () => {
    if (!latexContent || !filename) return;
    const blob = new Blob([latexContent], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `tailored_${filename}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <aside className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Live Resume · LaTeX</h2>
        <div className={styles.actions}>
          <button 
            className={styles.iconBtn} 
            title={copied ? "Copied!" : "Copy LaTeX"} 
            onClick={handleCopy}
            disabled={!latexContent}
          >
            {copied ? (
              <svg viewBox="0 0 24 24" fill="none" stroke="var(--accent)" strokeWidth="2"><polyline points="20 6 9 17 4 12"/></svg>
            ) : (
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>
            )}
          </button>
          <button 
            className={styles.iconBtn} 
            title="Download .tex" 
            onClick={handleDownload}
            disabled={!latexContent}
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          </button>
        </div>
      </div>

      {!latexContent ? (
        <div className={styles.empty}>
          <div className={styles.emptyIcon}>📝</div>
          <p>Your LaTeX will appear here after uploading.</p>
          <p className={styles.emptySub}>Edits made by Alex will be highlighted in real-time.</p>
        </div>
      ) : (
        <pre className={styles.content}>
          <code ref={codeRef} />
        </pre>
      )}
    </aside>
  );
}
