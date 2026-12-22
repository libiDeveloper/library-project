import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AdminLayout } from '../../components/Layout'
import { Alert, Card, Empty, Spinner } from '../../components/ui'
import { api, ApiError } from '../../lib/api'
import { formatDateRange, formatPrice } from '../../lib/format'
import type {
  AssignmentReport,
  AssignmentResponse,
  AssignmentRunResult,
  CanceledPartner,
  Placement,
  RoomInHotel,
  UnassignedRow,
  Vacation,
  VacationHotelResponse,
} from '../../lib/types'

interface RoomView {
  room: RoomInHotel
  occupants: { name: string; price: number | null }[]
}

function explainReason(row: UnassignedRow): string {
  switch (row.reason) {
    case 'capacity':
      return `אין מקום פנוי: ${row.total_users} נרשמות מול ${row.total_beds} מיטות. הוספת חדר או מיטה תאפשר לשבץ אותה.`
    case 'protected':
      return 'יש מקום, אבל השיבוץ שלה מוגן באילוץ קשיח (למשל שותפות עם נופשת מוגנת אחרת) — כדאי לבדוק ידנית.'
    case 'partner_unavailable':
      return row.partner_names.length
        ? `היא ביקשה שותפות עם ${row.partner_names.join(', ')}, ולא היה שיבוץ שבו הן יכולות להיות יחד.`
        : 'בקשת השותפות שלה לא הייתה ניתנת לקיום, ולכן בוטלה.'
    default:
      return 'הסיבה לא הוכרעה בתום זמן החישוב — כדאי לבדוק ידנית.'
  }
}

