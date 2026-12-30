import { useEffect, useState } from 'react'
import { Link, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import {
  candidateApi,
  getApiErrorMessage,
  healthApi,
  resumeApi,
} from './services/api'
import InterviewSetupPage from './pages/InterviewSetupPage'
import TextInterviewPage from './pages/TextInterviewPage'
import VideoInterviewPage from './pages/VideoInterviewPage'
import TranscriptPage from './pages/TranscriptPage'
import EvaluationPage from './pages/EvaluationPage'
import ReportPage from './pages/ReportPage'
import './App.css'

function Icon({ name }) {
  const paths = {
    sparkles: (
      <path d="M12 3l1.35 4.65L18 9l-4.65 1.35L12 15l-1.35-4.65L6 9l4.65-1.35L12 3zm7 10l.75 2.25L22 16l-2.25.75L19 19l-.75-2.25L16 16l2.25-.75L19 13zM5 14l.75 2.25L8 17l-2.25.75L5 20l-.75-2.25L2 17l2.25-.75L5 14z" />
    ),
    upload: (
      <>
        <path d="M12 16V4" />
        <path d="M7 9l5-5 5 5" />
        <path d="M20 15v4a2 2 0 01-2 2H6a2 2 0 01-2-2v-4" />
      </>
    ),
    chat: (
      <>
        <path d="M21 15a4 4 0 01-4 4H8l-5 3V7a4 4 0 014-4h10a4 4 0 014 4z" />
        <path d="M8 9h8M8 13h5" />
      </>
    ),
    chart: (
      <>
        <path d="M4 19V5" />
        <path d="M4 19h16" />
        <path d="M8 15l3-4 3 2 5-7" />
      </>
    ),
  }

  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill={name === 'sparkles' ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name]}
    </svg>
  )
}

function Brand() {
  return (
    <Link className="brand" to="/" aria-label="InterviewMate AI home">
      <span className="brand-mark"><Icon name="sparkles" /></span>
      <span>InterviewMate <strong>AI</strong></span>
    </Link>
  )
}

function Header() {
  return (
    <header className="site-header">
      <Brand />
      <nav aria-label="Primary navigation">
        <Link to="/#how-it-works">How it works</Link>
        <Link to="/#features">Features</Link>
      </nav>
      <Link className="button button-small" to="/register">
        Start practicing
      </Link>
    </header>
  )
}

