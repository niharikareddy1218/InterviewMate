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

const categoryLabels = {
  technical_knowledge: 'Technical Knowledge',
  problem_solving: 'Problem Solving',
  communication: 'Communication',
  answer_relevance: 'Role Relevance',
  overall_performance: 'Overall Performance',
}

function ReportPage() {
  const { interviewId } = useParams()
  const navigate = useNavigate()
  const storedCandidate = useMemo(
    () => readStored('interviewmate.candidate'),
    [],
  )
  const [report, setReport] = useState(null)
  const [transcript, setTranscript] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    const load = async () => {
      try {
        const [reportResponse, transcriptResponse] = await Promise.allSettled([
          interviewApi.report(interviewId),
          interviewApi.transcript(interviewId),
        ])

        if (!active) return

        if (reportResponse.status === 'rejected') {
          const code = reportResponse.reason.response?.data?.error?.code
          if (code !== 'EVALUATION_NOT_FOUND') {
            throw reportResponse.reason
          }

          await interviewApi.generateEvaluation(interviewId)
          const generatedReport = await interviewApi.report(interviewId)
          setReport(generatedReport.data)
        } else {
          setReport(reportResponse.value.data)
        }

        if (transcriptResponse.status === 'fulfilled') {
          setTranscript(transcriptResponse.value.data)
        }
      } catch (loadError) {
        if (active) {
          setError(getApiErrorMessage(loadError, 'Unable to load the report.'))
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

  const categoryEntries = report?.category_scores
    ? Object.entries(report.category_scores)
    : []

  const downloadPdf = () => {
    window.print()
  }

  return (
    <div className="app-shell flow-shell report-shell" id="interview-report">
      <header className="flow-header no-print">
        <Link className="brand" to="/">
          <span className="brand-mark">✦</span>
          <span>InterviewMate <strong>AI</strong></span>
        </Link>
        <span className="interview-mode">Final report</span>
      </header>

      <main className="report-main">
        {loading ? (
          <section className="setup-loading" aria-live="polite">
            <span className="spinner" />
            <h1>Loading final report</h1>
            <p>Retrieving your saved evaluation and interview data...</p>
          </section>
        ) : error ? (
          <section className="transcript-state-card no-print">
            <h1>Report unavailable</h1>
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
            <section className="report-hero">
              <div>
                <span className="section-kicker">AI interview report</span>
                <h1>{candidateName || 'Candidate'} interview report</h1>
                {targetRole && <p>{targetRole}</p>}
              </div>
              <div className="report-score">
                <span>Overall score</span>
                <strong>{report.final_score.toFixed(0)}%</strong>
              </div>
            </section>

            <section className="report-summary-grid">
              <article>
                <span>Questions asked</span>
                <strong>{report.total_questions}</strong>
              </article>
              <article>
                <span>Answered</span>
                <strong>{report.answered_questions}</strong>
              </article>
              <article>
                <span>Skipped</span>
                <strong>{report.skipped_questions}</strong>
              </article>
            </section>

            <section className="report-disclaimer">
              <strong>AI-generated practice feedback</strong>
              <p>
                Scores and feedback are generated from this interview's transcript.
                They are practice guidance, not verified facts or hiring decisions.
              </p>
            </section>

            <section className="report-section">
              <div className="report-section-heading">
                <span className="section-kicker">Performance</span>
                <h2>Category scores</h2>
              </div>
              <div className="report-category-grid">
                {categoryEntries.map(([name, value]) => (
                  <article key={name}>
                    <div>
                      <span>{categoryLabels[name] || name.replaceAll('_', ' ')}</span>
                      <strong>{value}%</strong>
                    </div>
                    <div className="score-track">
                      <i style={{ width: `${value}%` }} />
                    </div>
                  </article>
                ))}
              </div>
            </section>

            <section className="report-section report-two-column">
              <article>
                <span className="section-kicker">What went well</span>
                <h2>Strengths</h2>
                {report.strengths?.length ? (
                  <ul>
                    {report.strengths.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                ) : <p>No strengths were identified.</p>}
              </article>
              <article>
                <span className="section-kicker">Focus areas</span>
                <h2>Areas to improve</h2>
                {report.improvement_areas?.length ? (
                  <ul>
                    {report.improvement_areas.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                ) : <p>No improvement areas were identified.</p>}
              </article>
            </section>

            <section className="report-section">
              <span className="section-kicker">Study plan</span>
              <h2>Recommended topics</h2>
              {report.recommended_topics?.length ? (
                <div className="topic-list">
                  {report.recommended_topics.map((topic) => (
                    <span key={topic}>{topic}</span>
                  ))}
                </div>
              ) : <p>No study topics were identified.</p>}
            </section>

            {report.question_feedback?.length > 0 && (
              <section className="report-section">
                <div className="report-section-heading">
                  <span className="section-kicker">Question-by-question</span>
                  <h2>Detailed feedback</h2>
                </div>
                <div className="question-feedback-list">
                  {report.question_feedback.map((feedback, index) => (
                    <article key={feedback.question_id}>
                      <div className="question-feedback-header">
                        <span>Question {index + 1}</span>
                        <strong>{feedback.score?.toFixed(1) ?? '—'}/10</strong>
                      </div>
                      <p>{feedback.feedback}</p>
                      {feedback.strengths?.length > 0 && (
                        <div>
                          <strong>Strengths</strong>
                          <ul>
                            {feedback.strengths.map((item) => <li key={item}>{item}</li>)}
                          </ul>
                        </div>
                      )}
                      {feedback.improvements?.length > 0 && (
                        <div>
                          <strong>Improve</strong>
                          <ul>
                            {feedback.improvements.map((item) => <li key={item}>{item}</li>)}
                          </ul>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </section>
            )}

            <section className="report-actions no-print">
              <button
                className="button button-secondary"
                type="button"
                onClick={() => navigate(`/interview/transcript/${encodeURIComponent(interviewId)}`)}
              >
                Back to Answers
              </button>
              <button
                className="button button-primary"
                type="button"
                onClick={downloadPdf}
              >
                Download Report as PDF
              </button>
            </section>
          </>
        )}
      </main>
    </div>
  )
}

export default ReportPage
