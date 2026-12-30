import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { Room, RoomEvent } from 'livekit-client'
import { getApiErrorMessage, interviewApi } from '../services/api'

function readStored(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key))
  } catch {
    return null
  }
}

function VideoInterviewPage() {
  const navigate = useNavigate()
  const candidate = useMemo(() => readStored('interviewmate.candidate'), [])
  const avatarSession = useMemo(
    () => readStored('interviewmate.avatar-session'),
    [],
  )
  const videoContainer = useRef(null)
  const roomRef = useRef(null)
  const [status, setStatus] = useState('Preparing video interview...')
  const [error, setError] = useState('')
  const [ending, setEnding] = useState(false)

  useEffect(() => {
    if (!candidate?.interview_id || !avatarSession?.livekit_url) return undefined

    let active = true
    const room = new Room()
    roomRef.current = room

    room.on(RoomEvent.TrackSubscribed, (track) => {
      if (!active || track.kind !== 'video') return
      const element = track.attach()
      element.autoplay = true
      element.playsInline = true
      videoContainer.current?.replaceChildren(element)
    })

    room.on(RoomEvent.Disconnected, () => {
      if (active) setStatus('Video connection ended.')
    })

    const connect = async () => {
      try {
        await room.connect(
          avatarSession.livekit_url,
          avatarSession.livekit_token,
        )
        await room.localParticipant.setMicrophoneEnabled(true)
        if (active) setStatus('Video interview connected.')
      } catch (connectionError) {
        if (active) {
          setError(
            getApiErrorMessage(
              connectionError,
              'Video unavailable. Continue in text interview mode.',
            ),
          )
          setStatus('Video unavailable.')
        }
      }
    }

    connect()
    return () => {
      active = false
      room.disconnect()
    }
  }, [candidate, avatarSession])

  if (!candidate?.interview_id || !avatarSession?.livekit_url) {
    return <Navigate to="/interview/setup" replace />
  }

  const finishVideo = async () => {
    setEnding(true)
    try {
      await roomRef.current?.disconnect()
      await interviewApi.finish(candidate.interview_id)
      navigate('/interview/setup')
    } catch (finishError) {
      setError(getApiErrorMessage(finishError, 'Unable to end the video interview.'))
    } finally {
      setEnding(false)
    }
  }

  const continueText = () => {
    navigate('/interview/text')
  }

  return (
    <div className="app-shell flow-shell">
      <header className="flow-header">
        <Link className="brand" to="/">
          <span className="brand-mark">✦</span>
          <span>InterviewMate <strong>AI</strong></span>
        </Link>
        <span className="interview-mode">Video interview</span>
      </header>

      <main className="video-main">
        <section className="video-panel">
          <div className="video-status" role="status">
            <span className="status-dot" />
            {status}
          </div>
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <div className="video-stage" ref={videoContainer}>
            <div className="video-placeholder">
              <span className="brand-mark">✦</span>
              <p>Connecting to your interviewer...</p>
            </div>
          </div>
          <div className="video-actions">
            <button
              className="button button-secondary"
              type="button"
              onClick={continueText}
            >
              Continue in text mode
            </button>
            <button
              className="button button-primary"
              type="button"
              disabled={ending}
              onClick={finishVideo}
            >
              {ending ? 'Ending...' : 'End interview'}
            </button>
          </div>
        </section>
      </main>
    </div>
  )
}

export default VideoInterviewPage
