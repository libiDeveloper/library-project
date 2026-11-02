import { useEffect, useState, type FormEvent } from 'react'
import { api, ApiError } from '../lib/api'
import { formatDateRange, formatPrice } from '../lib/format'
import type { MyPlacementResponse, PublicVacation } from '../lib/types'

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
    <div className="page page--narrow stack">
      <div>
        <span className="eyebrow">השיבוץ שלי</span>
        <h1>בדיקת מספר החדר</h1>
        <p className="muted">
          הזינו את מספר הטלפון שהזנתן בהרשמה — נציג את החדר, הקומה והמחיר הסופי כפי שנקבעו.
        </p>
      </div>

      <form className="card stack" onSubmit={submit}>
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

        <button className="button" type="submit" disabled={loading || !phone.trim()}>
          {loading ? 'בודקת…' : 'לבדיקת השיבוץ'}
        </button>
      </form>

      {result && (
        <section className="card stack card--lift">
          {result.room ? (
            <>
              <div className="row row--between">
                <div>
                  <span className="eyebrow">השיבוץ שלכן</span>
                  <h2 style={{ margin: 0 }}>חדר {result.room.RoomNumber ?? '—'}</h2>
                </div>
                <span className="badge badge--success">מאושר</span>
              </div>
              <dl className="kv">
                <dt>קומה</dt>
                <dd>{result.room.Floor ?? '—'}</dd>
                <dt>מספר מיטות בחדר</dt>
                <dd>{result.room.NumberOfBeds ?? '—'}</dd>
                {result.Price !== null && result.Price !== undefined && (
                  <>
                    <dt>מחיר סופי</dt>
                    <dd>{formatPrice(result.Price)}</dd>
                  </>
                )}
                <dt>שותפות בחדר</dt>
                <dd>
                  {result.roommates && result.roommates.length > 0
                    ? result.roommates.join(', ')
                    : 'עדיין לא שובצו שותפות'}
                </dd>
              </dl>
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
        לא מצאתן את ההרשמה? ייתכן שהזנתן מספר טלפון אחר בהרשמה — נסו את המספר השני, או פנו למזכירות.
      </p>
    </div>
  )
}
