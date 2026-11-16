import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { AdminLayout } from '../../components/Layout'
import { Alert, Card, Empty, Field, Spinner } from '../../components/ui'
import { api, ApiError } from '../../lib/api'
import { compareText } from '../../lib/sort'
import type { Hotel, Room } from '../../lib/types'

interface HotelForm {
  Name: string
  Address: string
  Kosher: boolean
  ContactPerson: string
}

interface RoomForm {
  RoomNumber: string
  Floor: string
  NumberOfBeds: string
}

const EMPTY_HOTEL: HotelForm = { Name: '', Address: '', Kosher: true, ContactPerson: '' }
const EMPTY_ROOM: RoomForm = { RoomNumber: '', Floor: '', NumberOfBeds: '2' }

export default function Hotels() {
  const [hotels, setHotels] = useState<Hotel[] | null>(null)
  const [rooms, setRooms] = useState<Room[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [hotelEditingId, setHotelEditingId] = useState<number | 'new' | null>(null)
  const [hotelForm, setHotelForm] = useState<HotelForm>(EMPTY_HOTEL)
  const [hotelSaving, setHotelSaving] = useState(false)

  const [selectedHotelId, setSelectedHotelId] = useState<number | null>(null)
  const [roomEditingId, setRoomEditingId] = useState<number | 'new' | null>(null)
  const [roomForm, setRoomForm] = useState<RoomForm>(EMPTY_ROOM)
  const [roomSaving, setRoomSaving] = useState(false)

  const load = useCallback(() => {
    setError('')
    api
      .get<Hotel[]>('/hotels/')
      .then((list) => {
        const sorted = [...list].sort((a, b) => compareText(a.Name, b.Name))
        setHotels(sorted)
        setSelectedHotelId((current) => current ?? sorted[0]?.HotelID ?? null)
      })
      .catch((err: unknown) => {
        setHotels([])
        setError(err instanceof ApiError ? err.message : 'לא ניתן לטעון את המלונות.')
      })
    api.get<Room[]>('/rooms/').then(setRooms).catch(() => setRooms([]))
  }, [])

  useEffect(load, [load])

  const selectedHotel = hotels?.find((hotel) => hotel.HotelID === selectedHotelId) ?? null
  const hotelRooms = rooms
    .filter((room) => room.HotelID === selectedHotelId)
    .sort((a, b) => a.Floor - b.Floor || compareText(a.RoomNumber, b.RoomNumber))

  function openNewHotel() {
    setHotelEditingId('new')
    setHotelForm(EMPTY_HOTEL)
    setNotice('')
  }

  function openEditHotel(hotel: Hotel) {
    setHotelEditingId(hotel.HotelID)
    setHotelForm({ Name: hotel.Name, Address: hotel.Address, Kosher: hotel.Kosher, ContactPerson: hotel.ContactPerson ?? '' })
    setNotice('')
  }

  async function saveHotel(event: FormEvent) {
    event.preventDefault()
    setError('')
    const payload = {
      Name: hotelForm.Name.trim(),
      Address: hotelForm.Address.trim(),
      Kosher: hotelForm.Kosher,
      ContactPerson: hotelForm.ContactPerson.trim(),
    }
    if (!payload.Name || !payload.Address) {
      setError('יש למלא שם מלון וכתובת.')
      return
    }
    setHotelSaving(true)
    try {
      if (hotelEditingId === 'new') {
        const created = await api.post<Hotel>('/hotels/', payload)
        setNotice(`המלון "${created.Name}" נוסף. אפשר להוסיף לו חדרים למטה.`)
        setHotelEditingId(null)
        setSelectedHotelId(created.HotelID)
        load()
      } else if (typeof hotelEditingId === 'number') {
        await api.put(`/hotels/${hotelEditingId}`, payload)
        setNotice('פרטי המלון עודכנו.')
        setHotelEditingId(null)
        load()
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'שמירת המלון נכשלה.')
    } finally {
      setHotelSaving(false)
    }
  }

  function openNewRoom() {
    setRoomEditingId('new')
    setRoomForm({ ...EMPTY_ROOM, Floor: hotelRooms.length ? String(hotelRooms[0].Floor) : '1' })
    setNotice('')
  }

  function openEditRoom(room: Room) {
    setRoomEditingId(room.RoomID)
    setRoomForm({ RoomNumber: room.RoomNumber, Floor: String(room.Floor), NumberOfBeds: String(room.NumberOfBeds) })
    setNotice('')
  }

  async function saveRoom(event: FormEvent) {
    event.preventDefault()
    setError('')
    if (!selectedHotelId) {
      setError('יש לבחור מלון לפני הוספת חדר.')
      return
    }
    const roomNumber = roomForm.RoomNumber.trim()
    const floor = Number(roomForm.Floor)
    const beds = Number(roomForm.NumberOfBeds)
    if (!roomNumber || !Number.isInteger(floor) || floor < 0) {
      setError('יש להזין מספר חדר וקומה תקינה (0 ומעלה).')
      return
    }
    if (!Number.isInteger(beds) || beds < 1) {
      setError('מספר המיטות בחדר חייב להיות 1 ומעלה.')
      return
    }
    const duplicate = hotelRooms.some(
      (room) => room.RoomNumber === roomNumber && room.Floor === floor && room.RoomID !== roomEditingId,
    )
    if (duplicate) {
      setError(`כבר קיים חדר ${roomNumber} בקומה ${floor} במלון הזה.`)
      return
    }

    const payload = { RoomNumber: roomNumber, Floor: floor, HotelID: selectedHotelId, NumberOfBeds: beds }
    setRoomSaving(true)
    try {
      if (roomEditingId === 'new') {
        await api.post('/rooms/', payload)
        setNotice(`החדר ${roomNumber} נוסף.`)
      } else if (typeof roomEditingId === 'number') {
        await api.put(`/rooms/${roomEditingId}`, payload)
        setNotice(`החדר ${roomNumber} עודכן.`)
      }
      setRoomEditingId(null)
      load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'שמירת החדר נכשלה.')
    } finally {
      setRoomSaving(false)
    }
  }

  async function removeRoom(room: Room) {
    if (!window.confirm(`למחוק את חדר ${room.RoomNumber} (קומה ${room.Floor})? שיבוצים בחדר יאבדו.`)) return
    setError('')
    try {
      await api.delete(`/rooms/${room.RoomID}`)
      setNotice(`החדר ${room.RoomNumber} נמחק.`)
      load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'מחיקת החדר נכשלה.')
    }
  }

  function chooseHotel(hotel: Hotel) {
    setSelectedHotelId(hotel.HotelID)
    setRoomEditingId(null)
  }

  return (
    <AdminLayout>
      <div className="page page--wide stack">
        <div className="section-head">
          <div>
            <span className="eyebrow">ניהול</span>
            <h1>מלונות וחדרים</h1>
            <p className="muted" style={{ margin: 0 }}>
              כאן מוסיפים מלונות חדשים ואת החדרים שבהם. מלון חדש יופיע כאופציה ביצירת נופש.
            </p>
          </div>
          <button className="button" type="button" onClick={openNewHotel}>
            מלון חדש
          </button>
        </div>

        <Alert kind="error">{error}</Alert>
        <Alert kind="success">{notice}</Alert>

        {hotelEditingId !== null && (
          <Card
            title={hotelEditingId === 'new' ? 'הוספת מלון' : 'עריכת מלון'}
            actions={
              <button type="button" className="button button--secondary button--small" onClick={() => setHotelEditingId(null)}>
                ביטול
              </button>
            }
          >
            <form className="stack" onSubmit={saveHotel}>
              <div className="form-grid">
                <Field label="שם המלון">
                  <input value={hotelForm.Name} onChange={(e) => setHotelForm({ ...hotelForm, Name: e.target.value })} required />
                </Field>
                <Field label="כתובת">
                  <input value={hotelForm.Address} onChange={(e) => setHotelForm({ ...hotelForm, Address: e.target.value })} required />
                </Field>
                <Field label="איש קשר במלון">
                  <input
                    value={hotelForm.ContactPerson}
                    onChange={(e) => setHotelForm({ ...hotelForm, ContactPerson: e.target.value })}
                  />
                </Field>
                <Field label="כשרות">
                  <label style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', fontWeight: 500 }}>
                    <input
                      type="checkbox"
                      style={{ width: 'auto' }}
                      checked={hotelForm.Kosher}
                      onChange={(e) => setHotelForm({ ...hotelForm, Kosher: e.target.checked })}
                    />
                    מטבח כשר
                  </label>
                </Field>
              </div>
              <div className="row">
                <button className="button" type="submit" disabled={hotelSaving}>
                  {hotelSaving ? 'שומרת…' : 'שמירה'}
                </button>
              </div>
            </form>
          </Card>
        )}

        {hotels === null ? (
          <Spinner />
        ) : hotels.length === 0 ? (
          <Empty title="אין מלונות עדיין">אפשר להוסיף את המלון הראשון בלחיצה על הכפתור למעלה.</Empty>
        ) : (
          <div className="grid">
            {hotels.map((hotel) => {
              const roomCount = rooms.filter((room) => room.HotelID === hotel.HotelID).length
              const beds = rooms
                .filter((room) => room.HotelID === hotel.HotelID)
                .reduce((sum, room) => sum + room.NumberOfBeds, 0)
              const active = hotel.HotelID === selectedHotelId
              return (
                <Card key={hotel.HotelID} className={active ? 'card--lift' : ''}>
                  <div className="row row--between">
                    <h3 style={{ margin: 0 }}>{hotel.Name}</h3>
                    {hotel.Kosher && <span className="badge badge--success">כשר</span>}
                  </div>
                  <p className="muted small" style={{ margin: 0 }}>
                    {hotel.Address}
                    {hotel.ContactPerson ? ` · ${hotel.ContactPerson}` : ''}
                  </p>
                  <div className="row" style={{ gap: '0.5rem', flexWrap: 'wrap' }}>
                    <span className="badge">{roomCount} חדרים</span>
                    <span className="badge">{beds} מיטות</span>
                  </div>
                  <div className="row" style={{ gap: '0.4rem' }}>
                    <button
                      type="button"
                      className={`button button--small ${active ? '' : 'button--secondary'}`}
                      onClick={() => chooseHotel(hotel)}
                    >
                      ניהול חדרים
                    </button>
                    <button type="button" className="button button--secondary button--small" onClick={() => openEditHotel(hotel)}>
                      עריכה
                    </button>
                  </div>
                </Card>
              )
            })}
          </div>
        )}

        {selectedHotel && (
          <Card
            title={`חדרי ${selectedHotel.Name}`}
            subtitle={
              roomEditingId === null
                ? 'בחרו "חדר חדש" כדי להוסיף חדר למלון. סה״כ המיטות קובע כמה נופשות ניתן לשבץ.'
                : undefined
            }
            actions={
              roomEditingId === null ? (
                <button type="button" className="button button--small" onClick={openNewRoom}>
                  חדר חדש
                </button>
              ) : (
                <button type="button" className="button button--secondary button--small" onClick={() => setRoomEditingId(null)}>
                  ביטול
                </button>
              )
            }
          >
            {roomEditingId !== null && (
              <form className="stack" onSubmit={saveRoom}>
                <div className="form-grid">
                  <Field label="מספר חדר">
                    <input
                      dir="ltr"
                      value={roomForm.RoomNumber}
                      onChange={(e) => setRoomForm({ ...roomForm, RoomNumber: e.target.value })}
                      required
                    />
                  </Field>
                  <Field label="קומה">
                    <input
                      type="number"
                      min="0"
                      dir="ltr"
                      value={roomForm.Floor}
                      onChange={(e) => setRoomForm({ ...roomForm, Floor: e.target.value })}
                      required
                    />
                  </Field>
                  <Field label="מספר מיטות">
                    <input
                      type="number"
                      min="1"
                      dir="ltr"
                      value={roomForm.NumberOfBeds}
                      onChange={(e) => setRoomForm({ ...roomForm, NumberOfBeds: e.target.value })}
                      required
                    />
                  </Field>
                </div>
                <div className="row">
                  <button className="button" type="submit" disabled={roomSaving}>
                    {roomSaving ? 'שומרת…' : 'שמירה'}
                  </button>
                </div>
              </form>
            )}

            {hotelRooms.length === 0 ? (
              <Empty title="אין חדרים במלון הזה">הוסיפו חדרים כדי לאפשר שיבוץ נופשות לנופש במלון.</Empty>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>חדר</th>
                      <th>קומה</th>
                      <th>מיטות</th>
                      <th>פעולות</th>
                    </tr>
                  </thead>
                  <tbody>
                    {hotelRooms.map((room) => (
                      <tr key={room.RoomID}>
                        <td dir="ltr" style={{ textAlign: 'right' }}>
                          {room.RoomNumber}
                        </td>
                        <td>{room.Floor}</td>
                        <td>{room.NumberOfBeds}</td>
                        <td>
                          <div className="row" style={{ gap: '0.4rem' }}>
                            <button
                              type="button"
                              className="button button--secondary button--small"
                              onClick={() => openEditRoom(room)}
                            >
                              עריכה
                            </button>
                            <button type="button" className="button button--danger button--small" onClick={() => removeRoom(room)}>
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
          </Card>
        )}
      </div>
    </AdminLayout>
  )
}
