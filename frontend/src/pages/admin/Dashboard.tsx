import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AdminLayout } from '../../components/Layout'
import { Alert, Card, Spinner } from '../../components/ui'
import { api, ApiError } from '../../lib/api'
import { formatDateRange } from '../../lib/format'
import type { AdminDashboard, Vacation } from '../../lib/types'

export default function Dashboard() {
  const [data, setData] = useState<AdminDashboard | null>(null)
  const [vacations, setVacations] = useState<Vacation[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get<AdminDashboard>('/admin/dashboard')
      .then(setData)
      .catch((err: unknown) => setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את לוח הבקרה.'))
    api.get<Vacation[]>('/vacations/future').then(setVacations).catch(() => setVacations([]))
  }, [])

  const today = new Date().toISOString().slice(0, 10)
  const upcoming = vacations
    .filter((vacation) => vacation.EndV >= today)
    .sort((a, b) => a.StartV.localeCompare(b.StartV))
    .slice(0, 5)

  return (
    <AdminLayout>
      <div className="page page--wide stack">
        <div>
          <span className="eyebrow">לוח בקרה</span>
          <h1>שלום, {data?.admin ?? 'מזכירות'}</h1>
          <p className="muted">תמונת מצב של ההרשמות והנופשים הקרובים.</p>
        </div>

        <Alert kind="error">{error}</Alert>

        <div className="grid">
          <Card className="card--lift">
            <span className="muted small">נרשמות במערכת</span>
            <div className="price" style={{ fontSize: '2.4rem', marginTop: '0.25rem' }}>
              {data ? data.registered_count.toLocaleString('he-IL') : '—'}
            </div>
          </Card>
          <Card className="card--lift">
            <span className="muted small">משתמשות עם יתרת זכות</span>
            <div className="price" style={{ fontSize: '2.4rem', marginTop: '0.25rem' }}>
              {data ? data.credit_users_count.toLocaleString('he-IL') : '—'}
            </div>
          </Card>
          <Card className="card--lift">
            <span className="muted small">נופשים פתוחים</span>
            <div className="price" style={{ fontSize: '2.4rem', marginTop: '0.25rem' }}>
              {vacations.length ? vacations.length.toLocaleString('he-IL') : '—'}
            </div>
          </Card>
        </div>

        <Card
          title="הנופשים הקרובים"
          subtitle="בחרו נופש כדי לנהל את השיבוץ שלו"
          actions={
            <Link className="button button--secondary button--small" to="/admin/vacations">
              כל הנופשים
            </Link>
          }
        >
          {!data && !error ? (
            <Spinner />
          ) : upcoming.length === 0 ? (
            <p className="muted" style={{ margin: 0 }}>
              אין נופשים עתידיים. אפשר להוסיף נופש חדש במסך הנופשים.
            </p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>מזהה</th>
                    <th>תאריכים</th>
                    <th>מחיר בסיס</th>
                    <th>חדרים</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {upcoming.map((vacation) => (
                    <tr key={vacation.VacationID}>
                      <td>{vacation.VacationID}</td>
                      <td>{formatDateRange(vacation.StartV, vacation.EndV)}</td>
                      <td>{vacation.BasicCost.toLocaleString('he-IL')} ₪</td>
                      <td>{vacation.NumberOfRooms}</td>
                      <td>
                                    <Link to={`/admin/assignment?v=${vacation.VacationID}`}>לשיבוץ</Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </AdminLayout>
  )
}
