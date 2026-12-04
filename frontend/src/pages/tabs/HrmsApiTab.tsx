import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Copy, KeyRound, Play, Plus, Trash2 } from 'lucide-react'
import { ApiKeysApi, PunchesApi, SetupApi, type ManagedApiKey } from '../../api/client'
import { formatWhen } from '../../lib/format'
import { Badge, Button, Field, Input, Msg, Panel } from '../../components/ui'

type HrmsInfo = {
  auth: { header_name: string }
  endpoints: {
    pull_all_punches: { url: string }
    pull_live_punches: { url: string }
  }
  examples: {
    curl_all_punches: string
    javascript_fetch: string
  }
}

const PRESETS = [
  { label: '7 days', days: 7 },
  { label: '30 days', days: 30 },
  { label: '90 days', days: 90 },
  { label: 'Never', days: null },
] as const

function toLocalInput(iso?: string | null) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function fromLocalInput(value: string): string | null {
  if (!value.trim()) return null
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return null
  return d.toISOString()
}

function expiryLabel(key: ManagedApiKey) {
  if (!key.expires_at) return 'Never'
  if (key.is_expired) return `Expired ${formatWhen(key.expires_at)}`
  return formatWhen(key.expires_at)
}

export function HrmsApiTab() {
  const [info, setInfo] = useState<HrmsInfo | null>(null)
  const [keys, setKeys] = useState<ManagedApiKey[]>([])
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(true)
  const [testJson, setTestJson] = useState('')
  const [createdSecret, setCreatedSecret] = useState('')
  const [name, setName] = useState('')
  const [expiresLocal, setExpiresLocal] = useState('')
  const [busy, setBusy] = useState(false)

  const loadKeys = useCallback(async () => {
    const data = await ApiKeysApi.list(true)
    setKeys(data.items)
  }, [])

  useEffect(() => {
    void SetupApi.hrms()
      .then((body) => {
        setInfo(body as HrmsInfo)
      })
      .catch((err) => {
        setOk(false)
        setMsg(err instanceof Error ? err.message : 'Failed to load')
      })
    void loadKeys().catch((err) => {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Failed to load keys')
    })
  }, [loadKeys])

  function applyPreset(days: number | null) {
    if (days === null) {
      setExpiresLocal('')
      return
    }
    const d = new Date()
    d.setDate(d.getDate() + days)
    setExpiresLocal(toLocalInput(d.toISOString()))
  }

  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text)
      setOk(true)
      setMsg('Copied')
    } catch {
      setOk(false)
      setMsg('Copy failed')
    }
  }

  async function onCreate(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setMsg('')
    setOk(true)
    setCreatedSecret('')
    try {
      const created = await ApiKeysApi.create({
        name: name.trim(),
        expires_at: fromLocalInput(expiresLocal),
      })
      setCreatedSecret(created.api_key || '')
      setName('')
      setExpiresLocal('')
      setMsg(created.warning || 'Key created')
      await loadKeys()
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Create failed')
    } finally {
      setBusy(false)
    }
  }

  async function onRevoke(id: number) {
    setBusy(true)
    setMsg('')
    setOk(true)
    try {
      await ApiKeysApi.revoke(id)
      setMsg('Key removed')
      await loadKeys()
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Remove failed')
    } finally {
      setBusy(false)
    }
  }

  async function testPull() {
    setMsg('')
    setOk(true)
    try {
      const data = await PunchesApi.all(new URLSearchParams({ page_size: '5' }))
      setTestJson(JSON.stringify(data, null, 2))
      setMsg(`${data.total} punches`)
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'API test failed')
    }
  }

  const activeKeys = keys.filter((k) => k.is_active)
  const revokedKeys = keys.filter((k) => !k.is_active)

  return (
    <div className="grid gap-4">
      <Panel>
        <div className="flex items-center gap-2">
          <Plus size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">Create API key</h2>
        </div>
        <form className="mt-4 grid gap-3" onSubmit={onCreate}>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Name *">
              <Input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="HRMS production"
              />
            </Field>
            <Field label="Expires">
              <Input
                type="datetime-local"
                value={expiresLocal}
                onChange={(e) => setExpiresLocal(e.target.value)}
              />
            </Field>
          </div>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <Button
                key={p.label}
                type="button"
                variant="ghost"
                onClick={() => applyPreset(p.days)}
              >
                {p.label}
              </Button>
            ))}
          </div>
          <Button type="submit" disabled={busy} className="w-fit">
            <Plus size={14} className="mr-2" />
            Create
          </Button>
        </form>
        {createdSecret && (
          <div className="mt-4 grid gap-2 rounded-[10px] border border-accent/40 bg-accent/10 p-3">
            <span className="text-xs uppercase tracking-wide text-muted">New key (copy once)</span>
            <code className="break-all font-mono text-sm text-ink">{createdSecret}</code>
            <Button type="button" variant="ghost" className="w-fit" onClick={() => void copy(createdSecret)}>
              <Copy size={14} className="mr-2" />
              Copy key
            </Button>
          </div>
        )}
      </Panel>

      <Panel>
        <div className="mb-3 flex items-center gap-2">
          <KeyRound size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">Keys</h2>
          <Badge>{activeKeys.length}</Badge>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-muted">
                <th className="border-b border-line py-2 pr-2 font-medium">Name</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Key</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Expires</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Last used</th>
                <th className="border-b border-line py-2 font-medium" />
              </tr>
            </thead>
            <tbody>
              {activeKeys.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-6 text-center text-muted">
                    No keys yet
                  </td>
                </tr>
              ) : (
                activeKeys.map((k) => (
                  <tr key={k.id}>
                    <td className="border-b border-line py-2 pr-2 font-medium">{k.name}</td>
                    <td className="border-b border-line py-2 pr-2 font-mono">{k.masked_key}</td>
                    <td className={`border-b border-line py-2 pr-2 ${k.is_expired ? 'text-danger' : ''}`}>
                      {expiryLabel(k)}
                    </td>
                    <td className="border-b border-line py-2 pr-2">{formatWhen(k.last_used_at)}</td>
                    <td className="border-b border-line py-2 text-right">
                      <Button
                        type="button"
                        variant="ghost"
                        disabled={busy}
                        onClick={() => void onRevoke(k.id)}
                      >
                        <Trash2 size={14} className="mr-2" />
                        Remove
                      </Button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {revokedKeys.length > 0 && (
          <p className="mt-3 text-xs text-muted">{revokedKeys.length} removed key(s) hidden from auth</p>
        )}
      </Panel>

      <Panel>
        <div className="flex items-center gap-2">
          <KeyRound size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">HRMS pull</h2>
        </div>
        <p className="mt-1 text-sm text-muted">Header: X-API-Key</p>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {[
            ['Punches', info?.endpoints.pull_all_punches.url || '—'],
            ['Live', info?.endpoints.pull_live_punches.url || '—'],
          ].map(([label, value]) => (
            <div key={label} className="grid gap-2 rounded-[10px] border border-line bg-panel-2 p-3">
              <span className="text-xs uppercase tracking-wide text-muted">{label}</span>
              <code className="break-all font-mono text-sm">{value}</code>
              <Button type="button" variant="ghost" className="w-fit" onClick={() => void copy(String(value))}>
                <Copy size={14} className="mr-2" />
                Copy
              </Button>
            </div>
          ))}
        </div>

        <h3 className="mb-2 mt-6 text-sm font-semibold">curl</h3>
        <pre className="overflow-x-auto rounded-[10px] border border-line bg-[#0b100e] p-3 font-mono text-xs text-[#d7ebe0] whitespace-pre-wrap break-all">
          {info?.examples.curl_all_punches || '…'}
        </pre>
        <div className="mt-2 flex flex-wrap gap-2">
          <Button type="button" onClick={() => void copy(info?.examples.curl_all_punches || '')}>
            <Copy size={14} className="mr-2" />
            Copy
          </Button>
          <Button type="button" variant="ghost" onClick={() => void testPull()}>
            <Play size={14} className="mr-2" />
            Test
          </Button>
        </div>

        <h3 className="mb-2 mt-6 text-sm font-semibold">JS</h3>
        <pre className="overflow-x-auto rounded-[10px] border border-line bg-[#0b100e] p-3 font-mono text-xs text-[#d7ebe0] whitespace-pre-wrap break-all">
          {info?.examples.javascript_fetch || '…'}
        </pre>
        <Button
          type="button"
          variant="ghost"
          className="mt-2"
          onClick={() => void copy(info?.examples.javascript_fetch || '')}
        >
          <Copy size={14} className="mr-2" />
          Copy
        </Button>

        <div className="mt-3">
          <Msg text={msg} ok={ok} />
        </div>
        {testJson && (
          <pre className="mt-3 max-h-64 overflow-auto rounded-[10px] border border-line bg-[#0b100e] p-3 font-mono text-xs text-muted whitespace-pre-wrap">
            {testJson}
          </pre>
        )}
      </Panel>
    </div>
  )
}
