import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { formatDateRangeShort, formatPrice, nightsBetween } from '../lib/format'
import type { PublicVacation } from '../lib/types'
import { Assistant } from '../components/Assistant'
import { Alert, Empty, Icon, Spinner } from '../components/ui'
import './homeSections.css'

const FEATURES = [
  {
    icon: 'chat' as const,
    title: 'הרשמה בשיחה נעימה',
    text: 'לא טופס ארוך — שיחה קצרה וברורה: פרטים, העדפות ודירוג חשיבות. אפשר לענות על הכול בהודעה אחת, בקצב שנוח לכן.',
  },
  {
    icon: 'sparkle' as const,
    title: 'עוזר שמכיר את הפרטים',
    text: 'תאריכים, מלון, מחירים והעדפות — שאלו את העוזר בכל שעה, ותקבלו תשובה מדויקת מתוך נתוני הנופש.',
  },
  {
    icon: 'bed' as const,
    title: 'שיבוץ חכם לחדרים',
    text: 'מנוע השיבוץ מתחשב בכל ההעדפות, בבקשות להיות יחד עם חברה, ובזמינות החדרים — כדי שתגענה רגועות.',
  },
  {
    icon: 'shield' as const,
    title: 'ברור ושקוף',
    text: 'בכל שלב רואות בדיוק מה נרשם, ובתום השיבוץ — בודקות אישית את מספר החדר, הקומה והמחיר הסופי.',
  },
]

const STEPS = [
  {
    title: 'בוחרות נופש',
    text: 'בוחרות את הנופש המתאים מתוך הנופשים הפתוחים — עם התאריכים, המלון ומחיר הבסיס.',
  },
  {
    title: 'משוחחות ומדרגות העדפות',
    text: 'עונות על כמה שאלות קצרות ומדרגות מה חשוב לכן: נוף לים, קומה גבוהה, חדר מונגש.',
  },
  {
    title: 'מקבלות שיבוץ',
    text: 'אחרי השיבוץ בודקות את מספר החדר, הקומה והמחיר הסופי בעמוד «השיבוץ שלי».',
  },
]

const HIGHLIGHTS = ['נופש לנשים', 'כשרות מהודרת', 'מניינים לאורך היום', 'שיעורי תורה ושיחות חיזוק', 'חברותא וזמן לעצמך']

/** אירועי תוכנית לדוגמה — אם במסד מוגדרת תוכנית, היא מושמעת כמות שהיא. */
const SAMPLE_EVENTS = [
  { time: '08:30', title: 'תפילת שחרית במניין', text: 'בבית הכנסת של המלון, באווירה משפחתית.' },
  { time: '09:15', title: 'ארוחת בוקר', text: 'על ידי שולחנות, בכשרות מהודרת.' },
  { time: '11:00', title: 'שיעור תורה ושיחה מחיזקת', text: 'עם רב המלון, אחרי התפילה.' },
  { time: '16:30', title: 'סדנה — ריפוי בעיסוק בשיחה טובה', text: 'ערב מעגלי שיחה, יצירה וחברותא.' },
  { time: '20:30', title: 'ערבי תוכן', text: 'שיחות, הרצאות וכיבוד קל.' },
]

const PROGRAM_FACTS = [
  { icon: 'pin' as const, label: 'מלון הנופש', title: '', text: '' },
  { icon: 'shield' as const, label: 'בכשרות', title: 'כשרות מהודרת', text: 'ארוחות מסודרות לאורך כל השהות' },
  { icon: 'calendar' as const, label: 'אווירה', title: 'תפילות ושיעורים', text: 'מניינים, שיעורי תורה ושיחה מחיזקת' },
  { icon: 'chat' as const, label: 'לחברות ולקבוצות', title: 'זמן איכות יחד', text: 'בקשה להיות יחד עם חברה — נשתדל תמיד' },
]

