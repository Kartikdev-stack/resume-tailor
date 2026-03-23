import { useState, useCallback } from 'react';
import Header from './components/Header';
import SetupPanel from './components/SetupPanel';
import ChatPanel from './components/ChatPanel';
import LatexPanel from './components/LatexPanel';
import styles from './App.module.css';

function App() {
  const [session, setSession] = useState({
    id: null,
    filename: null,
    openingMessage: null,
  });

  const [latex, setLatex] = useState({
    current: '',
    previous: '',
  });

  const handleSessionStart = useCallback(({ sessionId, filename, openingMessage }) => {
    setSession({ id: sessionId, filename, openingMessage });
  }, []);

  const handleLatexUpdate = useCallback((newLatex) => {
    setLatex(prev => ({
      previous: prev.current,
      current: newLatex
    }));
  }, []);

  const sessionActive = !!session.id && !!session.openingMessage;

  return (
    <div className={styles.appContainer}>
      <Header sessionActive={sessionActive} filename={session.filename} />
      
      <main className={styles.layout}>
        <SetupPanel onSessionStart={handleSessionStart} />
        
        <ChatPanel 
          sessionId={session.id} 
          openingMessage={session.openingMessage} 
          onLatexUpdate={handleLatexUpdate}
          sessionActive={sessionActive}
        />
        
        <LatexPanel 
          latexContent={latex.current}
          prevLatexContent={latex.previous}
          filename={session.filename}
        />
      </main>
    </div>
  );
}

export default App;
