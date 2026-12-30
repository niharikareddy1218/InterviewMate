import axios from 'axios'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
  timeout: 15000,
  headers: {
    Accept: 'application/json',
  },
})

export const healthApi = {
  check: () => apiClient.get('/health'),
}

export const candidateApi = {
  register: (payload) => apiClient.post('/api/candidates', payload),
}

export const resumeApi = {
  upload: (interviewId, file) => {
    const formData = new FormData()
    formData.append('file', file)
    return apiClient.post(
      `/api/interviews/${encodeURIComponent(interviewId)}/resume`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      },
    )
  },
  getAnalysis: (interviewId) =>
    apiClient.get(
      `/api/interviews/${encodeURIComponent(interviewId)}/resume-analysis`,
    ),
}

export const interviewApi = {
  start: (interviewId) =>
    apiClient.post(`/api/interviews/${encodeURIComponent(interviewId)}/start`),
  answer: (interviewId, payload) =>
    apiClient.post(
      `/api/interviews/${encodeURIComponent(interviewId)}/answer`,
      payload,
    ),
  finish: (interviewId) =>
    apiClient.post(`/api/interviews/${encodeURIComponent(interviewId)}/finish`),
  transcript: (interviewId) =>
    apiClient.get(
      `/api/interviews/${encodeURIComponent(interviewId)}/transcript`,
    ),
  evaluation: (interviewId) =>
    apiClient.get(
      `/api/interviews/${encodeURIComponent(interviewId)}/evaluation`,
    ),
  generateEvaluation: (interviewId) =>
    apiClient.post(
      `/api/interviews/${encodeURIComponent(interviewId)}/evaluate`,
    ),
  report: (interviewId) =>
    apiClient.get(
      `/api/interviews/${encodeURIComponent(interviewId)}/report`,
    ),
}

export const avatarApi = {
  startSession: (interviewId) =>
    apiClient.post(
      `/api/interviews/${encodeURIComponent(interviewId)}/avatar-session`,
    ),
}

export function getApiErrorMessage(error, fallback) {
  const apiError = error.response?.data?.error?.message
  const detail = error.response?.data?.detail

  if (apiError) return apiError
  if (Array.isArray(detail)) {
    return detail
      .map((item) => item.msg || item.message)
      .filter(Boolean)
      .join(' ')
  }
  if (typeof detail === 'string') return detail
  return error.message || fallback
}
