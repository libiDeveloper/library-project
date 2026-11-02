import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { formatDateRangeShort, formatPrice, nightsBetween } from '../lib/format'
import type { PublicVacation } from '../lib/types'
import { Assistant } from '../components/Assistant'
import { Alert, Empty, Icon, Spinner } from '../components/ui'

const FEATURES = [
  {
    icon: 'chat' as const,
    title: 'הרשמה בשיחה נעימה',
    text: 'שיחה פשוטה בכמה שלבים: פרטים, העדפות ודירוג חשיבות — אפשר גם לענות על הכול בהודעה אחת.',
  },
  {
    icon: 'sparkle' as const,
    title: 'עוזר שמכיר את הפרטים',
    text: 'תאריכים, מלון, מחירים והעדפות — שאלו את העוזר וקבלו תשובה מדויקת מתוך נתוני הנופש.',
  },
  {
    icon: 'bed' as const,
    title: 'שיבוץ חכם לחדרים',
    text: 'מנוע שיבוץ מתחשב בכל ההעדפות, בבקשות להיות יחד עם חברה, ובזמינות החדרים.',
  },
  {
    icon: 'shield' as const,
    title: 'ברור ושקוף',
    text: 'בכל שלב רואות בדיוק מה נרשם, ובתום השיבוץ — בדיקה אישית של מספר החדר שלכן.',
  },
]

const STEPS = [
  {
    title: 'בוחרות נופש',
    text: 'בוחרות את הנופש המתאים מתוך הנופשים הפתוחים — עם התאריכים, המלון ומחיר הבסיס.',
  },
  {
    title: 'משוחחות ומדרגות העדפות',
    text: 'עונות על כמה שאלות קצרות בשיחה, ומדרגות מה חשוב לכן: נוף לים, קומה, חדר מונגש.',
  },
  {
    title: 'מקבלות שיבוץ',
    text: 'אחרי השיבוץ בודקות את מספר החדר, הקומה והמחיר הסופי בעמוד "השיבוץ שלי".',
  },
]

