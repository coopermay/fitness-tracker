import { Link } from 'react-router'
import styles from './NotFoundPage.module.css'

export function NotFoundPage() {
  return (
    <>
      <h1 className={styles.title}>Page not found</h1>
      <p className={styles.text}>
        This link doesn't lead anywhere. The lift or muscle group may have been archived.
      </p>
      <Link className={styles.home} to="/">
        Go to Home
      </Link>
    </>
  )
}
