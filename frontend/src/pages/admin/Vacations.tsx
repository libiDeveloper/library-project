import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { AdminLayout } from '../../components/Layout'
import { Alert, Card, Empty, Field, Spinner } from '../../components/ui'
import { api, ApiError } from '../../lib/api'
import { formatDateRange, formatPrice } from '../../lib/format'
import type { Hotel, Vacation } from '../../lib/types'

interface VacationForm {
  HotelID: string
  StartV: string
  EndV: string
  BasicCost: string
  NumberOfRooms: string
  NumberOfFloors: string
  Program: string
  IsPublished: boolean
}

const EMPTY_FORM: VacationForm = {
  HotelID: '',
  StartV: '',
  EndV: '',
  BasicCost: '',
  NumberOfRooms: '',
  NumberOfFloors: '',
  Program: '',
  IsPublished: true,
}

/** נופש שהסתיים כבר לא מוצג באתר גם אם מסומן "מפורסם" — מציגים הסבר במקום "התעלם". */
function publishLabel(vacation: Vacation): { text: string; cls: string; title?: string } {
  if (!vacation.IsPublished) return { text: 'טיוטה', cls: 'badge badge--sun' }
  const today = new Date().toISOString().slice(0, 10)
  if (vacation.EndV && vacation.EndV < today) {
    return {
      text: 'מפורסם — הסתיים',
      cls: 'badge',
      title: 'הנופש הסתיים, ולכן אינו מוצג באתר. לרישום חדש יש ליצור נופש בתאריך עתידי.',
    }
  }
  return { text: 'מפורסם', cls: 'badge badge--success' }
}

function toForm(vacation: Vacation): VacationForm {
  return {
    HotelID: String(vacation.HotelID ?? ''),
    StartV: vacation.StartV ?? '',
    EndV: vacation.EndV ?? '',
    BasicCost: String(vacation.BasicCost ?? ''),
    NumberOfRooms: String(vacation.NumberOfRooms ?? ''),
    NumberOfFloors: String(vacation.NumberOfFloors ?? ''),
    Program: vacation.Program ?? '',
    IsPublished: vacation.IsPublished ?? true,
  }
}

