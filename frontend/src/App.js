import React, { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE_URL = (process.env.REACT_APP_BACKEND_URL || "https://ai-interview-app-1-nxas.onrender.com").replace(/\/$/, "");
const AUTH_TOKEN_KEY = "intervue_auth_token";
const AUTH_USER_KEY = "intervue_auth_user";
const ACTIVE_SESSION_KEY = "intervue_active_session";
const QUESTION_VOICE_KEY = "intervue_question_voice";

const initialForm = {
  candidateName: "",
  targetRole: "Software Engineer",
  difficulty: "intermediate",
  resumeText: "",
  resumeFile: null,
};

function getErrorMessage(error) {
  if (typeof error === "string") return error;
  if (error?.detail) return error.detail;
  return error?.message || "Something went wrong. Please make sure the backend is running.";
}

function cleanTranscript(value) {
  return value.replace(/\s+/g, " ").trim();
}

function getSpeechRecognition() {
  if (typeof window === "undefined") return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition;
}

function getActivePrompt(latestAssistantText, currentQuestion) {
  const followUpMatch = latestAssistantText.match(/Follow-up:\s*([\s\S]+)$/i);
  if (followUpMatch?.[1]) return followUpMatch[1].trim();

  const questionMatch = latestAssistantText.match(/Question\s+\d+:\s*([\s\S]+)$/i);
  if (questionMatch?.[1]) return questionMatch[1].trim();

  return currentQuestion?.prompt || latestAssistantText;
}

function getStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(AUTH_USER_KEY) || "null");
  } catch {
    return null;
  }
}

function getStoredQuestionVoice() {
  return localStorage.getItem(QUESTION_VOICE_KEY) !== "off";
}

function canUseSpeechSynthesis() {
  return typeof window !== "undefined" && Boolean(window.speechSynthesis && window.SpeechSynthesisUtterance);
}

function getPreferredVoice() {
  if (!canUseSpeechSynthesis()) return null;
  const voices = window.speechSynthesis.getVoices();
  return (
    voices.find((voice) => voice.lang === "en-IN") ||
    voices.find((voice) => voice.lang?.startsWith("en-")) ||
    voices[0] ||
    null
  );
}

function storeAuth(data) {
  localStorage.setItem(AUTH_TOKEN_KEY, data.token);
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(data.user));
}

function clearStoredAuth() {
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem(AUTH_USER_KEY);
  localStorage.removeItem(ACTIVE_SESSION_KEY);
}

async function request(path, options = {}) {
  const isFormData = options?.body instanceof FormData;
  const headers = { ...(options?.headers || {}) };
  if (!isFormData && !headers["Content-Type"]) headers["Content-Type"] = "application/json";

  const token = localStorage.getItem(AUTH_TOKEN_KEY);
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(getErrorMessage(data));
  return data;
}

function AssistantIcon() {
  return <span className="avatar avatar-ai">AI</span>;
}

