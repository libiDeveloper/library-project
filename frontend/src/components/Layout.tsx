import { useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'

const LOGO = '/images/logo-brizza.svg'

function Logo() {
  const [broken, setBroken] = useState(false)
  if (broken) return <span>הרשמה לנופש</span>
  return <img className="brand__logo" src={LOGO} alt="לוגו האתר" onError={() => setBroken(true)} />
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
          <Link to="/" className="brand" aria-label="לדף הבית">
            <Logo />
            <span>הרשמה לנופש</span>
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
          <div>
            <h4>נופש רגוע, הרשמה חכמה</h4>
            <p className="small">ליווי אישי בהרשמה לנופש — בחירת העדפות, דירוג חשיבות, ואישור שיבוץ בצורה פשוטה וברורה.</p>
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
            <p className="small">לכל שאלה בתהליך ההרשמה — פנו למזכירות הנופש, ונשמח לעזור.</p>
          </div>
        </div>
        <div className="footer__bottom">© {new Date().getFullYear()} · אתר הרשמה לנופש · כל הזכויות שמורות</div>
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
            <span>מערכת הניהול</span>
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
