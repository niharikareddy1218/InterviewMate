import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import {
  getApiErrorMessage,
  interviewApi,
} from '../services/api'
import {
  getQuestionProgress,
  PRD_QUESTION_LIMIT,
} from '../utils/interviewLimit'

function readStored(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key))
  } catch {
    return null
  }
}

function TextInterviewPage() {
  const navigate = useNavigate()
  const candidate = useMemo(() => readStored('interviewmate.candidate'), [])
  const start = useMemo(() => readStored('interviewmate.interview-start'), [])
  const [currentQuestion, setCurrentQuestion] = useState(
    start?.current_question || null,
  )
  const [answer, setAnswer] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [finishing, setFinishing] = useState(false)
  const [error, setError] = useState('')
  const [completed, setCompleted] = useState(
    start?.status === 'completed',
  )
  const submittingRef = useRef(false)
  const [questionNumber, setQuestionNumber] = useState(
    start?.current_question_number || 1,
  )
  const currentQuestionRef = useRef(currentQuestion)

  useEffect(() => {
    let active = true
    if (!candidate?.interview_id) return undefined

    interviewApi.start(candidate.interview_id)
      .then((response) => {
        if (!active) return
        const nextQuestion = response.data.current_question
        currentQuestionRef.current = nextQuestion
        setCurrentQuestion(nextQuestion)
        setQuestionNumber(response.data.current_question_number)
        setCompleted(response.data.status === 'completed')
      })
      .catch((refreshError) => {
        if (active) {
          setError(getApiErrorMessage(
            refreshError,
            'Unable to restore the current interview question.',
          ))
        }
      })

    return () => {
      active = false
    }
  }, [candidate?.interview_id])

  if (!candidate?.interview_id || !start) {
    return <Navigate to="/interview/setup" replace />
  }

  const submitAnswer = async (event) => {
    event.preventDefault()
    if (submittingRef.current) return
    if (!answer.trim()) {
      setError('Enter an answer before continuing.')
      return
    }

    setSubmitting(true)
    submittingRef.current = true
    setError('')
    try {
      const displayedQuestionId = currentQuestionRef.current?.question_id
      if (!displayedQuestionId) {
        setError('No interview question is currently available.')
        return
      }

      const response = await interviewApi.answer(candidate.interview_id, {
        question_id: displayedQuestionId,
        answer_text: answer.trim(),
      })

      setAnswer('')
      setQuestionNumber(
        getQuestionProgress(response.data, questionNumber),
      )
      if (
        response.data.interview_status === 'in_progress'
        && response.data.next_question
      ) {
        currentQuestionRef.current = response.data.next_question
        setCurrentQuestion(response.data.next_question)
      } else {
        currentQuestionRef.current = null
        setCurrentQuestion(null)
        setCompleted(response.data.interview_status === 'completed')
      }
    } catch (answerError) {
      setError(getApiErrorMessage(answerError, 'Unable to save your answer.'))
    } finally {
      setSubmitting(false)
      submittingRef.current = false
    }
  }

  const finishInterview = async () => {
    setFinishing(true)
    setError('')
    try {
      await interviewApi.finish(candidate.interview_id)
      setCompleted(true)
    } catch (finishError) {
      setError(getApiErrorMessage(finishError, 'Unable to finish the interview.'))
    } finally {
      setFinishing(false)
    }
  }

  return (
    <div className="app-shell flow-shell">
      <header className="flow-header">
        <Link className="brand" to="/">
          <span className="brand-mark">✦</span>
          <span>InterviewMate <strong>AI</strong></span>
        </Link>
        <span className="interview-mode">Text interview</span>
      </header>

      <main className="interview-main">
        <section className="interview-panel">
          <div className="interview-heading">
            <div>
              <span className="section-kicker">AI mock interview</span>
              <h1>{candidate.target_role}</h1>
            </div>
            <span className="question-progress">
              Question {questionNumber} of {PRD_QUESTION_LIMIT}
            </span>
          </div>

          {error && <div className="alert alert-error" role="alert">{error}</div>}

          {!completed && currentQuestion ? (
            <>
              <article className="question-card">
                <span className="interviewer-label">AI interviewer</span>
                <h2>{currentQuestion.question}</h2>
              </article>

              <form className="answer-form" onSubmit={submitAnswer}>
                <label htmlFor="answer">Your answer</label>
                <textarea
                  id="answer"
                  value={answer}
                  onChange={(event) => setAnswer(event.target.value)}
                  placeholder="Share your answer in your own words..."
                  rows={7}
                  disabled={submitting}
                />
                <div className="answer-actions">
                  <button
                    className="button button-secondary"
                    type="button"
                    disabled={finishing}
                    onClick={finishInterview}
                  >
                    Finish interview
                  </button>
                  <button
                    className="button button-primary"
                    type="submit"
                    disabled={submitting}
                  >
                    {submitting ? <><span className="spinner" />Saving answer...</> : 'Submit answer'}
                  </button>
                </div>
              </form>
            </>
          ) : (
            <section className="completion-card">
              <span className="success-icon">✓</span>
              <h2>Interview completed</h2>
              <p>
                The {PRD_QUESTION_LIMIT}-question limit was reached.
                Your answers are saved and evaluation can now be generated.
              </p>
              <div className="completion-actions">
                <button
                  className="button button-primary"
                  type="button"
                  onClick={() => navigate(`/interview/transcript/${encodeURIComponent(candidate.interview_id)}`)}
                >
                  View My Answers
                </button>
                <button
                  className="button button-secondary"
                  type="button"
                  disabled={finishing}
                  onClick={() => navigate('/interview/setup')}
                >
                  Back to setup
                </button>
              </div>
            </section>
          )}
        </section>
      </main>
    </div>
  )
}

export default TextInterviewPage
