import type { ReactNode } from 'react'

export function Card({
  title,
  subtitle,
  children,
  actions,
  className = '',
}: {
  title?: ReactNode
  subtitle?: ReactNode
  children: ReactNode
  actions?: ReactNode
  className?: string
}) {
  return (
    <section className={`card stack ${className}`.trim()}>
      {(title || actions) && (
        <div className="card__head">
          <div>
            {title && <h2 className="card__title">{title}</h2>}
            {subtitle && <div className="muted small">{subtitle}</div>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  )
}

export function Alert({
  kind = 'info',
  children,
}: {
  kind?: 'info' | 'error' | 'success' | 'warning'
  children: ReactNode
}) {
  if (!children) return null
  return (
    <div className={`alert alert--${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      {children}
    </div>
  )
}

export function Empty({ title, children }: { title?: ReactNode; children?: ReactNode }) {
  return (
    <div className="empty">
      <div className="empty__icon" aria-hidden="true">
        <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
          <path d="M3 17c2-1.5 4-1.5 6 0s4 1.5 6 0 4-1.5 6 0" strokeLinecap="round" />
          <circle cx="12" cy="8" r="4" />
        </svg>
      </div>
      {title && <div style={{ fontWeight: 600, color: 'var(--ink-soft)' }}>{title}</div>}
      {children}
    </div>
  )
}

export function Spinner({ label = 'טוען…' }: { label?: string }) {
  return (
    <div className="empty" role="status">
      <div className="typing" style={{ justifyContent: 'center' }}>
        <i /> <i /> <i />
        <span style={{ marginInlineStart: '0.4rem' }}>{label}</span>
      </div>
    </div>
  )
}

export function Field({
  label,
  children,
  hint,
}: {
  label: string
  children: ReactNode
  hint?: string
}) {
  return (
    <div className="field">
      <label>{label}</label>
      {children}
      {hint && <span className="muted small">{hint}</span>}
    </div>
  )
}

/** אייקון קווי פשוט — נמנעים מתלות בספריית אייקונים חיצונית. */
export function Icon({ name }: { name: 'calendar' | 'bed' | 'shield' | 'chat' | 'pin' | 'sparkle' }) {
  const paths: Record<typeof name, ReactNode> = {
    calendar: (
      <>
        <rect x="3" y="5" width="18" height="16" rx="3" />
        <path d="M8 3v4M16 3v4M3 10h18" strokeLinecap="round" />
      </>
    ),
    bed: (
      <>
        <path d="M3 18V7M21 18v-6a3 3 0 0 0-3-3H9v9" strokeLinecap="round" />
        <path d="M3 18h18M6 9h1" strokeLinecap="round" />
      </>
    ),
    shield: <path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z" strokeLinejoin="round" />,
    chat: <path d="M4 5h16v11H9l-5 4V5z" strokeLinejoin="round" />,
    pin: (
      <>
        <path d="M12 21s6-5.5 6-11a6 6 0 1 0-12 0c0 5.5 6 11 6 11z" strokeLinejoin="round" />
        <circle cx="12" cy="10" r="2.2" />
      </>
    ),
    sparkle: <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" strokeLinejoin="round" />,
  }
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
      {paths[name]}
    </svg>
  )
}
