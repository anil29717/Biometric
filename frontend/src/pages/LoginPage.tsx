import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { Fingerprint } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { Button, Field, Input, Msg, Panel } from '../components/ui'

export function LoginPage() {
  const { user, loading, login } = useAuth()
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('')
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(false)
  const [busy, setBusy] = useState(false)

  if (!loading && user) return <Navigate to="/" replace />

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setMsg('')
    setOk(true)
    try {
      await login(username.trim(), password)
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Login failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center p-6">
      <Panel className="w-full max-w-md">
        <div className="mb-4 flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-lg bg-accent/15 text-accent">
            <Fingerprint size={20} />
          </div>
          <div>
            <p className="m-0 text-xs font-semibold uppercase tracking-[0.08em] text-accent">
              Biometric
            </p>
            <h1 className="m-0 text-xl font-semibold tracking-tight">Admin login</h1>
          </div>
        </div>
        <form className="grid gap-3" onSubmit={onSubmit}>
          <Field label="Username">
            <Input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </Field>
          <Field label="Password">
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </Field>
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? 'Signing in…' : 'Sign in'}
          </Button>
          <Msg text={msg} ok={ok} />
        </form>
      </Panel>
    </div>
  )
}
