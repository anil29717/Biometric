import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, TextareaHTMLAttributes } from 'react'

export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <section
      className={`rounded-[10px] border border-line bg-panel/90 p-4 backdrop-blur-sm md:p-5 ${className}`}
    >
      {children}
    </section>
  )
}

export function Button({
  variant = 'primary',
  className = '',
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'ghost' }) {
  const base =
    'inline-flex items-center justify-center rounded-lg px-4 py-2.5 text-sm font-semibold transition hover:-translate-y-px active:translate-y-0 disabled:opacity-50'
  const styles =
    variant === 'primary'
      ? 'border border-transparent bg-gradient-to-b from-accent to-accent-2 text-[#07110c]'
      : 'border border-line bg-transparent text-ink'
  return (
    <button className={`${base} ${styles} ${className}`} {...props}>
      {children}
    </button>
  )
}

export function Field({
  label,
  children,
}: {
  label: string
  children: ReactNode
}) {
  return (
    <label className="grid gap-1.5 text-sm text-muted">
      <span>{label}</span>
      {children}
    </label>
  )
}

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={`w-full rounded-lg border border-line bg-panel-2 px-3 py-2.5 text-ink outline-none focus:border-accent ${props.className || ''}`}
    />
  )
}

export function Textarea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      {...props}
      className={`w-full rounded-lg border border-line bg-panel-2 px-3 py-2.5 text-ink outline-none focus:border-accent ${props.className || ''}`}
    />
  )
}

export function Msg({ text, ok }: { text: string; ok?: boolean }) {
  if (!text) return <p className="min-h-5 text-sm" />
  return <p className={`min-h-5 text-sm ${ok ? 'text-ok' : 'text-danger'}`}>{text}</p>
}

export function Badge({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex min-w-6 items-center justify-center rounded-full border border-line bg-panel-2 px-2 py-0.5 text-xs text-muted">
      {children}
    </span>
  )
}

export function StatusPill({ status }: { status: string }) {
  const color =
    status === 'ONLINE'
      ? 'text-ok border-ok/40'
      : status === 'OFFLINE'
        ? 'text-danger border-danger/40'
        : status === 'DISABLED'
          ? 'text-muted border-line'
          : 'text-warn border-warn/40'
  return (
    <span className={`inline-block rounded-full border px-2 py-0.5 text-xs ${color}`}>{status}</span>
  )
}
