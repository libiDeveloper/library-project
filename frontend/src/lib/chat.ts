/** חוזה התקשורת של שיחת ההרשמה (services/registration_chat.py) והעוזר (services/site_assistant.py). */

export interface ChatMessage {
  role: 'assistant' | 'user'
  text: string
  ask?: string | null
}

export interface ChatQuestion {
  id: string
  text: string
  type?: string
  required?: boolean
  only_for?: string | null
}

export interface ChatSession {
  SessionID: number
  VacationID: number | null
  Phone: string
  Status: string
  CurrentQuestionID: string | null
}

/** שורת פרט בסקירת הרישום (שם, נופש, מחיר…) — נבנית בשרת. */
export interface RegistrationSummaryRow {
  label: string
  value: string
}

/** סקירת הרישום המלאה שמוצגת לפני האישור הסופי. */
export interface RegistrationSummary {
  rows: RegistrationSummaryRow[]
  text: string
}

/** בקשת שותפות שעדיין ממתינה לשותפה. */
export interface PendingPartner {
  PartnerPhone: string
  PartnerName: string | null
  PartnerRegistered: boolean
  Sendable: boolean
}

export interface ChatTurn {
  session: ChatSession
  messages: ChatMessage[]
  current_question: ChatQuestion | null
  completed: boolean
  answer_chips: string[]
  summary?: RegistrationSummary | null
  partner_pending?: PendingPartner[]
}

export interface AssistantReply {
  reply: string
  live: boolean
  provider: string
}

export interface AiStatus {
  live: boolean
  provider: string
  model: string
}
