export const PRD_QUESTION_LIMIT = 8

export function isInterviewCompleted(response) {
  return response?.interview_status === 'completed'
}

export function getQuestionProgress(response, fallbackQuestionNumber = 1) {
  return Math.min(
    response?.questions_asked
      || response?.current_question_number
      || fallbackQuestionNumber,
    PRD_QUESTION_LIMIT,
  )
}
