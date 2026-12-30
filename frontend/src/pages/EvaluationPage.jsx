import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { getApiErrorMessage, interviewApi } from '../services/api'

function EvaluationPage() {
  const { interviewId } = useParams()
  const navigate = useNavigate()
  const [evaluation, setEvaluation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    const loadEvaluation = async () => {
      try {
        try {
          const response = await interviewApi.evaluation(interviewId)
          if (active) setEvaluation(response.data)
        } catch (loadError) {
          const code = loadError.response?.data?.error?.code
          if (code !== 'EVALUATION_NOT_FOUND') throw loadError

          if (active) setLoading(true)
          const response = await interviewApi.generateEvaluation(interviewId)
          if (active) setEvaluation(response.data)
        }
      } catch (loadError) {
        if (active) {
          setError(getApiErrorMessage(loadError, 'Unable to load evaluation.'))
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    loadEvaluation()

    return () => {
      active = false
    }
  }, [interviewId])

  const result = evaluation?.result

  return (
    <div className="app-shell flow-shell">
      <header className="flow-header">
        <Link className="brand" to="/">
          <span className="brand-mark">✦</span>
          <span>InterviewMate <strong>AI</strong></span>
        </Link>
        <span className="interview-mode">Evaluation</span>
      </header>

      <main className="transcript-main">
        {loading ? (
          <section className="setup-loading">
            <span className="spinner" />
            <h1>Loading evaluation</h1>
          </section>
        ) : error ? (
          <section className="transcript-state-card">
            <h1>Evaluation unavailable</h1>
            <div className="alert alert-error" role="alert">{error}</div>
            <button
              className="button button-primary"
              type="button"
              onClick={() => navigate(-1)}
            >
              Back
            </button>
          </section>
        ) : (
          <>
            <section className="transcript-hero">
              <span className="section-kicker">AI practice feedback</span>
              <h1>Interview evaluation</h1>
              <p>{result?.overall_feedback}</p>
            </section>

            <section className="evaluation-grid">
              {result?.category_scores && Object.entries(result.category_scores).map(
                ([name, value]) => (
                  <article key={name}>
                    <span>{name.replaceAll('_', ' ')}</span>
                    <strong>{value}%</strong>
                  </article>
                ),
              )}
            </section>

            <section className="evaluation-details">
              <article>
                <h2>Strengths</h2>
                <ul>{result?.strengths?.map((item) => <li key={item}>{item}</li>)}</ul>
              </article>
              <article>
                <h2>Areas to improve</h2>
                <ul>{result?.improvement_areas?.map((item) => <li key={item}>{item}</li>)}</ul>
              </article>
            </section>

            <section className="evaluation-notice">
              This evaluation is AI-generated practice feedback derived from the
              saved interview transcript. It is not a verified fact or hiring decision.
            </section>

            <section className="transcript-actions">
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

export default EvaluationPage