export default function Home() {
  const [trips, setTrips] = useState<PublicVacation[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get<PublicVacation[]>('/public/vacations')
      .then(setTrips)
      .catch((err: unknown) => {
        setTrips([])
        setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את הנופשים כרגע.')
      })
  }, [])

  const featured = trips?.[0] ?? null
  const featuredNights = featured ? nightsBetween(featured.StartV, featured.EndV) : 0

  return (
    <div className="home">
      <section className="hero">
        <div className="hero__inner">
          <div className="reveal">
            <span className="eyebrow">בריזה · רובינשטיין &amp; פלדמן · קיץ 26</span>
            <h1 className="hero__title">
              <span>נבחרת אירועי</span>
              <em>כח ורוח</em>
            </h1>
            <p className="hero__lead">
              נופש של נשים, בשביל נשים. רוח של תורה, אווירה של חופש, חברות טובה וכשרות מהודרת —
              לנשום, להתחזק ולהתחדש. וההרשמה? שיחה נעימה אחת, עד החדר.
            </p>

            {featured && (
              <Link className="hero__next" to={`/register?v=${featured.VacationID}`}>
                <span className="hero__next-icon" aria-hidden="true">
                  <Icon name="calendar" />
                </span>
                <span className="hero__next-copy">
                  <small>הנופש הקרוב</small>
                  <b>
                    {formatDateRangeShort(featured.StartV, featured.EndV)}
                    {featured.hotel_name ? ` · ${featured.hotel_name}` : ''}
                  </b>
                </span>
              </Link>
            )}

            <div className="hero__actions">
              <Link className="button" to="/register">
                מתחילות להירשם
              </Link>
              <Link className="button button--ghost" to="/my-placement">
                השיבוץ שלי
              </Link>
            </div>

            <div className="hero__stats">
              <div className="hero__stat">
                <b>
                  <em>3</em>
                </b>
                <span>שלבים פשוטים</span>
              </div>
              <div className="hero__stat">
                <b>עוזר חכם</b>
                <span>עונה בכל שעה</span>
              </div>
              <div className="hero__stat">
                <b>שקיפות</b>
                <span>השיבוץ פתוח לבדיקה</span>
              </div>
            </div>
          </div>

          <div className="hero__art">
            <figure className="hero__logo-card">
              <img
                src="/images/logo-brizza.png"
                alt="בריזה — נבחרת אירועי כח ורוח, רובינשטיין & פלדמן קיץ 26"
                width={986}
                height={560}
                fetchPriority="high"
              />
            </figure>
            <span className="hero__badge">
              <span className="hero__badge-dot" aria-hidden="true" />
              {featured ? 'קיץ 26 · ההרשמה פתוחה' : 'קיץ 26 · בקרוב'}
            </span>
          </div>
        </div>

        <svg className="hero__wave" viewBox="0 0 1440 48" preserveAspectRatio="none" aria-hidden="true">
          <path
            d="M0 24c120 0 120-14 240-14s120 14 240 14 120-14 240-14 120 14 240 14 120-14 240-14 120 14 240 14v24H0z"
            fill="currentColor"
          />
        </svg>
      </section>

      <div className="marquee" aria-hidden="true">
        <div className="marquee__inner">
          {HIGHLIGHTS.map((item) => (
            <span key={item}>{item}</span>
          ))}
        </div>
      </div>

      <div className="page page--wide stack">
        <section className="home-section" id="trips">
          <div className="home-head home-head--split">
            <div className="home-head__text">
              <span className="eyebrow">הנופשים הקרובים</span>
              <h2>בחרו את הנופש שמתאים לכן</h2>
              <p className="lead">
                כל הנופשים הפתוחים — עם התאריכים, המלון ומחיר הבסיס. ההרשמה נמשכת כדקות ספורות.
              </p>
            </div>
            <Link className="button button--secondary button--small" to="/register">
              הרשמה לנופש
            </Link>
          </div>

          <Alert kind="error">{error}</Alert>

          {trips === null ? (
            <Spinner label="טוען נופשים…" />
          ) : trips.length === 0 ? (
            !error && (
              <Empty title="אין כרגע נופשים פתוחים להרשמה">
                נעדכן כאן ברגע שייפתח נופש חדש. אפשר לפנות למזכירות לפרטים נוספים.
              </Empty>
            )
          ) : (
            <div className={`trip-grid${trips.length === 1 ? ' trip-grid--single' : ''}`}>
              {trips.map((trip) => {
                const nights = nightsBetween(trip.StartV, trip.EndV)
                return (
                  <article className="trip" key={trip.VacationID}>
                    <div className="trip__top">
                      <div className="trip__flags">
                        <span className="trip__pill trip__pill--live">פתוח להרשמה</span>
                        {nights > 0 && <span className="trip__nights">{nights} לילות</span>}
                      </div>
                      <div className="trip__dates">{formatDateRangeShort(trip.StartV, trip.EndV)}</div>
                    </div>
                    <div className="trip__body">
                      <div className="trip__hotel">
                        <Icon name="pin" /> {trip.hotel_name ?? 'מלון הנופש'}
                      </div>
                      <div className="trip__foot">
                        <div>
                          {trip.BasicCost !== null ? (
                            <div className="price">
                              {formatPrice(trip.BasicCost)} <small>לאדם</small>
                            </div>
                          ) : (
                            <span className="small muted">לפרטים על המחיר</span>
                          )}
                        </div>
                        <Link className="button button--small" to={`/register?v=${trip.VacationID}`}>
                          להרשמה
                        </Link>
                      </div>
                    </div>
                  </article>
                )
              })}
            </div>
          )}
        </section>

        <section className="home-section">
          <div className="home-head">
            <span className="eyebrow">תוכנית הנופש</span>
            <h2>בוקר של תורה, יום של רוח וחברות</h2>
            <p className="lead">
              {featured?.hotel_name
                ? `התוכנית של ${featured.hotel_name} — תפילות, שיעורים, סדנאות וארוחות כשרות, באווירה של חברות ונחת.`
                : 'תפילות, שיעורים, סדנאות וארוחות כשרות, באווירה של חברות ונחת.'}
            </p>
          </div>

          <div className="program-layout">
            <div className="program-facts">
              {PROGRAM_FACTS.map((fact) => (
                <div className="program-fact" key={fact.label}>
                  <span className="program-fact__icon" aria-hidden="true">
                    <Icon name={fact.icon} />
                  </span>
                  {fact.icon === 'pin' ? (
                    <div className="program-fact__copy">
                      <small>{fact.label}</small>
                      <strong>{featured?.hotel_name ?? 'מלון הנופש'}</strong>
                      {featured && (
                        <span>
                          {formatDateRangeShort(featured.StartV, featured.EndV)}
                          {featuredNights > 0 ? ` · ${featuredNights} לילות` : ''}
                        </span>
                      )}
                    </div>
                  ) : (
                    <div className="program-fact__copy">
                      <small>{fact.label}</small>
                      <strong>{fact.title}</strong>
                      <span>{fact.text}</span>
                    </div>
                  )}
                </div>
              ))}
            </div>

            <div className="timeline">
              <div className="timeline__head">
                <h3>סדר היום המתוכנן</h3>
                <span className="small muted">יום טיפוסי בנופש</span>
              </div>
              <ul className="timeline__list">
                {SAMPLE_EVENTS.map((event) => (
                  <li className="timeline__item" key={event.title}>
                    <span className="timeline__time">{event.time}</span>
                    <div>
                      <strong>{event.title}</strong>
                      <span>{event.text}</span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section className="home-section">
          <div className="ai-panel">
            <div>
              <span className="eyebrow">עוזר חכם</span>
              <h2>שואלות, ומקבלות תשובה מהנתונים האמיתיים</h2>
              <p className="lead">
                העוזר מכיר את התאריכים, המלון, המחירים וההעדפות — ומשיב בדיוק מתוך המידע הרשמי של הנופש.
              </p>
              <ul className="ai-panel__points">
                <li>
                  <Icon name="calendar" /> תאריכים ומחירים מעודכנים מהנופש הפתוח
                </li>
                <li>
                  <Icon name="bed" /> הסבר על ההעדפות וחדרים מונגשים
                </li>
                <li>
                  <Icon name="shield" /> לא ממציא מידע — עונה רק מתוך מה שנמסר
                </li>
              </ul>
              <p className="muted small" style={{ margin: 0 }}>
                בזמן ההרשמה אפשר לשאול כל שאלה בשיחה — והתשובות ממשיכות את הרישום מאותה נקודה.
              </p>
            </div>
            <Assistant />
          </div>
        </section>

        <section className="home-section">
          <div className="home-head">
            <span className="eyebrow">איך זה עובד</span>
            <h2>חוויית הרשמה מסודרת, שלב אחר שלב</h2>
          </div>
          <div className="steps">
            {STEPS.map((step) => (
              <article className="step" key={step.title}>
                <h3>{step.title}</h3>
                <p>{step.text}</p>
              </article>
            ))}
          </div>
          <div className="feature-grid">
            {FEATURES.map((feature) => (
              <article className="feature" key={feature.title}>
                <div className="feature__icon">
                  <Icon name={feature.icon} />
                </div>
                <h3>{feature.title}</h3>
                <p className="muted" style={{ margin: 0 }}>
                  {feature.text}
                </p>
              </article>
            ))}
          </div>
        </section>

        <section className="home-section">
          <div className="home-cta">
            <span className="eyebrow">השיבוץ שלי</span>
            <h2>כבר נרשמתן? השיבוץ מחכה לכן</h2>
            <p>בדקו את מספר החדר, הקומה והמחיר הסופי לפי מספר הטלפון שהזנתן בהרשמה.</p>
            <div className="home-cta__actions">
              <Link className="button button--secondary" to="/my-placement">
                לבדיקת השיבוץ
              </Link>
              <Link className="button button--glass" to="/register">
                עדיין לא נרשמתי
              </Link>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
