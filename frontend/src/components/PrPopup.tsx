import { useState } from 'react'
import { useMe } from '../api/queries'
import styles from './PrPopup.module.css'

// An easter egg for Sadie: a PR pops up a dancing animal.
const USERNAME = 'sadie'

// Every GIF in the folder, as URLs. import.meta.glob is Vite's: it finds the
// files when the app is built, so adding a GIF needs no code change, only a
// deploy. Each GIF is downloaded only when it's shown.
const GIFS = Object.values(
  import.meta.glob<string>('../assets/sadie-gifs/*.gif', { eager: true, query: '?url', import: 'default' }),
)

// Covers the screen over the page's "New best" banner. The X closes it, and so
// does a tap anywhere else. Shows only for Sadie, and only if the folder has a GIF.
export function PrPopup() {
  const me = useMe()
  const [open, setOpen] = useState(true)
  // The function form runs once, so the GIF doesn't change on a re-render.
  const [gif] = useState(() => GIFS[Math.floor(Math.random() * GIFS.length)])

  const isSadie = typeof me.data === 'object' && me.data?.username.toLowerCase() === USERNAME
  if (!open || !isSadie || gif === undefined) {
    return null
  }
  const close = () => setOpen(false)
  return (
    // The backdrop catches taps anywhere; the X button is the obvious way out
    // (and the one a screen reader or keyboard reaches).
    <div className={styles.overlay} role="dialog" aria-modal="true" aria-label="New PR!" onClick={close}>
      <div className={styles.card}>
        <button type="button" className={styles.close} onClick={close} aria-label="Close" autoFocus>
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor"
            strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
        <img className={styles.gif} src={gif} alt="" />
        <span className={styles.text}>New PR!</span>
        <span className={styles.hint}>Tap anywhere to close</span>
      </div>
    </div>
  )
}
