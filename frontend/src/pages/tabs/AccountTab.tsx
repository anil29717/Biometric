import { useState, type FormEvent } from 'react'
import { KeyRound, ShieldCheck } from 'lucide-react'
import { AuthApi } from '../../api/client'
import { Button, Field, Input, Msg, Panel } from '../../components/ui'

export function AccountTab() {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(true)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setMsg('')
    setOk(true)
    if (next !== confirm) {
      setOk(false)
      setMsg('New password and confirmation do not match')
      return
    }
    if (next.trim().length < 12) {
      setOk(false)
      setMsg('New password must be at least 12 characters')
      return
    }
    setBusy(true)
    try {
      await AuthApi.changePassword(current, next, confirm)
      setOk(true)
      setMsg('Password updated. Use the new password next login.')
      setCurrent('')
      setNext('')
      setConfirm('')
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Password change failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">
        Change your admin login password. Requires the current password. Minimum 12 characters;
        avoid common weak passwords. API keys cannot change this password.
      </p>

      <Panel>
        <div className="flex items-center gap-2">
          <ShieldCheck size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">Change password</h2>
        </div>
        <form className="mt-4 grid max-w-md gap-3" onSubmit={onSubmit} autoComplete="off">
          <Field label="Current password">
            <Input
              type="password"
              required
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              autoComplete="current-password"
            />
          </Field>
          <Field label="New password">
            <Input
              type="password"
              required
              minLength={12}
              value={next}
              onChange={(e) => setNext(e.target.value)}
              autoComplete="new-password"
            />
          </Field>
          <Field label="Confirm new password">
            <Input
              type="password"
              required
              minLength={12}
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              autoComplete="new-password"
            />
          </Field>
          <Button type="submit" disabled={busy}>
            <KeyRound size={14} className="mr-2" />
            Update password
          </Button>
          <Msg text={msg} ok={ok} />
        </form>
      </Panel>
    </div>
  )
}