function InterviewerStage({
  activePrompt,
  autoSpeakQuestions,
  currentQuestion,
  isListening,
  isSpeaking,
  questionVoiceEnabled,
  onEnableVoice,
  onRepeat,
  onToggleAutoSpeak,
  speechSynthesisSupported,
}) {
  return (
    <div className="interviewer-stage">
      <section className={`interviewer-panel ${isSpeaking ? "speaking" : ""}`}>
        <div className="ai-face" aria-hidden="true">
          <div className="face-halo" />
          <div className="face-screen">
            <span className="eye left" />
            <span className="eye right" />
            <span className="mouth" />
          </div>
          <div className="neck" />
        </div>
        <div className="interviewer-copy">
          <p className="card-label">AI interviewer</p>
          <h2>Maya</h2>
          <p>{isSpeaking ? "Question voice me puchh rahi hai" : isListening ? "Aapka answer sun rahi hai" : questionVoiceEnabled ? "Question voice ready hai" : "Enable voice dabaiye"}</p>
          <div className={`voice-bars ${isSpeaking || isListening ? "active" : ""}`} aria-hidden="true">
            <span /><span /><span /><span />
          </div>
        </div>
      </section>
      <aside className="question-panel">
        <div>
          <p className="card-label">{currentQuestion ? `Round ${currentQuestion.number}` : "Current prompt"}</p>
          <h2>{currentQuestion?.topic || "Interview question"}</h2>
        </div>
        <p>{activePrompt || "Start the interview to receive your first question."}</p>
        <div className="question-actions">
          <button className={`repeat-button voice-enable-button ${questionVoiceEnabled ? "active" : ""}`} type="button" onClick={onEnableVoice} disabled={!speechSynthesisSupported}>
            {questionVoiceEnabled ? "Voice enabled" : "Enable voice"}
          </button>
          <button className="repeat-button" type="button" onClick={onRepeat} disabled={!speechSynthesisSupported || !activePrompt}>
            Ask in voice again
          </button>
          <button className={`repeat-button auto-voice-button ${autoSpeakQuestions ? "active" : ""}`} type="button" onClick={onToggleAutoSpeak} disabled={!speechSynthesisSupported}>
            {autoSpeakQuestions ? "Auto voice on" : "Auto voice off"}
          </button>
        </div>
      </aside>
    </div>
  );
}