function LandingPage() {
  const [backendStatus, setBackendStatus] = useState('checking')

  useEffect(() => {
    let active = true
    healthApi
      .check()
      .then(() => active && setBackendStatus('online'))
      .catch(() => active && setBackendStatus('offline'))
    return () => {
      active = false
    }
  }, [])

  return (
    <div className="app-shell">
      <Header />
      <main>
        <section className="hero-section">
          <div className="hero-copy">
            <div className="eyebrow">
              <span className="status-dot" />
              AI-powered interview practice
            </div>
            <h1>Interview with confidence.<br /><span>Practice with purpose.</span></h1>
            <p className="hero-description">
              Turn your resume into a personalized interview experience. Practice
              role-specific questions, receive actionable feedback, and improve
              with every answer.
            </p>
            <div className="hero-actions">
              <Link className="button button-primary" to="/register">
                Start your interview
                <span aria-hidden="true">→</span>
              </Link>
              <a className="button button-secondary" href="#how-it-works">
                See how it works
              </a>
            </div>
            <div className="trust-row">
              <span>Resume-aware questions</span>
              <span>Structured feedback</span>
              <span>Text and video modes</span>
            </div>
          </div>

          <div className="hero-preview" aria-label="Interview preview">
            <div className="preview-window">
              <div className="preview-topbar">
                <div className="window-dots"><i /><i /><i /></div>
                <span>InterviewMate AI</span>
                <span className="preview-live">Live</span>
              </div>
              <div className="preview-body">
                <div className="preview-avatar">
                  <div className="avatar-orb"><Icon name="sparkles" /></div>
                  <span>AI Interviewer</span>
                  <small>Ready to begin</small>
                </div>
                <div className="preview-question">
                  <span>Question 1 of 8</span>
                  <p>Tell me about a project that demonstrates your Python skills.</p>
                </div>
                <div className="preview-answer">
                  <span>Your answer</span>
                  <div className="answer-lines"><i /><i /><i /></div>
                </div>
                <div className="preview-progress"><i /></div>
              </div>
            </div>
            <div className="floating-card floating-card-top">
              <span className="mini-icon"><Icon name="chart" /></span>
              <div><strong>Personalized</strong><small>Based on your resume</small></div>
            </div>
            <div className="floating-card floating-card-bottom">
              <span className="mini-icon"><Icon name="chat" /></span>
              <div><strong>Real follow-ups</strong><small>Context-aware conversation</small></div>
            </div>
          </div>
        </section>

        <section className="status-strip" aria-live="polite">
          <span className={`backend-indicator ${backendStatus}`} />
          <span>
            {backendStatus === 'checking' && 'Checking backend connection'}
            {backendStatus === 'online' && 'Backend connected and ready'}
            {backendStatus === 'offline' && 'Backend is unavailable'}
          </span>
        </section>

        <section className="how-section" id="how-it-works">
          <div className="section-heading">
            <span className="section-kicker">Simple by design</span>
            <h2>From resume to real interview practice</h2>
            <p>A focused workflow built around the way candidates actually prepare.</p>
          </div>
          <div className="step-grid">
            <article className="step-card">
              <span className="step-number">01</span>
              <span className="step-icon"><Icon name="upload" /></span>
              <h3>Share your resume</h3>
              <p>Upload a PDF and tell us the role you are preparing for.</p>
            </article>
            <article className="step-card">
              <span className="step-number">02</span>
              <span className="step-icon"><Icon name="chat" /></span>
              <h3>Practice naturally</h3>
              <p>Answer role-specific questions and contextual follow-ups.</p>
            </article>
            <article className="step-card">
              <span className="step-number">03</span>
              <span className="step-icon"><Icon name="chart" /></span>
              <h3>Improve with feedback</h3>
              <p>Review strengths, gaps, and actionable next steps.</p>
            </article>
          </div>
        </section>

        <section className="features-section" id="features">
          <div className="feature-copy">
            <span className="section-kicker">Built for preparation</span>
            <h2>More than generic questions.</h2>
            <p>InterviewMate AI adapts the conversation to your resume and target role.</p>
          </div>
          <div className="feature-list">
            <div><strong>Resume-aware</strong><span>Questions grounded in your experience</span></div>
            <div><strong>Contextual</strong><span>Follow-ups based on your answers</span></div>
            <div><strong>Actionable</strong><span>Clear strengths and improvement areas</span></div>
            <div><strong>Flexible</strong><span>Text-first with video fallback</span></div>
          </div>
        </section>

        <section className="cta-section" id="get-started">
          <span className="section-kicker">Your next interview starts here</span>
          <h2>Ready to practice with confidence?</h2>
          <p>Candidate setup is the next step in the InterviewMate experience.</p>
          <Link className="button button-primary" to="/register">
            Continue to candidate setup
          </Link>
        </section>
      </main>
      <footer>
        <Brand />
        <p>Practice feedback, not a hiring decision.</p>
      </footer>
    </div>
  )
}

function FlowHeader({ step }) {
  return (
    <header className="flow-header">
      <Brand />
      <ol className="flow-steps" aria-label="Interview setup progress">
        <li className={step >= 1 ? 'active' : ''}>Candidate</li>
        <li className={step >= 2 ? 'active' : ''}>Resume</li>
        <li>Interview</li>
      </ol>
    </header>
  )
}

