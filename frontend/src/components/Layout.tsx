import { useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'

const LOGO = '/images/logo-brizza.png'

/** הלוגו של בריזה — התמונה המקורית מוצגת במסגרת שלה, עם גרסת טקסט אם התמונה לא נטענה. */
function Logo({ variant = 'mark' }: { variant?: 'mark' | 'full' }) {
  const [broken, setBroken] = useState(false)
  if (broken) return <span className="brand__wordmark">בריזה</span>
  if (variant === 'full') {
    return (
      <img
        className="footer__logo"
        src={LOGO}
        alt="בריזה — נבחרת אירועי כח ורוח, רובינשטיין & פלדמן קיץ 26"
        width={986}
        height={560}
        onError={() => setBroken(true)}
      />
    )
  }
  return (
    <img
      className="brand__logo"
      src={LOGO}
      alt="בריזה"
      width={986}
      height={560}
      onError={() => setBroken(true)}
    />
  )
}

/** גלילה לראש הדף בכל מעבר בין עמודים. */
function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [pathname])
  return null
}

export function PublicLayout() {
  return (
    <>
      <ScrollToTop />
      <header className="header">
        <div className="header__inner">
          <Link to="/" className="brand" aria-label="בריזה — לדף הבית">
            <Logo />
            <span>בריזה</span>
          </Link>
          <nav className="nav" aria-label="ניווט ראשי">
            <NavLink to="/" end>
              דף הבית
            </NavLink>
            <NavLink to="/register">הרשמה</NavLink>
            <NavLink to="/my-placement">השיבוץ שלי</NavLink>
          </nav>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
      <footer className="footer">
        <div className="footer__inner">
          <div className="footer__brand">
            <Logo variant="full" />
            <h4 style={{ margin: 0 }}>נבחרת אירועי כח ורוח</h4>
            <p className="small">רובינשטיין &amp; פלדמן · קיץ 26</p>
            <p className="small" style={{ marginTop: '0.4rem' }}>
              נופש רגוע, הרשמה חכמה — ליווי אישי מבחירת ההעדפות ועד אישור החדר.
            </p>
          </div>
          <div>
            <h4>ניווט מהיר</h4>
            <ul className="list-plain small">
              <li>
                <Link to="/register">טופס הרשמה</Link>
              </li>
              <li>
                <Link to="/my-placement">בדיקת שיבוץ</Link>
              </li>
              <li>
                <Link to="/admin/login">כניסת מזכירות</Link>
              </li>
            </ul>
          </div>
          <div>
            <h4>נשמח לעמוד לרשותכן</h4>
            <p className="small">
              לכל שאלה בתהליך ההרשמה — מוזמנות לפנות למזכירות הנופש, ונשמח לעזור. אפשר גם לשאול את העוזר החכם בכל שעה.
            </p>
          </div>
        </div>
        <div className="footer__bottom">
          <span>© {new Date().getFullYear()} בריזה · נבחרת אירועי כח ורוח · כל הזכויות שמורות</span>
          <span>רובינשטיין &amp; פלדמן · קיץ 26</span>
        </div>
      </footer>
    </>
  )
}

const ADMIN_LINKS = [
  { to: '/admin', label: 'לוח בקרה', end: true },
  { to: '/admin/vacations', label: 'נופשים' },
  { to: '/admin/hotels', label: 'מלונות וחדרים' },
  { to: '/admin/users', label: 'נרשמות' },
  { to: '/admin/secretaries', label: 'מזכירות' },
]

export function AdminLayout({ children }: { children: ReactNode }) {
  const { logout } = useAuth()
  return (
    <>
      <ScrollToTop />
      <header className="header header--dark">
        <div className="header__inner">
          <Link to="/admin" className="brand" aria-label="לוח הבקרה">
            <Logo />
            <span>בריזה · ניהול</span>
          </Link>
          <nav className="nav" aria-label="ניווט ניהול" style={{ flex: 1 }}>
            {ADMIN_LINKS.map((link) => (
              <NavLink key={link.to} to={link.to} end={link.end}>
                {link.label}
              </NavLink>
            ))}
          </nav>
          <div className="nav">
            <Link to="/">לאתר הציבורי</Link>
            <button type="button" onClick={logout}>
              התנתקות
            </button>
          </div>
        </div>
      </header>
      <main>{children}</main>
    </>
  )
}