function ScoreRing({ score }) {
  const numericScore = Number(score || 0);
  return (
    <div className="score-ring" style={{ "--score": `${numericScore * 10}%` }}>
      <div><strong>{numericScore}</strong><span>/10</span></div>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(getStoredUser);
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({ email: "", password: "" });
  const [form, setForm] = useState(initialForm);
  const [sessionId, setSessionId] = useState("");
  const [messages, setMessages] = useState([]);
  const [answer, setAnswer] = useState("");
  const [progress, setProgress] = useState({ completed: 0, total: 6, current: 1 });
  const [currentQuestion, setCurrentQuestion] = useState(null);
  const [awaitingFollowUp, setAwaitingFollowUp] = useState(false);
  const [report, setReport] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [autoSpeakQuestions, setAutoSpeakQuestions] = useState(getStoredQuestionVoice);
  const [questionVoiceEnabled, setQuestionVoiceEnabled] = useState(false);
  const [error, setError] = useState("");
  const transcriptRef = useRef(null);
  const recognitionRef = useRef(null);
  const autoSpeakQuestionsRef = useRef(getStoredQuestionVoice());
  const speechWakeRef = useRef(null);
  const speechUtteranceRef = useRef(null);
  const speechTimerRef = useRef(null);
  const speechKeepAliveRef = useRef(null);

  useEffect(() => {
    const token = localStorage.getItem(AUTH_TOKEN_KEY);
    const storedUser = getStoredUser();
    if (!token || !storedUser) return;

    request("/api/auth/me")
      .then((data) => setUser(data.user))
      .catch(() => handleLogout());
  }, []);

  useEffect(() => {
    if (!user || sessionId) return;
    const savedSession = localStorage.getItem(ACTIVE_SESSION_KEY);
    if (!savedSession) return;

    request(`/api/interview/session/${savedSession}`)
      .then((data) => {
        setSessionId(data.session_id);
        setMessages([{ id: "restored", role: "assistant", text: data.assistant_message }]);
        syncInterview(data);
      })
      .catch(() => localStorage.removeItem(ACTIVE_SESSION_KEY));
  }, [user, sessionId]);

  useEffect(() => {
    const transcript = transcriptRef.current;
    if (transcript) transcript.scrollTop = transcript.scrollHeight;
  }, [messages, report, isLoading]);

  useEffect(() => {
    return () => {
      stopListening();
      stopSpeaking();
    };
  }, []);

  function syncInterview(data) {
    setProgress(data.progress);
    setCurrentQuestion(data.current_question);
    setAwaitingFollowUp(data.awaiting_follow_up);
    if (data.report) setReport(data.report);
  }

  function stopListening() {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    if (!recognition) {
      setIsListening(false);
      return;
    }
    try {
      recognition.stop();
    } catch {
      // Browser speech APIs can throw when a session is already stopped.
    }
    setIsListening(false);
  }

  function stopSpeaking() {
    if (speechTimerRef.current) {
      window.clearTimeout(speechTimerRef.current);
      speechTimerRef.current = null;
    }
    if (speechKeepAliveRef.current) {
      window.clearInterval(speechKeepAliveRef.current);
      speechKeepAliveRef.current = null;
    }
    speechUtteranceRef.current = null;
    if (canUseSpeechSynthesis()) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  }

  function speakText(text, { interrupt = true } = {}) {
    const spokenText = cleanTranscript(text || "");
    if (!canUseSpeechSynthesis() || !spokenText) {
      if (!canUseSpeechSynthesis()) {
        setError("Question voice is not supported in this browser. Please use Chrome or Edge.");
      }
      return false;
    }

    if (interrupt) stopSpeaking();

    const speakNow = () => {
      try {
        window.speechSynthesis.resume();
        const utterance = new window.SpeechSynthesisUtterance(spokenText);
        const preferredVoice = getPreferredVoice();
        if (preferredVoice) {
          utterance.voice = preferredVoice;
          utterance.lang = preferredVoice.lang || "en-US";
        } else {
          utterance.lang = "en-US";
        }
        utterance.rate = 0.9;
        utterance.pitch = 1;
        utterance.volume = 1;
        speechWakeRef.current = utterance;
        speechUtteranceRef.current = utterance;
        utterance.onstart = () => {
          setError("");
          setIsSpeaking(true);
        };
        utterance.onend = () => {
          if (speechUtteranceRef.current === utterance) {
            speechUtteranceRef.current = null;
            setIsSpeaking(false);
          }
          if (speechKeepAliveRef.current) {
            window.clearInterval(speechKeepAliveRef.current);
            speechKeepAliveRef.current = null;
          }
        };
        utterance.onerror = () => {
          if (speechUtteranceRef.current === utterance) {
            speechUtteranceRef.current = null;
            setIsSpeaking(false);
          }
          if (speechKeepAliveRef.current) {
            window.clearInterval(speechKeepAliveRef.current);
            speechKeepAliveRef.current = null;
          }
          setError("Voice blocked ho gayi. Browser volume check karke Enable voice ya Ask in voice again dabaiye.");
        };
        setIsSpeaking(true);
        window.speechSynthesis.speak(utterance);
        speechKeepAliveRef.current = window.setInterval(() => {
          window.speechSynthesis.resume();
        }, 750);
        return true;
      } catch {
        setIsSpeaking(false);
        setError("Voice start nahi ho payi. Chrome ya Edge me app kholkar dobara try kijiye.");
        return false;
      }
    };

    if (window.speechSynthesis.getVoices().length) {
      return speakNow();
    }

    window.speechSynthesis.onvoiceschanged = () => {
      if (!speechUtteranceRef.current) speakNow();
    };
    speechTimerRef.current = window.setTimeout(speakNow, 300);
    return true;
  }

  function enableQuestionVoice() {
    localStorage.setItem(QUESTION_VOICE_KEY, "on");
    autoSpeakQuestionsRef.current = true;
    setAutoSpeakQuestions(true);
    const spoke = speakText("Voice enabled. Maya will ask your interview questions out loud.");
    if (spoke) setQuestionVoiceEnabled(true);
    return spoke;
  }

  function speakPrompt(prompt = activePrompt) {
    return speakText(prompt);
  }

  function speakFromAssistantMessage(assistantMessage, question) {
    if (!autoSpeakQuestionsRef.current) return;
    const prompt = getActivePrompt(assistantMessage, question);
    speechTimerRef.current = window.setTimeout(() => speakPrompt(prompt), 220);
  }

  function toggleAutoSpeakQuestions() {
    setAutoSpeakQuestions((enabled) => {
      const nextEnabled = !enabled;
      autoSpeakQuestionsRef.current = nextEnabled;
      localStorage.setItem(QUESTION_VOICE_KEY, nextEnabled ? "on" : "off");
      if (!nextEnabled) stopSpeaking();
      if (nextEnabled && activePrompt) {
        setQuestionVoiceEnabled(true);
        speakPrompt(activePrompt);
      }
      return nextEnabled;
    });
  }

  function toggleListening() {
    const SpeechRecognition = getSpeechRecognition();
    if (!SpeechRecognition) {
      setError("Voice input is not supported in this browser. Please use Chrome/Edge or type your answer.");
      return;
    }

    if (isListening) {
      stopListening();
      return;
    }

    stopSpeaking();
    setError("");
    let finalTranscript = answer.trim();
    const recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onstart = () => setIsListening(true);
    recognition.onend = () => {
      recognitionRef.current = null;
      setIsListening(false);
    };
    recognition.onerror = (event) => {
      recognitionRef.current = null;
      setIsListening(false);
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setError("Microphone permission was blocked. Allow microphone access or type your answer.");
      } else if (event.error !== "aborted") {
        setError("Voice input stopped. You can continue by typing your answer.");
      }
    };
    recognition.onresult = (event) => {
      let interimTranscript = "";
      for (let index = event.resultIndex; index < event.results.length; index += 1) {
        const transcript = event.results[index][0].transcript;
        if (event.results[index].isFinal) {
          finalTranscript = cleanTranscript(`${finalTranscript} ${transcript}`);
        } else {
          interimTranscript += ` ${transcript}`;
        }
      }
      const nextAnswer = cleanTranscript(`${finalTranscript} ${interimTranscript}`);
      if (nextAnswer) setAnswer(nextAnswer);
    };

    try {
      recognitionRef.current = recognition;
      recognition.start();
    } catch {
      recognitionRef.current = null;
      setIsListening(false);
      setError("Could not start voice input. Please try again or type your answer.");
    }
  }

  async function handleAuth(event) {
    event.preventDefault();
    setError("");
    setIsLoading(true);
    try {
      const data = await request(`/api/auth/${authMode}`, {
        method: "POST",
        body: JSON.stringify(authForm),
      });
      storeAuth(data);
      setUser(data.user);
      setForm((existing) => ({
        ...existing,
        candidateName: existing.candidateName || data.user.email.split("@")[0],
      }));
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsLoading(false);
    }
  }

  function handleLogout() {
    stopListening();
    stopSpeaking();
    clearStoredAuth();
    setUser(null);
    setSessionId("");
    setMessages([]);
    setAnswer("");
    setReport(null);
    setError("");
  }

  async function handleStart(event) {
    event.preventDefault();
    enableQuestionVoice();
    setError("");
    setIsLoading(true);
    try {
      const payload = new FormData();
      payload.append("candidate_name", form.candidateName || user.email.split("@")[0]);
      payload.append("target_role", form.targetRole);
      payload.append("difficulty", form.difficulty);
      if (form.resumeText.trim()) payload.append("resume_text", form.resumeText.trim());
      if (form.resumeFile) payload.append("resume_file", form.resumeFile);

      const data = await request("/api/interview/start", {
        method: "POST",
        body: payload,
      });
      localStorage.setItem(ACTIVE_SESSION_KEY, data.session_id);
      setSessionId(data.session_id);
      setMessages([{ id: "opening", role: "assistant", text: data.assistant_message }]);
      syncInterview(data);
      speakFromAssistantMessage(data.assistant_message, data.current_question);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsLoading(false);
    }
  }

  async function handleAnswer(event) {
    event.preventDefault();
    const submittedAnswer = answer.trim();
    if (!submittedAnswer || isLoading || report) return;

    localStorage.setItem(QUESTION_VOICE_KEY, "on");
    autoSpeakQuestionsRef.current = true;
    setAutoSpeakQuestions(true);
    setQuestionVoiceEnabled(true);
    stopListening();
    setError("");
    setAnswer("");
    setMessages((existing) => [
      ...existing,
      { id: `user-${Date.now()}`, role: "user", text: submittedAnswer },
    ]);
    setIsLoading(true);
    try {
      const data = await request("/api/interview/message", {
        method: "POST",
        body: JSON.stringify({ session_id: sessionId, answer: submittedAnswer }),
      });
      setMessages((existing) => [
        ...existing,
        { id: `assistant-${Date.now()}`, role: "assistant", text: data.assistant_message },
      ]);
      syncInterview(data);
      speakFromAssistantMessage(data.assistant_message, data.current_question);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setAnswer(submittedAnswer);
    } finally {
      setIsLoading(false);
    }
  }

  async function downloadReport() {
    if (!sessionId) return;
    setError("");
    setIsDownloading(true);
    try {
      const token = localStorage.getItem(AUTH_TOKEN_KEY);
      const response = await fetch(`${API_BASE_URL}/api/interview/report/${sessionId}/download`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(getErrorMessage(data));
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") || "";
      const match = disposition.match(/filename="?([^"]+)"?/);
      const filename = match?.[1] || "interview-report.html";
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsDownloading(false);
    }
  }

  function resetInterview() {
    stopListening();
    stopSpeaking();
    localStorage.removeItem(ACTIVE_SESSION_KEY);
    setSessionId("");
    setMessages([]);
    setAnswer("");
    setProgress({ completed: 0, total: 6, current: 1 });
    setCurrentQuestion(null);
    setAwaitingFollowUp(false);
    setReport(null);
    setError("");
  }

  const percentComplete = progress.total ? Math.round((progress.completed / progress.total) * 100) : 0;
  const latestAssistantText = [...messages].reverse().find((message) => message.role === "assistant")?.text || "";
  const activePrompt = getActivePrompt(latestAssistantText, currentQuestion);
  const speechRecognitionSupported = Boolean(getSpeechRecognition());
  const speechSynthesisSupported = canUseSpeechSynthesis();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <a className="brand" href="/" onClick={(event) => event.preventDefault()}>
            <span className="brand-mark">&lt;/&gt;</span><span>Intervue</span>
          </a>
          <p className="eyebrow">AI technical practice</p>
        </div>
        <div className="sidebar-copy"><span className="live-dot" /><p>Practice like the real thing. Think aloud. Improve with every answer.</p></div>
        {user && (
          <div className="user-panel">
            <p className="card-label">Signed in</p>
            <strong>{user.email}</strong>
            <button className="sidebar-logout" type="button" onClick={handleLogout}>Log out</button>
          </div>
        )}
        {sessionId && (
          <div className="round-card">
            <p className="card-label">Interview progress</p>
            <strong>{report ? "Complete" : `Round ${progress.current} of ${progress.total}`}</strong>
            <div className="progress-track" aria-label={`${percentComplete}% complete`}><span style={{ width: `${percentComplete}%` }} /></div>
            <p>{report ? "Your feedback is ready." : `${progress.completed} answers evaluated`}</p>
          </div>
        )}
        <p className="sidebar-footer">Built for thoughtful interview prep.</p>
      </aside>

      <main className="main-content">
        {!user ? (
          <section className="welcome-layout">
            <div className="welcome-copy">
              <p className="eyebrow orange">Secure practice room</p>
              <h1>Sign in before starting your AI interview.</h1>
              <p className="lead">Your report card is tied to your email, sent automatically after the interview, and available for download.</p>
              <div className="feature-list"><span>Login required</span><span>Email report card</span><span>One active interview</span></div>
            </div>
            <form className="setup-card auth-card" onSubmit={handleAuth}>
              <div className="setup-heading"><span className="number-chip">01</span><div><p className="card-label">Account</p><h2>{authMode === "login" ? "Welcome back" : "Create account"}</h2></div></div>
              <div className="auth-tabs">
                <button className={authMode === "login" ? "active" : ""} type="button" onClick={() => setAuthMode("login")}>Login</button>
                <button className={authMode === "signup" ? "active" : ""} type="button" onClick={() => setAuthMode("signup")}>Sign up</button>
              </div>
              <label>Email<input type="email" value={authForm.email} onChange={(event) => setAuthForm({ ...authForm, email: event.target.value })} placeholder="you@example.com" maxLength="120" required /></label>
              <label>Password<input type="password" value={authForm.password} onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })} placeholder="Minimum 6 characters" minLength="6" maxLength="128" required /></label>
              {error && <p className="error-message">{error}</p>}
              <button className="primary-button" type="submit" disabled={isLoading}>{isLoading ? "Please wait..." : authMode === "login" ? "Login" : "Create account"}<span aria-hidden="true">&#8594;</span></button>
              <p className="form-note">Use the same email where you want the report card.</p>
            </form>
          </section>
        ) : !sessionId ? (
          <section className="welcome-layout">
            <div className="welcome-copy">
              <p className="eyebrow orange">Your private practice room</p>
              <h1>Turn interview nerves into clear technical answers.</h1>
              <p className="lead">A focused six-round mock interview for software engineers. Gemini creates level-matched questions from your resume when your API key is configured.</p>
              <div className="feature-list"><span>AI-generated rounds</span><span>Resume-personalized</span><span>Downloadable report</span></div>
            </div>
            <form className="setup-card" onSubmit={handleStart}>
              <div className="setup-heading"><span className="number-chip">02</span><div><p className="card-label">Set the stage</p><h2>Meet your interviewer</h2></div></div>
              <label>Your name<input value={form.candidateName} onChange={(event) => setForm({ ...form, candidateName: event.target.value })} placeholder={user.email.split("@")[0]} maxLength="60" /></label>
              <label>Target role<input value={form.targetRole} onChange={(event) => setForm({ ...form, targetRole: event.target.value })} placeholder="Software Engineer" maxLength="80" /></label>
              <label>Starting level<select value={form.difficulty} onChange={(event) => setForm({ ...form, difficulty: event.target.value })}><option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option></select></label>
              <label>Resume file<input className="file-input" type="file" accept=".pdf,.doc,.docx,.txt" onChange={(event) => setForm({ ...form, resumeFile: event.target.files?.[0] || null })} /></label>
              <label>Or paste resume text<textarea className="resume-textarea" value={form.resumeText} onChange={(event) => setForm({ ...form, resumeText: event.target.value })} placeholder="Paste your skills, projects, experience, and education..." rows="4" maxLength="12000" /></label>
              <div className="voice-setup">
                <button className={`voice-setup-button ${questionVoiceEnabled ? "active" : ""}`} type="button" onClick={enableQuestionVoice} disabled={!speechSynthesisSupported}>
                  {questionVoiceEnabled ? "Voice enabled" : "Enable question voice"}
                </button>
                <p>{speechSynthesisSupported ? "Click once and listen for the test line." : "Question voice is not supported in this browser."}</p>
              </div>
              {error && <p className="error-message">{error}</p>}
              <button className="primary-button" type="submit" disabled={isLoading}>{isLoading ? "Starting interview..." : "Start mock interview"}<span aria-hidden="true">&#8594;</span></button>
              <p className="form-note">A second tab cannot start another interview until this one is complete.</p>
            </form>
          </section>
        ) : (
          <section className="interview-layout">
            <header className="interview-header">
              <div><p className="eyebrow orange">{report ? "Interview complete" : "Live technical interview"}</p><h1>{report ? "Your feedback report" : currentQuestion?.topic || "Technical round"}</h1></div>
              {!report && <span className="status-pill"><i /> In session</span>}
              {report && <button className="text-button" type="button" onClick={resetInterview}>New interview</button>}
            </header>
            {!report && (
              <InterviewerStage
                activePrompt={activePrompt}
                autoSpeakQuestions={autoSpeakQuestions}
                currentQuestion={currentQuestion}
                isListening={isListening}
                isSpeaking={isSpeaking}
                questionVoiceEnabled={questionVoiceEnabled}
                onEnableVoice={enableQuestionVoice}
                onRepeat={() => {
                  setQuestionVoiceEnabled(true);
                  speakPrompt(activePrompt);
                }}
                onToggleAutoSpeak={toggleAutoSpeakQuestions}
                speechSynthesisSupported={speechSynthesisSupported}
              />
            )}
            <div className="transcript" ref={transcriptRef} aria-live="polite">
              {messages.map((message) => (
                <article className={`message ${message.role}`} key={message.id}>
                  {message.role === "assistant" ? <AssistantIcon /> : <span className="avatar avatar-user">You</span>}
                  <div className="message-body"><span className="message-role">{message.role === "assistant" ? "Maya, AI interviewer" : "Your answer"}</span>{message.text.split("\n").map((line, index) => <p key={`${message.id}-${index}`}>{line || " "}</p>)}</div>
                </article>
              ))}
              {isLoading && <article className="message assistant typing"><AssistantIcon /><div className="message-body"><span className="message-role">Maya is evaluating</span><p><i /><i /><i /></p></div></article>}
              {report && <Report report={report} onDownload={downloadReport} isDownloading={isDownloading} />}
            </div>
            {!report && (
              <form className="composer" onSubmit={handleAnswer}>
                {awaitingFollowUp && <p className="followup-note">Follow-up question: add the missing technical detail before moving on.</p>}
                {error && <p className="error-message">{error}</p>}
                <div className="input-wrap"><textarea value={answer} onChange={(event) => setAnswer(event.target.value)} placeholder="Write your answer here. Explain your reasoning and trade-offs..." rows="3" maxLength="6000" disabled={isLoading} /><button className="send-button" type="submit" disabled={isLoading || !answer.trim()} aria-label="Send answer">&#8593;</button></div>
                <div className="composer-actions">
                  <button className={`voice-button ${isListening ? "active" : ""}`} type="button" onClick={toggleListening} disabled={isLoading || !speechRecognitionSupported} aria-pressed={isListening}>{isListening ? "Stop voice" : "Speak answer"}</button>
                  <p className="composer-tip">Tip: strong answers explain the why, not just the what.</p>
                </div>
              </form>
            )}
            {report && error && <p className="error-message">{error}</p>}
          </section>
        )}
      </main>
    </div>
  );
}

