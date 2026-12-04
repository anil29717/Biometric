import { useEffect, useState } from 'react'
import { Copy, Server } from 'lucide-react'
import { SetupApi } from '../../api/client'
import { Button, Field, Input, Msg, Panel } from '../../components/ui'

const PUBLIC_URL_KEY = 'biometric_public_server_url'

type FieldRow = { label: string; value: string }

export function SetupTab() {
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(true)
  const [serverUrl, setServerUrl] = useState('—')
  const [host, setHost] = useState('—')
  const [port, setPort] = useState('—')
  const [httpsOn, setHttpsOn] = useState('—')
  const [override, setOverride] = useState(localStorage.getItem(PUBLIC_URL_KEY) || '')
  const [fields, setFields] = useState<FieldRow[]>([])
  const [steps, setSteps] = useState<string[]>([])

  async function load() {
    try {
      const info = (await SetupApi.connection()) as {
        server_url: string
        server_host: string
        server_port: number
        use_https: boolean
        machine_fields: FieldRow[]
        steps: string[]
      }
      let url = info.server_url
      let h = info.server_host
      let p = String(info.server_port)
      let https = info.use_https
      const saved = (localStorage.getItem(PUBLIC_URL_KEY) || '').trim()
      if (saved) {
        try {
          const parsed = new URL(saved)
          url = saved.replace(/\/$/, '')
          h = parsed.hostname
          p = parsed.port || (parsed.protocol === 'https:' ? '443' : '80')
          https = parsed.protocol === 'https:'
        } catch {
          setOk(false)
          setMsg('Invalid URL')
        }
      }
      setServerUrl(url)
      setHost(h || '—')
      setPort(p)
      setHttpsOn(https ? 'ON' : 'OFF')
      setFields(
        (info.machine_fields || []).map((f) => {
          let value = f.value
          if (f.label.includes('Server Address')) value = h || url
          if (f.label.includes('Server URL')) value = url
          if (f.label.includes('Server Port')) value = p
          if (f.label.includes('HTTPS')) value = https ? 'ON' : 'OFF'
          return { label: f.label, value }
        }),
      )
      setSteps(
        (info.steps || []).map((step, index) => {
          if (index === 3) return `Enter server host: ${h || url}`
          if (index === 4) return `Enter server port: ${p}`
          if (index === 5) return `Set HTTPS/SSL to ${https ? 'ON' : 'OFF'}`
          return step
        }),
      )
      setOk(true)
      setMsg('')
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Failed to load')
    }
  }

  useEffect(() => {
    void load()
  }, [])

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

  return (
    <Panel>
      <div className="flex items-center gap-2">
        <Server size={16} className="text-accent" />
        <h2 className="m-0 text-base font-semibold">Connection</h2>
      </div>
      <p className="mt-1 text-sm text-muted">Host + port only — not /iclock</p>

      <div className="mt-4 grid gap-3 md:grid-cols-2">
        {[
          ['URL', serverUrl],
          ['Host', host],
          ['Port', port],
          ['HTTPS', httpsOn],
        ].map(([label, value]) => (
          <div key={label} className="grid gap-2 rounded-[10px] border border-line bg-panel-2 p-3">
            <span className="text-xs uppercase tracking-wide text-muted">{label}</span>
            <code className="break-all font-mono text-sm text-ink">{value}</code>
            {label !== 'HTTPS' && (
              <Button type="button" variant="ghost" className="w-fit" onClick={() => void copy(String(value))}>
                <Copy size={14} className="mr-2" />
                Copy
              </Button>
            )}
          </div>
        ))}
      </div>

      <div className="mt-4">
        <Field label="Public URL">
          <div className="flex gap-2">
            <Input
              value={override}
              onChange={(e) => setOverride(e.target.value)}
              placeholder="https://attendance.example.com"
            />
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                const v = override.trim().replace(/\/$/, '')
                if (v) localStorage.setItem(PUBLIC_URL_KEY, v)
                else localStorage.removeItem(PUBLIC_URL_KEY)
                void load()
              }}
            >
              Apply
            </Button>
          </div>
        </Field>
      </div>

      <h3 className="mb-2 mt-6 text-sm font-semibold">Device fields</h3>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="text-left text-xs uppercase text-muted">
              <th className="border-b border-line py-2 pr-2 font-medium">Field</th>
              <th className="border-b border-line py-2 font-medium">Value</th>
            </tr>
          </thead>
          <tbody>
            {fields.map((f) => (
              <tr key={f.label}>
                <td className="border-b border-line py-2 pr-2">{f.label}</td>
                <td className="border-b border-line py-2 font-mono">{f.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3 className="mb-2 mt-6 text-sm font-semibold">Steps</h3>
      <ol className="m-0 list-decimal space-y-1 pl-5 text-sm leading-relaxed">
        {steps.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ol>
      <div className="mt-3">
        <Msg text={msg} ok={ok} />
      </div>
    </Panel>
  )
}
