import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  avatarApi,
  interviewApi,
  resumeApi,
} from './api'
import {
  getQuestionProgress,
  isInterviewCompleted,
  PRD_QUESTION_LIMIT,
} from '../utils/interviewLimit'

vi.mock('axios', () => {
  const client = {
    get: vi.fn(),
    post: vi.fn(),
  }
  return {
    default: {
      create: vi.fn(() => client),
    },
  }
})

import { apiClient } from './api'

beforeEach(() => {
  vi.clearAllMocks()
})

describe('frontend API integration', () => {
  it('retrieves resume analysis using the interview ID', () => {
    resumeApi.getAnalysis('interview-123')

    expect(apiClient.get).toHaveBeenCalledWith(
      '/api/interviews/interview-123/resume-analysis',
    )
  })

  it('starts the existing text interview API', () => {
    interviewApi.start('interview-123')

    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/interviews/interview-123/start',
    )
  })

  it('submits answers to the existing answer API', () => {
    const payload = {
      question_id: 'q_01',
      answer_text: 'A concise answer',
    }
    interviewApi.answer('interview-123', payload)

    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/interviews/interview-123/answer',
      payload,
    )
  })

  it('submits the question ID returned for the current displayed question', () => {
    const payload = {
      question_id: 'q_02',
      answer_text: 'Answer for the second question',
    }
    interviewApi.answer('interview-123', payload)

    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/interviews/interview-123/answer',
      payload,
    )
  })

  it('submits a follow-up question ID without replacing it with the parent ID', () => {
    const payload = {
      question_id: 'q_01-followup',
      answer_text: 'Answer for the follow-up',
    }
    interviewApi.answer('interview-123', payload)

    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/interviews/interview-123/answer',
      payload,
    )
  })

  it('requests avatar availability through the existing avatar endpoint', () => {
    avatarApi.startSession('interview-123')

    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/interviews/interview-123/avatar-session',
    )
  })

  it('retrieves the existing saved report', () => {
    interviewApi.report('interview-123')

    expect(apiClient.get).toHaveBeenCalledWith(
      '/api/interviews/interview-123/report',
    )
  })

  it('can generate a missing evaluation through the existing evaluation API', () => {
    interviewApi.generateEvaluation('interview-123')

    expect(apiClient.post).toHaveBeenCalledWith(
      '/api/interviews/interview-123/evaluate',
    )
  })

  it('uses the PRD question limit and recognizes automatic completion', () => {
    expect(PRD_QUESTION_LIMIT).toBe(8)
    expect(getQuestionProgress({
      questions_asked: 8,
      current_question_number: 8,
    })).toBe(8)
    expect(isInterviewCompleted({
      interview_status: 'completed',
      next_question_id: null,
    })).toBe(true)
  })

  it('does not treat a missing next question ID as completion while in progress', () => {
    expect(isInterviewCompleted({
      interview_status: 'in_progress',
      next_question_id: null,
    })).toBe(false)
  })
})