function RegistrationPage() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', targetRole: '' })
  const [errors, setErrors] = useState({})
  const [apiError, setApiError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    const nextErrors = {}
    if (!form.name.trim()) nextErrors.name = 'Enter your name.'
    if (!form.targetRole.trim()) nextErrors.targetRole = 'Enter a target job role.'
    setErrors(nextErrors)
    setApiError('')
    if (Object.keys(nextErrors).length) return

    setLoading(true)
    try {
      const response = await candidateApi.register({
        name: form.name.trim(),
        target_role: form.targetRole.trim(),
      })
      sessionStorage.setItem('interviewmate.candidate', JSON.stringify(response.data))
      navigate('/resume')
    } catch (error) {
      setApiError(getApiErrorMessage(error, 'Unable to create your interview session.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-shell flow-shell">
      <FlowHeader step={1} />
      <main className="flow-main">
        <section className="flow-card">
          <div className="flow-copy">
            <span className="section-kicker">Step 1 of 2</span>
            <h1>Let’s prepare your interview.</h1>
            <p>
              Tell us who you are and what role you want to practice for.
              We’ll use this context to personalize the interview.
            </p>
            <div className="privacy-note">
              <span>Privacy</span>
              Your resume and answers are used for this practice session.
            </div>
          </div>
          <form className="flow-form" onSubmit={handleSubmit} noValidate>
            {apiError && <div className="alert alert-error" role="alert">{apiError}</div>}
            <label>
              Candidate name
              <input
                type="text"
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
                placeholder="Enter your full name"
                autoComplete="name"
                aria-invalid={Boolean(errors.name)}
              />
              {errors.name && <small className="field-error">{errors.name}</small>}
            </label>
            <label>
              Target job role
              <input
                type="text"
                value={form.targetRole}
                onChange={(event) => setForm({ ...form, targetRole: event.target.value })}
                placeholder="e.g. Python Developer"
                autoComplete="organization-title"
                aria-invalid={Boolean(errors.targetRole)}
              />
              {errors.targetRole && <small className="field-error">{errors.targetRole}</small>}
            </label>
            <button className="button button-primary flow-submit" type="submit" disabled={loading}>
              {loading ? <><span className="spinner" />Creating session...</> : <>Continue to resume <span>→</span></>}
            </button>
          </form>
        </section>
      </main>
    </div>
  )
}

function ResumePage() {
  const navigate = useNavigate()
  const stored = sessionStorage.getItem('interviewmate.candidate')
  const candidate = stored ? JSON.parse(stored) : null
  const [file, setFile] = useState(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)

  if (!candidate) return <Navigate to="/register" replace />

  const chooseFile = (selected) => {
    setError('')
    setResult(null)
    if (!selected) return
    if (selected.type !== 'application/pdf' && !selected.name.toLowerCase().endsWith('.pdf')) {
      setError('Please choose a PDF resume.')
      setFile(null)
      return
    }
    setFile(selected)
  }

  const handleUpload = async (event) => {
    event.preventDefault()
    if (!file) {
      setError('Choose a PDF resume before continuing.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const response = await resumeApi.upload(candidate.interview_id, file)
      setResult(response.data)
      sessionStorage.setItem('interviewmate.resume', JSON.stringify(response.data))
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError, 'Unable to upload and analyze your resume.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-shell flow-shell">
      <FlowHeader step={2} />
      <main className="flow-main">
        <section className="flow-card resume-card">
          <div className="flow-copy">
            <span className="section-kicker">Step 2 of 2</span>
            <h1>Upload your resume.</h1>
            <p>
              We’ll extract the experience, skills, and projects that matter for
              your <strong>{candidate.target_role}</strong> interview.
            </p>
            <div className="candidate-summary">
              <span>Candidate</span>
              <strong>{candidate.name}</strong>
              <small>{candidate.target_role}</small>
            </div>
          </div>

          {result ? (
            <div className="upload-success" role="status">
              <span className="success-icon">✓</span>
              <h2>Resume uploaded successfully</h2>
              <p>
                <strong>{result.filename}</strong> was processed and saved.
                The resume contains {result.character_count.toLocaleString()} characters
                across {result.page_count} page{result.page_count === 1 ? '' : 's'}.
              </p>
              <div className="resume-preview">
                <span>Extracted preview</span>
                <p>{result.extracted_text_preview}</p>
              </div>
              <button
                className="button button-primary flow-submit"
                type="button"
                onClick={() => navigate('/interview/setup')}
              >
                Continue to interview setup <span>→</span>
              </button>
            </div>
          ) : (
            <form className="flow-form" onSubmit={handleUpload}>
              {error && <div className="alert alert-error" role="alert">{error}</div>}
              <label
                className={`drop-zone ${dragging ? 'dragging' : ''}`}
                onDragEnter={(event) => { event.preventDefault(); setDragging(true) }}
                onDragOver={(event) => event.preventDefault()}
                        onDragLeave={(event) => { event.preventDefault(); setDragging(false) }}
                onDrop={(event) => {
                  event.preventDefault()
                  setDragging(false)
                  chooseFile(event.dataTransfer.files[0])
                }}
              >
                <input
                  type="file"
                  accept=".pdf,application/pdf"
                  onChange={(event) => chooseFile(event.target.files[0])}
                />
                <span className="upload-icon"><Icon name="upload" /></span>
                <strong>{file ? file.name : 'Drop your PDF resume here'}</strong>
                <span>{file ? 'Click to choose another file' : 'or click to browse'}</span>
                <small>PDF only · Maximum 5 MB</small>
              </label>
              <button className="button button-primary flow-submit" type="submit" disabled={loading}>
                {loading ? <><span className="spinner" />Analyzing resume...</> : 'Upload resume'}
              </button>
            </form>
          )}
        </section>
      </main>
    </div>
  )
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/register" element={<RegistrationPage />} />
      <Route path="/resume" element={<ResumePage />} />
      <Route path="/interview/setup" element={<InterviewSetupPage />} />
      <Route path="/interview/text" element={<TextInterviewPage />} />
      <Route path="/interview/video" element={<VideoInterviewPage />} />
      <Route
        path="/interview/transcript/:interviewId"
        element={<TranscriptPage />}
      />
      <Route
        path="/interview/evaluation/:interviewId"
        element={<EvaluationPage />}
      />
      <Route
        path="/interview/report/:interviewId"
        element={<ReportPage />}
      />
      <Route path="/interview" element={<Navigate to="/interview/setup" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
