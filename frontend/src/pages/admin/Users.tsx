import { useCallback, useEffect, useMemo, useState } from 'react'
import { AdminLayout } from '../../components/Layout'
import { Alert, Empty, Spinner } from '../../components/ui'
import { api, ApiError } from '../../lib/api'
import { formatPrice } from '../../lib/format'
import { compareText } from '../../lib/sort'
import type { AdminUser } from '../../lib/types'

type SortKey = 'Name' | 'Phone' | 'Email' | 'Credit'

export default function Users() {
  const [users, setUsers] = useState<AdminUser[] | null>(null)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [sortKey, setSortKey] = useState<SortKey>('Name')
  const [onlyCredit, setOnlyCredit] = useState(false)

  const load = useCallback(() => {
    setError('')
    api
      .get<AdminUser[]>('/admin/users')
      .then(setUsers)
      .catch((err: unknown) => {
        setUsers([])
        setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את רשימת הנרשמות.')
      })
  }, [])

  useEffect(load, [load])

  const visible = useMemo(() => {
    const term = query.trim().toLowerCase()
    const digits = term.replace(/\D/g, '')
    let list = users ?? []
    if (term) {
      list = list.filter(
        (user) =>
          user.Name?.toLowerCase().includes(term) ||
          user.Email?.toLowerCase().includes(term) ||
          (digits && user.Phone?.replace(/\D/g, '').includes(digits)),
      )
    }
    if (onlyCredit) list = list.filter((user) => (user.Credit ?? 0) > 0)
    return [...list].sort((a, b) => {
      if (sortKey === 'Credit') return (b.Credit ?? 0) - (a.Credit ?? 0)
      return compareText(a[sortKey], b[sortKey])
    })
  }, [users, query, sortKey, onlyCredit])

  return (
    <AdminLayout>
      <div className="page page--wide stack">
        <div>
          <span className="eyebrow">ניהול</span>
          <h1>נרשמות</h1>
          <p className="muted" style={{ margin: 0 }}>
            כל המשתמשות הרשומות במערכת. ניתן לחפש לפי שם, מייל או טלפון.
          </p>
        </div>

        <Alert kind="error">{error}</Alert>

        <div className="card card--flat">
          <div className="form-grid">
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="search">חיפוש</label>
              <input
                id="search"
                type="search"
                placeholder="שם, מייל או טלפון"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sort">מיון לפי</label>
              <select id="sort" value={sortKey} onChange={(event) => setSortKey(event.target.value as SortKey)}>
                <option value="Name">שם</option>
                <option value="Phone">טלפון</option>
                <option value="Email">מייל</option>
                <option value="Credit">יתרת זכות</option>
              </select>
            </div>
            <div className="field" style={{ marginBottom: 0, justifyContent: 'flex-end' }}>
              <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', fontWeight: 500 }}>
                <input
                  type="checkbox"
                  style={{ width: 'auto' }}
                  checked={onlyCredit}
                  onChange={(event) => setOnlyCredit(event.target.checked)}
                />
                רק עם יתרת זכות
              </label>
            </div>
          </div>
        </div>

        {users === null ? (
          <Spinner />
        ) : visible.length === 0 ? (
          <Empty title="לא נמצאו תוצאות">{query ? 'נסו מילת חיפוש אחרת.' : 'עדיין אין נרשמות במערכת.'}</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>שם</th>
                  <th>טלפון</th>
                  <th>מייל</th>
                  <th>יתרת זכות</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((user) => (
                  <tr key={user.UserID}>
                    <td>{user.Name}</td>
                    <td dir="ltr" style={{ textAlign: 'right' }}>
                      {user.Phone}
                    </td>
                    <td dir="ltr" style={{ textAlign: 'right' }}>
                      {user.Email}
                    </td>
                    <td>{(user.Credit ?? 0) > 0 ? <span className="badge badge--success">{formatPrice(user.Credit)}</span> : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {users && users.length > 0 && (
          <p className="muted small" style={{ margin: 0 }}>
            מציגה {visible.length} מתוך {users.length} נרשמות.
          </p>
        )}
      </div>
    </AdminLayout>
  )
}
