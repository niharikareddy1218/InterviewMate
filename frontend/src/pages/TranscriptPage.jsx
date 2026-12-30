import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { getApiErrorMessage, interviewApi } from '../services/api'

function readStored(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key))
  } catch {
    return null
  }
}

function TranscriptPage() {
  const { interviewId } = useParams()
  const navigate = useNavigate()
  const storedCandidate = useMemo(
    () => readStored('interviewmate.candidate'),
    [],
  )
  const [transcript, setTranscript] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    const load = async () => {
      try {
        const transcriptResponse = await interviewApi.transcript(interviewId)

        if (!active) return

        setTranscript(transcriptResponse.data)
      } catch (loadError) {
        if (active) {
          setError(getApiErrorMessage(loadError, 'Unable to load your transcript.'))
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    load()
    return () => {
      active = false
    }
  }, [interviewId])

  const candidateName =
    transcript?.candidate_name
    || (
      storedCandidate?.interview_id === interviewId
        ? storedCandidate?.name
        : null
    )

  const targetRole =
    transcript?.target_role
    || (
      storedCandidate?.interview_id === interviewId
        ? storedCandidate?.target_role
        : null
    )

  return (
    <div className="app-shell flow-shell">
      <header className="flow-header">
        <Link className="brand" to="/">
          <span className="brand-mark">✦</span>
          <span>InterviewMate <strong>AI</strong></span>
        </Link>
        <span className="interview-mode">Answer history</span>
      </header>

      <main className="transcript-main">
        {loading ? (
          <section className="setup-loading" aria-live="polite">
            <span className="spinner" />
            <h1>Loading your answers</h1>
            <p>Retrieving your interview transcript from MongoDB...</p>
          </section>
        ) : error ? (
          <section className="transcript-state-card">
            <h1>Unable to load transcript</h1>
            <div className="alert alert-error" role="alert">{error}</div>
            <button
              className="button button-primary"
              type="button"
              onClick={() => navigate(-1)}
            >
              Go back
            </button>
          </section>
        ) : (
          <>
            <section className="transcript-hero">
              <span className="section-kicker">Interview transcript</span>
              <h1>Your answers, in one place.</h1>
              <p>
                Review the questions you received and the answers you submitted.
              </p>
              <div className="transcript-meta">
                {candidateName && <div><span>Candidate</span><strong>{candidateName}</strong></div>}
                {targetRole && <div><span>Target role</span><strong>{targetRole}</strong></div>}
                <div>
                  <span>Answered</span>
                  <strong>
                    {transcript?.answered_questions ?? transcript?.turns?.length ?? 0}
                  </strong>
                </div>
                <div>
                  <span>Skipped</span>
                  <strong>{transcript?.skipped_questions ?? 0}</strong>
                </div>
              </div>
            </section>

            {transcript?.questions?.length ? (
              <section className="transcript-list-page">
                {transcript.questions.map((question, index) => {
                  const turn = transcript.turns.find(
                    (candidateTurn) =>
                      candidateTurn.question_id === question.question_id
                  )
                  return (
                  <article
                    className="transcript-entry"
                    key={question.question_id}
                  >
                    <div className="transcript-entry-number">
                      {String(index + 1).padStart(2, '0')}
                    </div>
                    <div>
                      <span className="transcript-label">
                        {question.is_follow_up
                          ? 'AI follow-up question'
                          : 'Interview question'}
                      </span>
                      <h2>{question.question}</h2>
                      <div className="submitted-answer">
                        <span>Your answer</span>
                        <p>
                          {turn?.answer_text || 'No answer submitted.'}
                        </p>
                      </div>
                    </div>
                  </article>
                  )
                })}

                {transcript.skipped_questions > 0 && (
                  <article className="skipped-entry">
                    <strong>{transcript.skipped_questions} question(s) skipped</strong>
                    <p>Skipped questions are not included as submitted answers.</p>
                  </article>
                )}
              </section>
            ) : (
              <section className="transcript-state-card">
                <h2>No submitted answers found</h2>
                <p>This interview does not contain any saved answer turns.</p>
              </section>
            )}

            <section className="transcript-actions">
              <button
                className="button button-secondary"
                type="button"
                onClick={() => navigate(-1)}
              >
                Back
              </button>
              <button
                className="button button-secondary"
                type="button"
                onClick={() => navigate(`/interview/evaluation/${encodeURIComponent(interviewId)}`)}
              >
                View Evaluation
              </button>
              <button
                className="button button-primary"
                type="button"
                onClick={() => navigate(`/interview/report/${encodeURIComponent(interviewId)}`)}
              >
                View Final Report
              </button>
            </section>
          </>
        )}
      </main>
    </div>
  )
}

export default TranscriptPage
