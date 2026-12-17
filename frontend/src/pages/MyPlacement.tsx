import { useEffect, useState, type FormEvent } from 'react'
import { api, ApiError } from '../lib/api'
import { formatDateRange, formatPrice } from '../lib/format'
import type { MyPlacementResponse, PublicVacation } from '../lib/types'
import './pages.css'

export default function MyPlacement() {
  const [vacations, setVacations] = useState<PublicVacation[]>([])
  const [vacationId, setVacationId] = useState<number | ''>('')
  const [phone, setPhone] = useState('')
  const [result, setResult] = useState<MyPlacementResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api
      .get<PublicVacation[]>('/public/vacations')
      .then((list) => {
        setVacations(list)
        if (list.length) setVacationId(list[0].VacationID)
      })
      .catch(() => setVacations([]))
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setResult(null)
    if (!vacationId) {
      setError('יש לבחור נופש.')
      return
    }
    setLoading(true)
    try {
      const data = await api.get<MyPlacementResponse>(
        `/public/vacations/${vacationId}/my-placement?phone=${encodeURIComponent(phone.trim())}`,
      )
      setResult(data)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'אירעה תקלה. נסו שוב בעוד רגע.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page page--narrow stack placement-page">
      <header className="page-hero page-hero--compact">
        <div className="page-hero__text">
          <span className="eyebrow">השיבוץ שלי · בריזה</span>
          <h1>בדיקת מספר החדר</h1>
          <p>הזינו את מספר הטלפון שאיתו נרשמתן — נציג את החדר, הקומה והמחיר הסופי כפי שנקבעו.</p>
        </div>
      </header>

      <form className="card lookup-card stack" onSubmit={submit}>
        {vacations.length > 0 && (
          <div className="field">
            <label htmlFor="vacation">הנופש</label>
            <select
              id="vacation"
              value={vacationId}
              onChange={(event) => setVacationId(event.target.value ? Number(event.target.value) : '')}
            >
              {vacations.map((trip) => (
                <option key={trip.VacationID} value={trip.VacationID}>
                  {trip.hotel_name ?? 'נופש'} · {formatDateRange(trip.StartV, trip.EndV)}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="field">
          <label htmlFor="phone">מספר טלפון</label>
          <input
            id="phone"
            type="tel"
            dir="ltr"
            inputMode="tel"
            autoComplete="tel"
            placeholder="05X-XXXXXXX"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            required
          />
        </div>

        {error && <div className="alert alert--error">{error}</div>}

        <button className="button button--block" type="submit" disabled={loading || !phone.trim()}>
          {loading ? 'בודקת…' : 'לבדיקת השיבוץ'}
        </button>
      </form>

      {result && (
        <section className={`card stack card--lift${result.room ? ' placement-card' : ''}`}>
          {result.room ? (
            <>
              <div className="placement-card__banner">
                <div>
                  <span className="eyebrow">השיבוץ שלכן</span>
                  <h2>חדר {result.room.RoomNumber ?? '—'}</h2>
                </div>
                <span className="badge badge--success">מאושר</span>
              </div>
              <div className="placement-stats">
                <div className="placement-stat">
                  <small>קומה</small>
                  <b>{result.room.Floor ?? '—'}</b>
                </div>
                <div className="placement-stat">
                  <small>מיטות בחדר</small>
                  <b>{result.room.NumberOfBeds ?? '—'}</b>
                </div>
                {result.Price !== null && result.Price !== undefined && (
                  <div className="placement-stat placement-stat--price">
                    <small>מחיר סופי</small>
                    <b>{formatPrice(result.Price)}</b>
                  </div>
                )}
              </div>
              <div className="roommates">
                <small>שותפות בחדר</small>
                {result.roommates && result.roommates.length > 0 ? (
                  <div className="roommates__list">
                    {result.roommates.map((name) => (
                      <span className="roommate-chip" key={name}>
                        {name}
                      </span>
                    ))}
                  </div>
                ) : (
                  <span className="muted small">עדיין לא שובצו שותפות</span>
                )}
              </div>
              <div className="alert alert--info">נסיעה נעימה ושמחות! לשינויים — פנו למזכירות הנופש.</div>
            </>
          ) : (
            <>
              <h2 style={{ margin: 0 }}>עוד רגע זה מגיע</h2>
              <p className="muted" style={{ margin: 0 }}>
                {result.message}
              </p>
            </>
          )}

          {result.partner_pending && result.partner_pending.length > 0 && (
            <div className="stack" style={{ gap: '0.5rem' }}>
              <strong className="small">בקשות שותפות שטרם הושלמו</strong>
              {result.partner_pending.map((partner) => (
                <div className="alert alert--warning" key={partner.PartnerPhone}>
                  {partner.PartnerRegistered
                    ? `ביקשתן להיות עם ${partner.PartnerName ?? partner.PartnerPhone} — היא עדיין לא ביקשה אתכן בחזרה. השיבוץ יחד ייעשה רק כשגם היא תבקש אתכן.`
                    : `${partner.PartnerName ?? partner.PartnerPhone} טרם נרשמה לנופש. הבקשה שמורה אצלנו, ונבדוק אותה ברגע שתירשם.`}
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <p className="muted small center" style={{ margin: 0 }}>
        לא מצאתן את ההרשמה? ייתכן שבדקתן מספר טלפון אחר מזה שאיתו נרשמתן — נסו את המספר השני, או פנו למזכירות.
      </p>
    </div>
  )
}