function Report({ report, onDownload, isDownloading }) {
  return (
    <section className="report-card">
      <div className="report-topline"><div><p className="card-label">Final score</p><h2>{report.summary}</h2></div><ScoreRing score={report.final_score} /></div>
      <div className="report-actions">
        <p className={report.email_sent ? "email-status sent" : "email-status"}>{report.email_status || "Report email status unavailable."}</p>
        <button className="download-button" type="button" onClick={onDownload} disabled={isDownloading}>{isDownloading ? "Preparing..." : "Download report card"}</button>
      </div>
      <div className="report-grid">
        <div><h3>What went well</h3><ul className="feedback-list positive">{report.strengths.map((item) => <li key={item}>{item}</li>)}</ul></div>
        <div><h3>Where to focus</h3><ul className="feedback-list improve">{report.improvements.map((item) => <li key={item}>{item}</li>)}</ul></div>
      </div>
      <div className="recommendation"><strong>Practice plan:</strong> {report.recommendation}</div>
      <div className="breakdown"><h3>Round breakdown</h3>{report.questions.map((question, index) => <div className="breakdown-row" key={`${question.topic}-${index}`}><span>{String(index + 1).padStart(2, "0")}</span><div><strong>{question.topic}</strong><p>{question.coaching_tip}</p></div><b>{question.score}<small>/4</small></b></div>)}</div>
    </section>
  );
}