export default function Assignment() {
  const [params, setParams] = useSearchParams()
  const selectedId = Number(params.get('v')) || null

  const [vacations, setVacations] = useState<Vacation[]>([])
  const [rooms, setRooms] = useState<RoomInHotel[]>([])
  const [placements, setPlacements] = useState<Placement[]>([])
  const [report, setReport] = useState<AssignmentReport | null>(null)
  const [unassigned, setUnassigned] = useState<UnassignedRow[]>([])
  const [canceled, setCanceled] = useState<CanceledPartner[]>([])
  const [exported, setExported] = useState<string[]>([])

  const [loading, setLoading] = useState(false)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    api
      .get<Vacation[]>('/vacations/')
      .then((list) => setVacations([...list].sort((a, b) => b.StartV.localeCompare(a.StartV))))
      .catch(() => setVacations([]))
  }, [])

  const loadData = useCallback(async (vacationId: number) => {
    setLoading(true)
    setError('')
    setNotice('')
    setReport(null)
    setExported([])
    try {
      // השמות מגיעים מהשרת בתוך כל שיבוץ — אין צורך בחיבור נוסף בצד הלקוח.
      const [hotelResponse, assignmentResponse] = await Promise.all([
        api.get<VacationHotelResponse>(`/public/vacations/${vacationId}/hotel`),
        api.get<AssignmentResponse>(`/assignments/${vacationId}`),
      ])
      setRooms(hotelResponse.rooms)
      setPlacements(assignmentResponse.placements)
    } catch (err) {
      setRooms([])
      setPlacements([])
      setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את השיבוץ.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedId) loadData(selectedId)
    else {
      setRooms([])
      setPlacements([])
      setReport(null)
      setUnassigned([])
      setCanceled([])
    }
  }, [selectedId, loadData])

  async function runAssignment() {
    if (!selectedId) return
    if (!window.confirm('הרצת השיבוץ תחשב מחדש את כל החדרים של הנופש. להמשיך?')) return
    setRunning(true)
    setError('')
    setNotice('')
    try {
      const result = await api.post<AssignmentRunResult>('/assignments/run', {
        vacation_id: selectedId,
      })

      if (result.report) setReport(result.report)
      setUnassigned(result.unassigned ?? [])
      setCanceled(result.canceled_partners ?? [])
      // השרת מחזיר { paths, tables }; בגרסאות ישנות — מיפוי נתיבים ישיר.
      const exportedPaths = result.excel_export
        ? 'paths' in result.excel_export
          ? result.excel_export.paths
          : result.excel_export
        : {}
      const files = Object.values(exportedPaths)
        .filter((path): path is string => typeof path === 'string')
        .map((path) => path.split(/[\\/]/).pop() ?? '')
      setExported(files.filter(Boolean))
      setNotice('השיבוץ הושלם ונשמר.')
      await loadData(selectedId)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'הרצת השיבוץ נכשלה.')
    } finally {
      setRunning(false)
    }
  }

  async function downloadFile(filename: string) {
    setError('')
    try {
      await api.download(`/assignments/files/${encodeURIComponent(filename)}`, filename)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'הורדת הקובץ נכשלה.')
    }
  }

  const roomViews = useMemo<RoomView[]>(() => {
    const byRoom = new Map<number, Placement[]>()
    for (const placement of placements) {
      const list = byRoom.get(placement.RoomID) ?? []
      list.push(placement)
      byRoom.set(placement.RoomID, list)
    }
    return rooms.map((room) => ({
      room,
      occupants: (byRoom.get(room.RoomID) ?? [])
        .sort((a, b) => (a.Name ?? '').localeCompare(b.Name ?? '', 'he'))
        .map((placement) => ({
          name: placement.Name ?? `הרשמה #${placement.VacationersCustomersID}`,
          price: placement.Price,
        })),
    }))
  }, [rooms, placements])

  const totalBeds = rooms.reduce((sum, room) => sum + room.NumberOfBeds, 0)
  const occupiedBeds = placements.length
  const selectedVacation = vacations.find((vacation) => vacation.VacationID === selectedId)

  return (
    <AdminLayout>
      <div className="page page--wide stack">
        <div className="section-head">
          <div>
            <span className="eyebrow">ניהול</span>
            <h1>שיבוץ חדרים</h1>
            <p className="muted" style={{ margin: 0 }}>
              מחשבים את השיבוץ לפי ההעדפות, ובודקים כל חדר ונפש לפני פרסום.
            </p>
          </div>
        </div>

        <div className="card card--flat">
          <div className="row" style={{ flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <div className="field" style={{ marginBottom: 0, minWidth: '260px', flex: 1 }}>
              <label htmlFor="vacation">נופש</label>
              <select
                id="vacation"
                value={selectedId ?? ''}
                onChange={(event) => setParams(event.target.value ? { v: event.target.value } : {})}
              >
                <option value="">— בחירת נופש —</option>
                {vacations.map((vacation) => (
                  <option key={vacation.VacationID} value={vacation.VacationID}>
                    {formatDateRange(vacation.StartV, vacation.EndV)} · #{vacation.VacationID}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              className="button"
              onClick={runAssignment}
              disabled={!selectedId || running || loading}
            >
              {running ? 'משבצת…' : 'הרצת השיבוץ'}
            </button>
          </div>
        </div>

        <Alert kind="error">{error}</Alert>
        <Alert kind="success">{notice}</Alert>

        {(report || exported.length > 0) && (
          <Card title="תוצאות ההרצה">
            {report && (
              <div className="grid">
                <div>
                  <span className="muted small">נרשמות בנופש</span>
                  <div className="price" style={{ fontSize: '1.8rem' }}>
                    {report.total_users}
                  </div>
                </div>
                <div>
                  <span className="muted small">שובצו</span>
                  <div className="price" style={{ fontSize: '1.8rem' }}>
                    {report.assigned_users}
                  </div>
                </div>
                <div>
                  <span className="muted small">לא שובצו</span>
                  <div className="price" style={{ fontSize: '1.8rem' }}>
                    {report.unassigned_users}
                  </div>
                </div>
              </div>
            )}
            {exported.length > 0 && (
              <div className="row" style={{ flexWrap: 'wrap', marginTop: '1rem' }}>
                {exported.map((filename) => (
                  <button
                    key={filename}
                    type="button"
                    className="button button--secondary button--small"
                    onClick={() => downloadFile(filename)}
                  >
                    הורדת {filename.replace(/\.xlsx$/, '')}
                  </button>
                ))}
              </div>
            )}
          </Card>
        )}

        {!selectedId ? (
          <Empty title="בחרו נופש">בוחרים נופש מהרשימה כדי לראות או להריץ את השיבוץ.</Empty>
        ) : loading ? (
          <Spinner label="טוענת את השיבוץ…" />
        ) : (
          <>
            <div className="grid">
              <Card>
                <span className="muted small">מיטות תפוסות</span>
                <div className="price" style={{ fontSize: '1.8rem' }}>
                  {occupiedBeds} / {totalBeds}
                </div>
              </Card>
              <Card>
                <span className="muted small">חדרים</span>
                <div className="price" style={{ fontSize: '1.8rem' }}>
                  {roomViews.filter((view) => view.occupants.length > 0).length} / {rooms.length}
                </div>
              </Card>
              <Card>
                <span className="muted small">נופש</span>
                <div style={{ marginTop: '0.4rem', fontWeight: 600 }}>
                  {selectedVacation ? formatDateRange(selectedVacation.StartV, selectedVacation.EndV) : `#${selectedId}`}
                </div>
              </Card>
            </div>

            {unassigned.length > 0 && (
              <Card title="מי לא שובצה — ולמה">
                <ul className="plain-list">
                  {unassigned.map((row) => (
                    <li key={row.UserID} className="plain-list__row">
                      <div>
                        <strong>{row.Name ?? `משתמשת #${row.UserID}`}</strong>
                        {row.Phone && <span className="muted small"> · {row.Phone}</span>}
                      </div>
                      <div className="muted small">{explainReason(row)}</div>
                    </li>
                  ))}
                </ul>
              </Card>
            )}

            {canceled.length > 0 && (
              <Alert kind="warning">
                שותפויות שלא ניתן היה לקיים (לא נמצא שיבוץ שבו שתיהן מקבלות חדר יחד) — בוטלו,
                וכל אחת שובצה בנפרד:{' '}
                {canceled
                  .map((row) => `${row.UserName ?? row.UserID} ↔ ${row.PartnerName ?? row.PartnerUserID}`)
                  .join(', ')}
              </Alert>
            )}

            {rooms.length === 0 ? (
              <Empty title="אין חדרים מוגדרים למלון של נופש זה">
                אפשר להוסיף חדרים בעמוד <strong>מלונות וחדרים</strong>, ואז להריץ שיבוץ.
              </Empty>
            ) : (
              <div className="grid grid--rooms">
                {roomViews.map(({ room, occupants }) => (
                  <div className="room-tile" key={room.RoomID}>
                    <div className="room-tile__head">
                      <span className="room-tile__number">חדר {room.RoomNumber}</span>
                      <span className="muted small">קומה {room.Floor}</span>
                    </div>
                    <div className="room-tile__beds">
                      {Array.from({ length: room.NumberOfBeds }, (_, index) => {
                        const occupant = occupants[index]
                        return occupant ? (
                          <div className="bed-chip" key={index}>
                            <span>{occupant.name}</span>
                            <span className="muted small">{occupant.price != null ? formatPrice(occupant.price) : ''}</span>
                          </div>
                        ) : (
                          <div className="bed-chip bed-chip--free" key={index}>
                            <span>מיטה פנויה</span>
                          </div>
                        )
                      })}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </AdminLayout>
  )
}
