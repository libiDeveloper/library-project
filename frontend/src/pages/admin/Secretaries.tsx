import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { AdminLayout } from '../../components/Layout'
import { Alert, Card, Empty, Field, Spinner } from '../../components/ui'
import { api, ApiError } from '../../lib/api'
import { compareText } from '../../lib/sort'
import type { Permission, PermissionType, Worker } from '../../lib/types'

interface WorkerForm {
  IDCard: string
  Name: string
  PhoneNumber: string
  Email: string
  Permissions: string
}

const EMPTY_FORM: WorkerForm = {
  IDCard: '',
  Name: '',
  PhoneNumber: '',
  Email: '',
  Permissions: '',
}

const PERMISSION_LABELS: Record<PermissionType, string> = {
  ADMIN: 'מנהלת',
  SECRETARY: 'מזכירה',
  GROUP_MANAGER: 'אחראית קבוצה',
}

function toForm(worker: Worker): WorkerForm {
  return {
    IDCard: String(worker.IDCard),
    Name: worker.Name ?? '',
    PhoneNumber: worker.PhoneNumber ?? '',
    Email: worker.Email ?? '',
    Permissions: worker.Permissions === null ? '' : String(worker.Permissions),
  }
}

export default function Secretaries() {
  const [workers, setWorkers] = useState<Worker[] | null>(null)
  const [permissions, setPermissions] = useState<Permission[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editingId, setEditingId] = useState<number | 'new' | null>(null)
  const [form, setForm] = useState<WorkerForm>(EMPTY_FORM)
  const [saving, setSaving] = useState(false)

  const load = useCallback(() => {
    setError('')
    api
      .get<Worker[]>('/workers/')
      // לפי שם; בשם זהה — לפי תעודת הזהות, כדי שעובדת חדשה לא "תיעלם" בין השמות.
      .then((list) =>
        setWorkers(
          [...list].sort(
            (a, b) => compareText(a.Name, b.Name) || a.IDCard - b.IDCard,
          ),
        ),
      )
      .catch((err: unknown) => {
        setWorkers([])
        setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את רשימת העובדות.')
      })
  }, [])

  useEffect(() => {
    load()
    api.get<Permission[]>('/permissions/').then(setPermissions).catch(() => setPermissions([]))
  }, [load])

  const permissionById = new Map(permissions.map((permission) => [permission.AuthorizationID, permission]))

  function openNew() {
    setEditingId('new')
    setForm({ ...EMPTY_FORM, Permissions: String(defaultSecretaryId(permissions)) })
    setNotice('')
  }

  function openEdit(worker: Worker) {
    setEditingId(worker.IDCard)
    setForm(toForm(worker))
    setNotice('')
  }

  async function save(event: FormEvent) {
    event.preventDefault()
    setError('')

    const name = form.Name.trim()
    const phone = form.PhoneNumber.trim()
    const email = form.Email.trim()
    const permissionsId = form.Permissions ? Number(form.Permissions) : null

    if (editingId === 'new' && (!name || !phone || !email || permissionsId === null)) {
      setError('בהרשמה חדשה יש למלא שם, טלפון, מייל והרשאה.')
      return
    }
    if (editingId === 'new' && form.IDCard.trim() && !/^\d{5,9}$/.test(form.IDCard.trim())) {
      setError('תעודת זהות חייבת להכיל 5–9 ספרות.')
      return
    }

    setSaving(true)
    try {
      if (editingId === 'new') {
        const payload: Record<string, unknown> = { Name: name, PhoneNumber: phone, Email: email, Permissions: permissionsId }
        if (form.IDCard.trim()) payload.IDCard = Number(form.IDCard.trim())
        await api.post('/workers/', payload)
        setNotice('העובדת נוספה בהצלחה.')
      } else if (typeof editingId === 'number') {
        // undefined = לא לעדכן; null אינו נקרא בשרת כשינוי, ולכן נשלח רק שדות מלאים.
        const payload: Record<string, unknown> = {}
        if (name) payload.Name = name
        if (phone) payload.PhoneNumber = phone
        if (email) payload.Email = email
        if (permissionsId !== null) payload.Permissions = permissionsId
        await api.put(`/workers/${editingId}`, payload)
        setNotice('פרטי העובדת עודכנו.')
      }
      setEditingId(null)
      load()
    } catch (err) {
      const message = err instanceof ApiError ? err.message : 'שמירת הפרטים נכשלה.'
      setError(err instanceof ApiError && err.status === 409 ? 'כבר קיימת עובדת עם תעודת הזהות הזו.' : message)
    } finally {
      setSaving(false)
    }
  }

  async function remove(worker: Worker) {
    const label = worker.Name ?? `ת״ז ${worker.IDCard}`
    if (!window.confirm(`להסיר את ${label} מרשימת העובדות?`)) return
    setError('')
    try {
      await api.delete(`/workers/${worker.IDCard}`)
      setNotice('העובדת הוסרה.')
      load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'ההסרה נכשלה.')
    }
  }

  return (
    <AdminLayout>
      <div className="page page--wide stack">
        <div className="section-head">
          <div>
            <span className="eyebrow">ניהול</span>
            <h1>מזכירות ועובדות</h1>
            <p className="muted" style={{ margin: 0 }}>
              הוספת עובדת חדשה ועדכון הפרטים שלה — שם, טלפון, מייל והרשאה במערכת.
            </p>
          </div>
          <button className="button" type="button" onClick={openNew}>
            עובדת חדשה
          </button>
        </div>

        <Alert kind="error">{error}</Alert>
        <Alert kind="success">{notice}</Alert>

        {editingId !== null && (
          <Card
            title={editingId === 'new' ? 'הוספת עובדת' : `עריכת ${form.Name || 'עובדת'}`}
            subtitle={editingId === 'new' ? 'תעודת זהות משמשת כמזהה — אפשר להשאיר ריק והמערכת תקצה מזהה פנימי.' : undefined}
            actions={
              <button type="button" className="button button--secondary button--small" onClick={() => setEditingId(null)}>
                ביטול
              </button>
            }
          >
            <form className="stack" onSubmit={save}>
              <div className="form-grid">
                <Field label="שם מלא">
                  <input value={form.Name} onChange={(e) => setForm({ ...form, Name: e.target.value })} required />
                </Field>
                <Field label="טלפון">
                  <input
                    type="tel"
                    dir="ltr"
                    inputMode="tel"
                    value={form.PhoneNumber}
                    onChange={(e) => setForm({ ...form, PhoneNumber: e.target.value })}
                    required
                  />
                </Field>
                <Field label="דוא״ל">
                  <input
                    type="email"
                    dir="ltr"
                    value={form.Email}
                    onChange={(e) => setForm({ ...form, Email: e.target.value })}
                    required
                  />
                </Field>
                <Field label="הרשאה">
                  <select value={form.Permissions} onChange={(e) => setForm({ ...form, Permissions: e.target.value })}>
                    <option value="">— ללא הרשאה —</option>
                    {permissions.map((permission) => (
                      <option key={permission.AuthorizationID} value={permission.AuthorizationID}>
                        {PERMISSION_LABELS[permission.AuthorizationType] ?? permission.AuthorizationType}
                      </option>
                    ))}
                  </select>
                </Field>
                {editingId === 'new' && (
                  <Field label="תעודת זהות" hint="רשות — משמשת כמזהה העובדת.">
                    <input
                      dir="ltr"
                      inputMode="numeric"
                      value={form.IDCard}
                      onChange={(e) => setForm({ ...form, IDCard: e.target.value })}
                    />
                  </Field>
                )}
              </div>
              {permissions.length === 0 && (
                <Alert kind="warning">לא הוגדרו סוגי הרשאה במערכת. יש להוסיף הרשאה לפני שמירה.</Alert>
              )}
              <div className="row">
                <button className="button" type="submit" disabled={saving}>
                  {saving ? 'שומרת…' : 'שמירה'}
                </button>
              </div>
            </form>
          </Card>
        )}

        {workers === null ? (
          <Spinner />
        ) : workers.length === 0 ? (
          <Empty title="אין עובדות עדיין">אפשר להוסיף מזכירה חדשה בלחיצה על הכפתור למעלה.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>שם</th>
                  <th>טלפון</th>
                  <th>דוא״ל</th>
                  <th>הרשאה</th>
                  <th>פעולות</th>
                </tr>
              </thead>
              <tbody>
                {workers.map((worker) => {
                  const permission = worker.Permissions === null ? null : permissionById.get(worker.Permissions)
                  return (
                    <tr key={worker.IDCard}>
                      <td>{worker.Name ?? '—'}</td>
                      <td dir="ltr" style={{ textAlign: 'right' }}>
                        {worker.PhoneNumber ?? '—'}
                      </td>
                      <td dir="ltr" style={{ textAlign: 'right' }}>
                        {worker.Email ?? '—'}
                      </td>
                      <td>
                        {permission ? (
                          <span className="badge">{PERMISSION_LABELS[permission.AuthorizationType] ?? permission.AuthorizationType}</span>
                        ) : (
                          <span className="muted">ללא הרשאה</span>
                        )}
                      </td>
                      <td>
                        <div className="row" style={{ gap: '0.4rem' }}>
                          <button type="button" className="button button--secondary button--small" onClick={() => openEdit(worker)}>
                            עריכה
                          </button>
                          <button type="button" className="button button--danger button--small" onClick={() => remove(worker)}>
                            הסרה
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </AdminLayout>
  )
}

/** ברירת מחדל בטופס חדש — הרשאת מזכירה, ואם אין — הראשונה. */
function defaultSecretaryId(permissions: Permission[]): number | '' {
  const secretary = permissions.find((permission) => permission.AuthorizationType === 'SECRETARY')
  return secretary?.AuthorizationID ?? permissions[0]?.AuthorizationID ?? ''
}
