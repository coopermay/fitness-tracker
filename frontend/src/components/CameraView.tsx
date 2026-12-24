import { useEffect, useRef, useState } from 'react'
import styles from './CameraView.module.css'

interface CameraViewProps {
  onCapture: (photo: string) => void // a JPEG as a data: URL
  onChoose: () => void // skip the photo and pick from the list
}

const PHOTO_SIZE = 1024 // px on the long side: enough to recognise a machine

// The live camera with a scanning frame and a shutter button. The browser asks
// for permission the first time, and only offers the camera over https.
export function CameraView({ onCapture, onChoose }: CameraViewProps) {
  const video = useRef<HTMLVideoElement>(null)
  const [status, setStatus] = useState<'starting' | 'ready' | 'failed'>('starting')

  useEffect(() => {
    let stream: MediaStream | null = null
    let closed = false
    const stop = () => stream?.getTracks().forEach((track) => track.stop())

    async function start() {
      try {
        // "environment" is the back camera, if there is one.
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment' },
          audio: false,
        })
        if (closed) {
          stop() // the page was left while the permission question was open
        } else if (video.current) {
          video.current.srcObject = stream
        }
      } catch {
        if (!closed) {
          setStatus('failed')
        }
      }
    }
    void start()
    // Leaving the page turns the camera (and its light) off.
    return () => {
      closed = true
      stop()
    }
  }, [])

  function capture() {
    const source = video.current
    if (!source) {
      return
    }
    const scale = Math.min(1, PHOTO_SIZE / Math.max(source.videoWidth, source.videoHeight))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(source.videoWidth * scale)
    canvas.height = Math.round(source.videoHeight * scale)
    canvas.getContext('2d')?.drawImage(source, 0, 0, canvas.width, canvas.height)
    onCapture(canvas.toDataURL('image/jpeg', 0.8))
  }

  return (
    <>
      {/* playsInline: without it, iPhones open the video in their own player */}
      <video
        ref={video}
        className={styles.video}
        autoPlay
        muted
        playsInline
        onLoadedData={() => setStatus('ready')}
      />
      {status === 'failed' ? (
        <p className={styles.message} role="alert">
          {window.isSecureContext
            ? "Couldn't open the camera. Allow camera access for this site in your phone's settings, or choose the machine from the list."
            : 'The camera only works on the https address of this app. You can still choose the machine from the list.'}
        </p>
      ) : (
        <div className={styles.frame} aria-hidden="true" />
      )}
      <div className={styles.controls}>
        {status !== 'failed' && (
          <>
            <p className={styles.hint}>Fit the whole machine in the frame</p>
            <button
              type="button"
              className={styles.shutter}
              onClick={capture}
              disabled={status !== 'ready'}
              aria-label="Scan"
            />
          </>
        )}
        <button type="button" className={styles.choose} onClick={onChoose}>
          Choose from the list
        </button>
      </div>
    </>
  )
}
