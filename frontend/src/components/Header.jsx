import styles from './Header.module.css';

export default function Header({ sessionActive, filename }) {
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <div className={styles.logo}>
          <span className={styles.logoIcon}>⚡</span>
          <span>
            Resume<span className={styles.logoAccent}>Tailor</span>
          </span>
        </div>

        <div className={styles.center}>
          {sessionActive && (
            <div className={styles.sessionChip}>
              <span className={styles.dot} />
              Session active · {filename}
            </div>
          )}
        </div>

        <div className={styles.badge}>
          <span className={styles.pulseDot} />
          Alex · ATS Expert Agent
        </div>
      </div>
    </header>
  );
}
