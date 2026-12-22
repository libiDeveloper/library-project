import { useCallback, useEffect, useRef, useState, type DragEvent, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { formatDateRange, formatDateRangeShort, formatPrice, nightsBetween } from '../lib/format'
import type { ChatMessage, ChatQuestion, ChatTurn, RegistrationSummary } from '../lib/chat'
import type { PublicVacation } from '../lib/types'
import { Icon } from '../components/ui'
import './pages.css'

interface Entry {
  id: number
  role: 'assistant' | 'user' | 'error'
  text: string
  ask?: string | null
}

type Phase = 'picking' | 'loading' | 'ready' | 'error'

const STORAGE_KEY = 'brizza_chat_session'

let entryId = 0
const nextId = () => ++entryId

/** קבצי טקסט לתיעוד ההרשמה — נקראים בדפדפן ונשלחים כטקסט, בלי העלאת קובץ לשרת. */
const DOC_TYPES = '.txt,.md,.csv,text/plain,text/markdown,text/csv'
const MAX_DOC_BYTES = 20_000

export default function Register() {
  const [searchParams] = useSearchParams()
  const [phase, setPhase] = useState<Phase>('picking')
  const [phaseError, setPhaseError] = useState('')
  const [vacations, setVacations] = useState<PublicVacation[] | null>(null)
  const [vacationId, setVacationId] = useState<number | null>(null)
  const [sessionId, setSessionId] = useState<number | null>(null)
  const [entries, setEntries] = useState<Entry[]>([])
  const [question, setQuestion] = useState<ChatQuestion | null>(null)
  const [chips, setChips] = useState<string[]>([])
  const [completed, setCompleted] = useState(false)
  const [summary, setSummary] = useState<RegistrationSummary | null>(null)
  const [answer, setAnswer] = useState('')
  const [sending, setSending] = useState(false)
  const [dragging, setDragging] = useState(false)
  const chatRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const push = useCallback((entries: Entry[]) => setEntries((prev) => [...prev, ...entries]), [])

  const applyTurn = useCallback(
    (turn: ChatTurn) => {
      const incoming: Entry[] = turn.messages.map((message: ChatMessage) => ({
        id: nextId(),
        role: message.role === 'user' ? 'user' : 'assistant',
        text: message.text,
        ask: message.ask,
      }))
      push(incoming)
      setSessionId(turn.session.SessionID)
      setQuestion(turn.current_question)
      setChips(turn.answer_chips ?? [])
      setCompleted(turn.completed)
      if (turn.summary) setSummary(turn.summary)
      sessionStorage.setItem(STORAGE_KEY, String(turn.session.SessionID))
    },
    [push],
  )

  // טעינת הנופשים — בחירת נופש מהכתובת (/register?v=3) או הראשון.
  useEffect(() => {
    api
      .get<PublicVacation[]>('/public/vacations')
      .then((list) => {
        setVacations(list)
        const fromUrl = Number(searchParams.get('v'))
        const selected = list.find((trip) => trip.VacationID === fromUrl) ?? list[0] ?? null
        setVacationId(selected?.VacationID ?? null)
        if (!selected) setPhase('ready')
      })
      .catch(() => {
        setVacations([])
        setPhase('error')
        setPhaseError('לא ניתן לטעון את הנופשים כרגע. בדקו את החיבור ונסו שוב — או פנו למזכירות הנופש.')
      })
  }, [searchParams])

  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: 'smooth' })
  }, [entries, sending])

  const startConversation = useCallback(
    async (selectedId: number) => {
      setPhase('loading')
      setPhaseError('')
      setEntries([])
      setCompleted(false)
      setSessionId(null)
      setQuestion(null)
      setChips([])
      setSummary(null)
      try {
        const turn = await api.post<ChatTurn>('/public/chat/start', { VacationID: selectedId })
        applyTurn(turn)
        setPhase('ready')
        requestAnimationFrame(() => inputRef.current?.focus())
      } catch (err) {
        setPhase('error')
        setPhaseError(err instanceof ApiError ? err.message : 'אירעה תקלה. נסו שוב בעוד רגע.')
      }
    },
    [applyTurn],
  )

  async function send(text: string) {
    const message = text.trim()
    if (!message || sending || sessionId === null) return

    push([{ id: nextId(), role: 'user', text: message }])
    setAnswer('')
    setSending(true)
    try {
      const turn = await api.post<ChatTurn>('/public/chat', { SessionID: sessionId, message })
      applyTurn(turn)
    } catch (err) {
      const text = err instanceof ApiError ? err.message : 'לא הצלחתי לעבד את התשובה. נסו שוב.'
      push([{ id: nextId(), role: 'error', text }])
      setAnswer(message)
    } finally {
      setSending(false)
      inputRef.current?.focus()
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    void send(answer)
  }

  // קריאת קובץ טקסט (txt / md / csv) כ-UTF-8 ושליחתו כהשלמה להודעה.
  async function readDocument(file: File | undefined | null) {
    if (!file || sending) return
    if (file.size > MAX_DOC_BYTES) {
      push([{ id: nextId(), role: 'error', text: 'הקובץ גדול מדי — עד 20KB. אפשר להעלות קובץ קצר יותר.' }])
      return
    }
    try {
      const content = (await file.text()).trim()
      if (!content) {
        push([{ id: nextId(), role: 'error', text: 'הקובץ ריק. נסו קובץ אחר.' }])
        return
      }
      void send(`${file.name}:\n${content.slice(0, 1900)}`)
    } catch {
      push([{ id: nextId(), role: 'error', text: 'לא הצלחתי לקרוא את הקובץ. אפשר לכתוב את הפרטים בצ׳אט.' }])
    }
  }

  function onDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setDragging(false)
    void readDocument(event.dataTransfer.files?.[0])
  }

  function restart() {
    sessionStorage.removeItem(STORAGE_KEY)
    setSessionId(null)
    setQuestion(null)
    setChips([])
    setCompleted(false)
    setSummary(null)
    setPhase('picking')
    setEntries([])
    // בחירת הנופש נשמרת — מתחילים רישום חדש לאותו נופש.
    if (vacationId) void startConversation(vacationId)
  }

  function choose(trip: PublicVacation) {
    setVacationId(trip.VacationID)
    void startConversation(trip.VacationID)
  }

  const selectedTrip = vacations?.find((trip) => trip.VacationID === vacationId) ?? null
  const inConversation = sessionId !== null

  return (
    <div className="page page--wide register-page">
      {/* כותרת עמוד — אותה שפה עיצובית של הפתיח בדף הבית */}
      <header className="page-hero">
        <div className="page-hero__text">
          <span className="eyebrow">הרשמה לנופש · בריזה</span>
          <h1>נעים להכיר!</h1>
          <p>
            עוד כמה דקות ותהיו רשומות לנופש. נעבור יחד שלב אחר שלב — אפשר לשאול שאלה בכל רגע, לענות על כמה
            פרטים בהודעה אחת, או לצרף קובץ פרטים.
          </p>
        </div>
        {selectedTrip && (
          <div className="page-hero__ticket">
            <span className="page-hero__ticket-label">{inConversation ? 'רישום עבור' : 'נבחר'}</span>
            <strong>{selectedTrip.hotel_name ?? 'מלון הנופש'}</strong>
            <span>{formatDateRangeShort(selectedTrip.StartV, selectedTrip.EndV)}</span>
            {selectedTrip.BasicCost !== null && (
              <span className="page-hero__ticket-price">
                {formatPrice(selectedTrip.BasicCost)} <small>לאדם</small>
              </span>
            )}
          </div>
        )}
      </header>

      <div className="register">
        <div className="stack">
          <ol className="flow-progress" aria-label="שלבי ההרשמה">
            <li data-state={!inConversation ? 'current' : 'done'}>
              <span>1</span> בחירת נופש
            </li>
            <li data-state={inConversation && !completed ? 'current' : inConversation ? 'done' : 'todo'}>
              <span>2</span> שיחה קצרה
            </li>
            <li data-state={completed ? 'current' : 'todo'}>
              <span>3</span> אישור הרישום
            </li>
          </ol>

          {/* בחירת נופש — כל עוד לא החלה שיחה */}
          {!inConversation && phase === 'picking' && vacations && vacations.length > 0 && (
            <div className="pick-panel">
              <div className="pick-panel__head">
                <h2>לאיזה נופש נרשמות?</h2>
                <span className="small muted">{vacations.length} נופשים פתוחים</span>
              </div>
              <div className="pick-grid">
                {vacations.map((trip) => {
                  const nights = nightsBetween(trip.StartV, trip.EndV)
                  return (
                    <button
                      key={trip.VacationID}
                      type="button"
                      className="pick-card"
                      onClick={() => choose(trip)}
                    >
                      <span className="pick-card__flag">פתוח להרשמה</span>
                      <span className="pick-card__dates">{formatDateRangeShort(trip.StartV, trip.EndV)}</span>
                      <span className="pick-card__hotel">
                        <Icon name="pin" /> {trip.hotel_name ?? 'מלון הנופש'}
                      </span>
                      <span className="pick-card__foot">
                        {trip.BasicCost !== null ? (
                          <span className="price">
                            {formatPrice(trip.BasicCost)} <small>לאדם</small>
                          </span>
                        ) : (
                          <span className="small muted">לפרטים על המחיר</span>
                        )}
                        <span className="pick-card__go">
                          {nights > 0 ? `${nights} לילות · ` : ''}להתחיל
                        </span>
                      </span>
                    </button>
                  )
                })}
              </div>
            </div>
          )}

        </div>

        {/* קונסולת השיחה */}
        {(inConversation || phase === 'loading' || phase === 'error') && (
          <div className="console">
            <div className="console__head">
              <span className="console__avatar" aria-hidden="true">
                <Icon name="chat" />
              </span>
              <div className="grow">
                <h2 className="card__title">ליווי אישי בהרשמה</h2>
                <span className="small muted">{selectedTrip ? `${selectedTrip.hotel_name ?? 'נופש'} · ${formatDateRange(selectedTrip.StartV, selectedTrip.EndV)}` : 'מוכנה לעזור'}</span>
              </div>
              <span className={`badge ${completed ? 'badge--success' : 'badge--sun'}`}>
                {completed ? 'הרישום הושלם' : 'בתהליך'}
              </span>
            </div>

            <div className="chat" ref={chatRef} aria-live="polite">
              {phase === 'loading' && (
                <div className="typing">
                  <span />
                  <span />
                  <span />
                  <em className="typing__note">מכינה את השיחה…</em>
                </div>
              )}
              {entries.map((entry) => (
                <p key={entry.id} data-role={entry.role}>
                  {entry.text}
                </p>
              ))}
              {sending && (
                <div className="typing">
                  <span />
                  <span />
                  <span />
                  <em className="typing__note">כותבת…</em>
                </div>
              )}
            </div>

            {summary && (
              <section className="summary-card" aria-label="סיכום פרטי הרישום">
                <div className="summary-card__head">
                  <span className="eyebrow">לפני האישור</span>
                  <h3 style={{ margin: 0 }}>כל פרטי הרישום</h3>
                </div>
                <dl className="kv">
                  {summary.rows.map((row) => (
                    <div key={row.label}>
                      <dt>{row.label}</dt>
                      <dd>{row.value}</dd>
                    </div>
                  ))}
                </dl>
              </section>
            )}

            {!completed && chips.length > 0 && (
              <div className="console__chips">
                {chips.map((chip) => (
                  <button key={chip} type="button" className="chip" disabled={sending} onClick={() => void send(chip)}>
                    {chip}
                  </button>
                ))}
              </div>
            )}

            {!completed ? (
              <form className="chat-form" onSubmit={submit}>
                <div className="chat-form__row">
                  <input
                    ref={inputRef}
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                    placeholder={
                      question?.id === 'QUESTION_PHONE'
                        ? 'מספר הטלפון, למשל 0501234567'
                        : question?.id === 'QUESTION_NAME'
                          ? 'השם המלא'
                          : question?.id === 'QUESTION_EMAIL'
                            ? 'כתובת דוא״ל'
                            : 'כתבו כאן — תשובה, שאלה, או כמה פרטים יחד…'
                    }
                    aria-label="ההודעה שלכן"
                    autoComplete="off"
                    disabled={sending || phase !== 'ready'}
                  />
                  <button className="button" type="submit" disabled={sending || !answer.trim()}>
                    שליחה
                  </button>
                </div>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <label
                    className={`file-attach ${dragging ? 'file-attach--over' : ''}`}
                    onDragOver={(event) => {
                      event.preventDefault()
                      setDragging(true)
                    }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={onDrop}
                  >
                    <input
                      type="file"
                      accept={DOC_TYPES}
                      onChange={(event) => {
                        void readDocument(event.target.files?.[0])
                        event.target.value = ''
                      }}
                    />
                    <span aria-hidden="true">📎</span>
                    <span>צירוף קובץ פרטים (txt)</span>
                  </label>
                  <span className="muted small">אפשר לענות גם על כמה פרטים בהודעה אחת.</span>
                </div>
              </form>
            ) : (
              <div className="console__footer">
                <span className="muted small">תודה רבה! השיבוץ יפורסם, ותוכלו לבדוק אותו בכל רגע לפי מספר הטלפון.</span>
                <div className="row">
                  <Link className="button button--secondary button--small" to="/my-placement">
                    לבדיקת השיבוץ
                  </Link>
                  <button type="button" className="button button--small" onClick={restart}>
                    הרשמה נוספת
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {phase === 'error' && (
          <div className="alert alert--error">
            {phaseError}
            {vacationId && (
              <button
                type="button"
                className="button button--small button--secondary"
                style={{ marginInlineStart: '0.75rem' }}
                onClick={() => void startConversation(vacationId)}
              >
                לנסות שוב
              </button>
            )}
          </div>
        )}

        <p className="muted small center" style={{ margin: 0 }}>
          הפרטים נשמרים לצורך השיבוץ בלבד. לכל שאלה מוזמנות לפנות למזכירות הנופש.
        </p>
      </div>

      <aside className="register__aside stack">
        <div className="assist-note">
          <span className="assist-note__icon" aria-hidden="true">
            <Icon name="sparkle" />
          </span>
          <div>
            <strong>אפשר לצרף קובץ פרטים</strong>
            <p className="muted small" style={{ margin: '0.2rem 0 0' }}>
              יש לכן את כל הפרטים בקובץ? צרפו אותו בשיחה ונמלא מהם את הרישום.
            </p>
          </div>
        </div>

        <div className="card card--lift">
          <h3 style={{ marginBottom: '0.75rem' }}>מה נדע בשיחה</h3>
          <ul className="checklist">
            <li>שם מלא ופרטי קשר</li>
            <li>נרשמת לבד, עם קבוצה או מנהלת קבוצה</li>
            <li>צורך בחדר מונגש, אם יש</li>
            <li>דירוג ההעדפות — מה חשוב יותר ומה פחות</li>
            <li>בקשה להיות יחד עם חברה — עם מספר הטלפון שלה</li>
          </ul>
        </div>

        <div className="card card--flat">
          <h3 style={{ marginBottom: '0.4rem' }}>אפשר לשאול באמצע</h3>
          <p className="muted small" style={{ marginBottom: '0.75rem' }}>
            "מתי התאריכים?", "מה המחיר לאדם?", "יש חדרים מונגשים?" — השיחה תמשיך מאותה נקודה.
          </p>
          {!inConversation && (
            <Link className="button button--secondary button--small" to="/">
              חזרה לדף הבית
            </Link>
          )}
        </div>
      </aside>
    </div>
  )
}