/** אירועי תוכנית לדוגמה — אם במסד מוגדרת תוכנית, היא מושמעת כמות שהיא. */
const SAMPLE_EVENTS = [
  { time: '08:30', title: 'תפילת שחרית במניין', text: 'בבית הכנסת של המלון.' },
  { time: '09:00', title: 'ארוחת בוקר', text: 'על ידי שולחנות, בכשרות מהודרת.' },
  { time: '11:00', title: 'הרצאה ושיחה חיזוק', text: 'עם רב המלון לאחר התפילה.' },
  { time: '20:30', title: 'ערבי תוכן', text: 'שיחות, הרצאות וכיבוד קל.' },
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

  return (
    <>
      <section className="hero">
        <div className="hero__inner">
          <div className="reveal">
            <span className="eyebrow">נופש בראש שקט</span>
            <h1>
              הנופש שלכן,
              <br />
              <em>בשקט ובכבוד.</em>
            </h1>
            <p className="hero__lead">
              ליווי אישי מלא בהרשמה: בחירת העדפות, דירוג סדר החשיבות, בקשה להיות יחד עם חברה — וקבלת
              השיבוץ לחדר בקלות, מהבית.
            </p>
            <div className="hero__actions">
              <Link className="button" to="/register">
                להתחלת ההרשמה
              </Link>
              <Link className="button button--ghost" to="/my-placement">
                לבדיקת השיבוץ שלי
              </Link>
            </div>
            <div className="hero__stats">
              <div className="hero__stat">
                <b>3</b>
                <span>שלבים פשוטים</span>
              </div>
              <div className="hero__stat">
                <b>עוזר חכם</b>
                <span>עונה בכל רגע</span>
              </div>
              <div className="hero__stat">
                <b>בקלות</b>
                <span>בדיקת השיבוץ</span>
              </div>
            </div>
          </div>
          <figure className="hero__logo-card">
            <img src="/images/logo-brizza.svg" alt="לוגו האתר — נופשים וטלפון" width={1002} height={460} fetchPriority="high" />
          </figure>
        </div>
      </section>

      <div className="page page--wide stack">
        <section className="section" id="trips">
          <div className="section-head">
            <div>
              <span className="eyebrow">הנופשים הקרובים</span>
              <h2>בחרו את הנופש שמתאים לכן</h2>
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
                נעדכן כאן ברגע שייפתח נופש חדש. ניתן לפנות למזכירות לפרטים נוספים.
              </Empty>
            )
          ) : (
            <div className="grid">
              {trips.map((trip) => {
                const nights = nightsBetween(trip.StartV, trip.EndV)
                return (
                  <article className="trip" key={trip.VacationID}>
                    <div className="row row--between" style={{ marginBottom: '0.75rem' }}>
                      <span className="badge badge--success">פתוח להרשמה</span>
                      {nights > 0 && <span className="small muted">{nights} לילות</span>}
                    </div>
                    <div className="trip__dates">{formatDateRangeShort(trip.StartV, trip.EndV)}</div>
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
                  </article>
                )
              })}
            </div>
          )}
        </section>

        <section className="section">
          <div className="section-head">
            <div>
              <span className="eyebrow">תוכנית הנופש</span>
              <h2>בוקר של תורה, יום של מנוחה</h2>
              <p className="lead">
                {featured?.hotel_name
                  ? `התוכנית של ${featured.hotel_name} — תפילות, שיעורים וארוחות כשרות, עם אווירה נעימה לכל המשפחה.`
                  : 'תפילות, שיעורים וארוחות כשרות, עם אווירה נעימה לכל המשפחה.'}
              </p>
            </div>
          </div>
          <div className="grid grid--2">
            <div className="stack">
              <div className="program">
                <div className="program__item">
                  <span className="small muted">מלון הנופש</span>
                  <strong>{featured?.hotel_name ?? 'מלון הנופש'}</strong>
                  {featured && (
                    <span className="small muted">{formatDateRangeShort(featured.StartV, featured.EndV)}</span>
                  )}
                </div>
                <div className="program__item">
                  <span className="small muted">בכשרות</span>
                  <strong>כשרות מהודרת</strong>
                  <span className="small muted">ארוחות מסודרות לאורך כל השהות</span>
                </div>
                <div className="program__item">
                  <span className="small muted">אווירה</span>
                  <strong>תפילות ושיעורים</strong>
                  <span className="small muted">מניינים, שיעורי תורה ושיחה חיזוק</span>
                </div>
                <div className="program__item">
                  <span className="small muted">למשפחה</span>
                  <strong>התאמה לכל גיל</strong>
                  <span className="small muted">מרחב נוח להורים ולילדים</span>
                </div>
              </div>
            </div>
            <div className="card card--lift">
              <h3 style={{ marginBottom: '0.75rem' }}>סדר היום המתוכנן</h3>
              <ul className="events">
                {SAMPLE_EVENTS.map((event) => (
                  <li key={event.title}>
                    <span className="events__time">{event.time}</span>
                    <div>
                      <strong>{event.title}</strong>
                      <div className="muted small">{event.text}</div>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section className="section">
          <div className="ai-panel">
            <div>
              <span className="eyebrow">עוזר חכם</span>
              <h2>שאלו, ותקבלו תשובה מהנתונים האמיתיים</h2>
              <p className="lead">
                העוזר מכיר את התאריכים, המלון, המחירים וההעדפות — ומשיב בדיוק מתוך המידע
                הרשמי של הנופש.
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

        <section className="section">
          <div className="section-head">
            <div>
              <span className="eyebrow">איך זה עובד</span>
              <h2>חוויית הרשמה מסודרת, שלב אחר שלב</h2>
            </div>
          </div>
          <div className="steps">
            {STEPS.map((step) => (
              <article className="step" key={step.title}>
                <h3>{step.title}</h3>
                <p>{step.text}</p>
              </article>
            ))}
          </div>
          <div className="grid" style={{ marginTop: '2.2rem' }}>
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

        <section className="band" style={{ marginTop: '3rem' }}>
          <div className="band__icon">
            <Icon name="bed" />
          </div>
          <div className="grow">
            <h3 style={{ marginBottom: '0.2rem' }}>כבר נרשמתן? השיבוץ מחכה לכן</h3>
            <p style={{ margin: 0 }}>בדקו את מספר החדר והקומה לפי מספר הטלפון שהזנתן בהרשמה.</p>
          </div>
          <Link className="button button--secondary" to="/my-placement">
            לבדיקת השיבוץ
          </Link>
        </section>
      </div>
    </>
  )
}
