import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, ApiError } from '../lib/api'
import type { AiStatus, AssistantReply } from '../lib/chat'

interface Turn {
  id: number
  role: 'assistant' | 'user' | 'error'
  text: string
}

let turnId = 0
const nextId = () => ++turnId

const FALLBACK_QUESTIONS = [
  'מתי הנופש הבא?',
  'איפה מתקיים הנופש?',
  'מה מחיר הבסיס לאדם?',
  'איך נרשמים?',
]

const WELCOME =
  'שלום! אני העוזר החכם של בריזה. אפשר לשאול על התאריכים, המלון, המחירים, ההעדפות וההרשמה — אענה מתוך נתוני הנופשים.'

/**
 * עוזר האתר החכם (POST /public/assistant).
 * כשיש מודל — התשובות של Claude מתוך נתוני המסד; בלי מפתח — תשובות מידע
 * מקומיות, והמסך מציין זאת בשקיפות.
 */
export function Assistant({ compact = false }: { compact?: boolean }) {
  const [turns, setTurns] = useState<Turn[]>([{ id: nextId(), role: 'assistant', text: WELCOME }])
  const [questions, setQuestions] = useState<string[]>(FALLBACK_QUESTIONS)
  const [status, setStatus] = useState<AiStatus | null>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const logRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    api.get<AiStatus>('/public/ai-status').then(setStatus).catch(() => setStatus(null))
    api.get<string[]>('/public/assistant').then(setQuestions).catch(() => setQuestions(FALLBACK_QUESTIONS))
  }, [])

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: 'smooth' })
  }, [turns, busy])

  async function ask(question: string) {
    const text = question.trim()
    if (!text || busy) return

    const history = turns
      .filter((turn) => turn.role !== 'error')
      .slice(-6)
      .map((turn) => ({ role: turn.role === 'user' ? 'user' : 'assistant', content: turn.text }))

    setTurns((prev) => [...prev, { id: nextId(), role: 'user', text }])
    setInput('')
    setBusy(true)
    try {
      const reply = await api.post<AssistantReply>('/public/assistant', { question: text, history })
      setTurns((prev) => [...prev, { id: nextId(), role: 'assistant', text: reply.reply }])
    } catch (err) {
      const message = err instanceof ApiError ? err.message : 'לא הצלחתי לענות כרגע. נסו שוב בעוד רגע.'
      setTurns((prev) => [...prev, { id: nextId(), role: 'error', text: message }])
    } finally {
      setBusy(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    void ask(input)
  }

  return (
    <div className={compact ? 'assistant' : 'assistant assistant--full'}>
      <div className="assistant__log" ref={logRef} aria-live="polite">
        {turns.map((turn) => (
          <p key={turn.id} data-role={turn.role === 'user' ? 'user' : turn.role === 'error' ? 'error' : 'assistant'}>
            {turn.text}
          </p>
        ))}
        {busy && (
          <div className="typing">
            <span />
            <span />
            <span />
            <em className="typing__note">בודקת בנתוני הנופשים…</em>
          </div>
        )}
      </div>

      <div className="assistant__chips">
        {questions.slice(0, 4).map((question) => (
          <button key={question} type="button" className="chip" onClick={() => void ask(question)} disabled={busy}>
            {question}
          </button>
        ))}
      </div>

      <form className="chat-form" onSubmit={submit}>
        <input
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder="שאלו אותי כל דבר על הנופש…"
          aria-label="שאלה לעוזר האתר"
          autoComplete="off"
          disabled={busy}
        />
        <button className="button button--small" type="submit" disabled={busy || !input.trim()}>
          שליחה
        </button>
      </form>

      {status && (
        <p className="small muted mode-note">
          <span className={status.live ? 'mode-note__dot mode-note__dot--live' : 'mode-note__dot'} aria-hidden="true" />
          {status.live ? 'העוזר החכם פעיל — עונה מתוך נתוני הנופש' : 'תשובות ישירות מהמידע הרשמי של הנופש'}
        </p>
      )}
    </div>
  )
}