export default function Vacations() {
  const [vacations, setVacations] = useState<Vacation[] | null>(null)
  const [hotels, setHotels] = useState<Hotel[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editingId, setEditingId] = useState<number | 'new' | null>(null)
  const [form, setForm] = useState<VacationForm>(EMPTY_FORM)
  const [saving, setSaving] = useState(false)

  const load = useCallback(() => {
    setError('')
    api
      .get<Vacation[]>('/vacations/')
      // מהחדש לישן, ובתאריך זהה — לפי המזהה, כך שנופש שזה עתה נוסף מופיע ראשון.
      .then((list) =>
        setVacations(
          [...list].sort((a, b) => b.StartV.localeCompare(a.StartV) || b.VacationID - a.VacationID),
        ),
      )
      .catch((err: unknown) => {
        setVacations([])
        setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את הנופשים.')
      })
  }, [])

  useEffect(() => {
    load()
    api.get<Hotel[]>('/hotels/').then(setHotels).catch(() => setHotels([]))
  }, [load])

  const hotelById = new Map(hotels.map((hotel) => [hotel.HotelID, hotel]))

  function openNew() {
    setEditingId('new')
    setForm({ ...EMPTY_FORM, HotelID: hotels[0] ? String(hotels[0].HotelID) : '' })
    setNotice('')
  }

  function openEdit(vacation: Vacation) {
    setEditingId(vacation.VacationID)
    setForm(toForm(vacation))
    setNotice('')
  }

  async function save(event: FormEvent) {
    event.preventDefault()
    setError('')
    setSaving(true)

    const payload = {
      HotelID: Number(form.HotelID),
      StartV: form.StartV,
      EndV: form.EndV,
      BasicCost: Number(form.BasicCost),
      NumberOfRooms: Number(form.NumberOfRooms || 0),
      NumberOfFloors: Number(form.NumberOfFloors || 0),
      Program: form.Program.trim() || null,
      IsPublished: form.IsPublished,
    }

    if (!payload.HotelID || !payload.StartV || !payload.EndV) {
      setError('יש לבחור מלון ולהזין תאריכי התחלה וסיום.')
      setSaving(false)
      return
    }
    if (payload.EndV < payload.StartV) {
      setError('תאריך הסיום חייב להיות אחרי תאריך ההתחלה.')
      setSaving(false)
      return
    }

    try {
      if (editingId === 'new') {
        await api.post('/vacations/', payload)
        setNotice('הנופש נוסף בהצלחה.')
      } else if (typeof editingId === 'number') {
        await api.put(`/vacations/${editingId}`, payload)
        setNotice('פרטי הנופש עודכנו.')
      }
      setEditingId(null)
      load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'שמירת הנופש נכשלה.')
    } finally {
      setSaving(false)
    }
  }

  async function remove(vacation: Vacation) {
    const label = `${formatDateRange(vacation.StartV, vacation.EndV)}`
    if (!window.confirm(`למחוק את הנופש ${label}? הפעולה אינה ניתנת לביטול.`)) return
    setError('')
    try {
      await api.delete(`/vacations/${vacation.VacationID}`)
      setNotice('הנופש נמחק.')
      load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'מחיקת הנופש נכשלה.')
    }
  }

  return (
    <AdminLayout>
      <div className="page page--wide stack">
        <div className="section-head">
          <div>
            <span className="eyebrow">ניהול</span>
            <h1>נופשים</h1>
            <p className="muted" style={{ margin: 0 }}>
              כאן מגדירים את הנופשים, המלונות והתעריף הבסיסי שמופיע באתר הציבורי.
            </p>
          </div>
          <button className="button" type="button" onClick={openNew} disabled={hotels.length === 0}>
            נופש חדש
          </button>
        </div>

        <Alert kind="error">{error}</Alert>
        <Alert kind="success">{notice}</Alert>

        {editingId !== null && (
          <Card
            title={editingId === 'new' ? 'נופש חדש' : 'עריכת נופש'}
            actions={
              <button type="button" className="button button--secondary button--small" onClick={() => setEditingId(null)}>
                ביטול
              </button>
            }
          >
            <form className="stack" onSubmit={save}>
              <div className="form-grid">
                <Field label="מלון">
                  <select value={form.HotelID} onChange={(e) => setForm({ ...form, HotelID: e.target.value })} required>
                    <option value="">— בחירת מלון —</option>
                    {hotels.map((hotel) => (
                      <option key={hotel.HotelID} value={hotel.HotelID}>
                        {hotel.Name} — {hotel.Address}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="תאריך התחלה">
                  <input type="date" dir="ltr" value={form.StartV} onChange={(e) => setForm({ ...form, StartV: e.target.value })} required />
                </Field>
                <Field label="תאריך סיום">
                  <input type="date" dir="ltr" value={form.EndV} onChange={(e) => setForm({ ...form, EndV: e.target.value })} required />
                </Field>
                <Field label="מחיר בסיס לאדם (₪)">
                  <input type="number" min="0" step="10" value={form.BasicCost} onChange={(e) => setForm({ ...form, BasicCost: e.target.value })} required />
                </Field>
                <Field label="מספר חדרים">
                  <input type="number" min="0" value={form.NumberOfRooms} onChange={(e) => setForm({ ...form, NumberOfRooms: e.target.value })} />
                </Field>
                <Field label="מספר קומות">
                  <input type="number" min="0" value={form.NumberOfFloors} onChange={(e) => setForm({ ...form, NumberOfFloors: e.target.value })} />
                </Field>
                <Field label="פרסום באתר">
                  <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', fontWeight: 500 }}>
                    <input
                      type="checkbox"
                      style={{ width: 'auto' }}
                      checked={form.IsPublished}
                      onChange={(e) => setForm({ ...form, IsPublished: e.target.checked })}
                    />
                    מוצג באתר ובטופס ההרשמה
                  </label>
                </Field>
              </div>
              <Field label="תוכנית / הערות" hint="טקסט חופשי שמוצג לנופשות ולמנוע (למשל תוכנית הפעילות).">
                <textarea rows={3} value={form.Program} onChange={(e) => setForm({ ...form, Program: e.target.value })} />
              </Field>
              <div className="row">
                <button className="button" type="submit" disabled={saving}>
                  {saving ? 'שומרת…' : 'שמירה'}
                </button>
              </div>
            </form>
          </Card>
        )}

        {vacations === null ? (
          <Spinner />
        ) : vacations.length === 0 ? (
          <Empty title="אין נופשים עדיין">
            {hotels.length === 0 ? 'יש להוסיף מלון לפני יצירת נופש.' : 'אפשר ליצור נופש חדש בלחיצה על הכפתור למעלה.'}
          </Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>מזהה</th>
                  <th>מלון</th>
                  <th>תאריכים</th>
                  <th>מחיר בסיס</th>
                  <th>חדרים / קומות</th>
                  <th>פרסום</th>
                  <th>פעולות</th>
                </tr>
              </thead>
              <tbody>
                {vacations.map((vacation) => (
                  <tr key={vacation.VacationID}>
                    <td>{vacation.VacationID}</td>
                    <td>{hotelById.get(vacation.HotelID)?.Name ?? vacation.HotelID}</td>
                    <td>{formatDateRange(vacation.StartV, vacation.EndV)}</td>
                    <td>{formatPrice(vacation.BasicCost)}</td>
                    <td>
                      {vacation.NumberOfRooms} / {vacation.NumberOfFloors}
                    </td>
                    <td>
                      {(() => {
                        const label = publishLabel(vacation)
                        return (
                          <span className={label.cls} title={label.title}>
                            {label.text}
                          </span>
                        )
                      })()}
                    </td>
                    <td>
                      <div className="row" style={{ gap: '0.4rem' }}>
                        <button type="button" className="button button--secondary button--small" onClick={() => openEdit(vacation)}>
                          עריכה
                        </button>
                        <Link className="button button--secondary button--small" to={`/admin/assignment?v=${vacation.VacationID}`}>
                          שיבוץ
                        </Link>
                        <button type="button" className="button button--danger button--small" onClick={() => remove(vacation)}>
                          מחיקה
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {hotels.length === 0 && (
          <Alert kind="warning">
            לא נמצאו מלונות במערכת. יש להוסיף מלון בעמוד{' '}
            <Link to="/admin/hotels">מלונות וחדרים</Link> לפני יצירת נופש.
          </Alert>
        )}
      </div>
    </AdminLayout>
  )
}
