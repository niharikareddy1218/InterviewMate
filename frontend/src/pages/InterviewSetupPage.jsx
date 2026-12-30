import { useEffect, useMemo, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import {
  avatarApi,
  getApiErrorMessage,
  interviewApi,
  resumeApi,
} from '../services/api'

function readStored(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key))
  } catch {
    return null
  }
}

function SetupBrand() {
  return (
    <Link className="brand" to="/" aria-label="InterviewMate AI home">
      <span className="brand-mark">✦</span>
      <span>InterviewMate <strong>AI</strong></span>
    </Link>
  )
}

function InterviewSetupPage() {
  const navigate = useNavigate()
  const candidate = useMemo(() => readStored('interviewmate.candidate'), [])
  const resumeUpload = useMemo(() => readStored('interviewmate.resume'), [])
  const [analysis, setAnalysis] = useState(null)
  const [avatar, setAvatar] = useState({
    loading: true,
    available: false,
    message: '',
  })
  const [mode, setMode] = useState('text')
  const [loading, setLoading] = useState(Boolean(candidate?.interview_id))
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    if (!candidate?.interview_id) return undefined

    const load = async () => {
      try {
        const [analysisResponse, avatarResponse] = await Promise.allSettled([
          resumeApi.getAnalysis(candidate.interview_id),
          avatarApi.startSession(candidate.interview_id),
        ])

        if (!active) return

        if (analysisResponse.status === 'fulfilled') {
          setAnalysis(analysisResponse.value.data.analysis)
        } else {
          throw analysisResponse.reason
        }

        if (avatarResponse.status === 'fulfilled') {
          const payload = avatarResponse.value.data
          setAvatar({
            loading: false,
            available: payload.mode === 'video' && payload.status === 'ready',
            message: payload.message || '',
          })
        } else {
          setAvatar({
            loading: false,
            available: false,
            message: 'Video is currently unavailable. Text interview remains available.',
          })
        }
      } catch (loadError) {
        if (active) {
          setError(getApiErrorMessage(loadError, 'Unable to load resume analysis.'))
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    load()
    return () => {
      active = false
    }
  }, [candidate])

  if (!candidate?.interview_id || !resumeUpload?.resume_id) {
    return <Navigate to="/resume" replace />
  }

  const handleStart = async () => {
    setStarting(true)
    setError('')
    try {
      if (mode === 'video' && !avatar.available) {
        setMode('text')
        setError('Video is unavailable. Text interview is ready instead.')
        setStarting(false)
        return
      }

      if (mode === 'video') {
        const avatarResponse = await avatarApi.startSession(candidate.interview_id)
        if (avatarResponse.data.mode !== 'video') {
          setMode('text')
          setError(avatarResponse.data.message || 'Video unavailable. Continue in text mode.')
          setStarting(false)
          return
        }
        sessionStorage.setItem(
          'interviewmate.avatar-session',
          JSON.stringify(avatarResponse.data),
        )
      }

      const response = await interviewApi.start(candidate.interview_id)
      sessionStorage.setItem(
        'interviewmate.interview-start',
        JSON.stringify(response.data),
      )

      if (mode === 'video') {
        navigate('/interview/video')
      } else {
        navigate('/interview/text')
      }
    } catch (startError) {
      setError(getApiErrorMessage(startError, 'Unable to start the interview.'))
    } finally {
      setStarting(false)
    }
  }

  const skills = analysis?.skills || []
  const projects = analysis?.projects || []
  const education = analysis?.education || []

  return (
    <div className="app-shell flow-shell">
      <header className="flow-header">
        <SetupBrand />
        <ol className="flow-steps" aria-label="Interview setup progress">
          <li className="active">Candidate</li>
          <li className="active">Resume</li>
          <li className="active">Interview</li>
        </ol>
      </header>

      <main className="setup-main">
        {loading ? (
          <section className="setup-loading" aria-live="polite">
            <span className="spinner" />
            <h1>Preparing your interview</h1>
            <p>Loading resume analysis and checking interview modes...</p>
          </section>
        ) : (
          <div className="setup-layout">
            <section className="setup-profile">
              <span className="section-kicker">Interview setup</span>
              <h1>Ready for your next step.</h1>
              <p className="setup-introduction">
                Review the resume information used to personalize your interview.
              </p>

              {error && <div className="alert alert-error" role="alert">{error}</div>}

              <div className="profile-card">
                <div>
                  <span>Candidate</span>
                  <strong>{candidate.name}</strong>
                </div>
                <div>
                  <span>Target role</span>
                  <strong>{candidate.target_role}</strong>
                </div>
              </div>

              <div className="analysis-grid">
                <article>
                  <h2>Skills</h2>
                  {skills.length ? (
                    <div className="tag-list">
                      {skills.map((skill) => <span key={skill}>{skill}</span>)}
                    </div>
                  ) : <p>No skills were detected.</p>}
                </article>

                <article>
                  <h2>Projects</h2>
                  {projects.length ? (
                    <ul>
                      {projects.map((project) => (
                        <li key={`${project.name}-${project.description}`}>
                          <strong>{project.name}</strong>
                          {project.description && <span>{project.description}</span>}
                        </li>
                      ))}
                    </ul>
                  ) : <p>No projects were detected.</p>}
                </article>

                <article>
                  <h2>Education</h2>
                  {education.length ? (
                    <ul>
                      {education.map((item) => <li key={item}>{item}</li>)}
                    </ul>
                  ) : <p>No education was detected.</p>}
                </article>
              </div>
            </section>

            <aside className="mode-panel">
              <span className="section-kicker">Choose your experience</span>
              <h2>How would you like to interview?</h2>
              <p>Both modes use the same interview session and saved answers.</p>

              <button
                className={`mode-card ${mode === 'text' ? 'selected' : ''}`}
                type="button"
                onClick={() => setMode('text')}
              >
                <span className="mode-icon">Aa</span>
                <span>
                  <strong>Text Interview</strong>
                  <small>Chat-style practice, always available</small>
                </span>
                <i aria-hidden="true" />
              </button>

              <button
                className={`mode-card ${mode === 'video' ? 'selected' : ''}`}
                type="button"
                disabled={!avatar.available}
                onClick={() => setMode('video')}
              >
                <span className="mode-icon">●</span>
                <span>
                  <strong>Video Interview</strong>
                  <small>
                    {avatar.loading
                      ? 'Checking availability...'
                      : avatar.available
                        ? 'Beyond Presence avatar available'
                        : 'Unavailable — text mode remains available'}
                  </small>
                </span>
                <i aria-hidden="true" />
              </button>

              {!avatar.available && (
                <div className="fallback-note">
                  <strong>Text interview is ready</strong>
                  <span>{avatar.message || 'Video mode is unavailable right now.'}</span>
                </div>
              )}

              <button
                className="button button-primary start-button"
                type="button"
                disabled={starting}
                onClick={handleStart}
              >
                {starting ? <><span className="spinner" />Starting interview...</> : 'Start interview'}
              </button>
            </aside>
          </div>
        )}
      </main>
    </div>
  )
}

export default InterviewSetupPage
