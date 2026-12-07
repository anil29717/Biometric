import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Plus, RefreshCw } from 'lucide-react'
import { DevicesApi, type Device } from '../../api/client'
import { formatWhen } from '../../lib/format'
import { Badge, Button, Field, Input, Msg, Panel, StatusPill } from '../../components/ui'

const REFRESH_MS = 5000

export function DevicesTab() {
  const [items, setItems] = useState<Device[]>([])
  const [total, setTotal] = useState(0)
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(true)
  const [form, setForm] = useState({
    serial_number: '',
    device_name: '',
    model: '',
    location_name: '',
  })

  const load = useCallback(async () => {
    const data = await DevicesApi.list()
    setItems(data.items)
    setTotal(data.total)
  }, [])

  useEffect(() => {
    void load().catch((err) => {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Failed to load devices')
    })
    const id = window.setInterval(() => {
      void load().catch(() => {})
    }, REFRESH_MS)
    return () => window.clearInterval(id)
  }, [load])

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setMsg('')
    setOk(true)
    try {
      const created = await DevicesApi.create({
        serial_number: form.serial_number.trim(),
        device_name: form.device_name.trim() || null,
        model: form.model.trim() || null,
        location_name: form.location_name.trim() || null,
        protocol: 'adms',
        is_active: true,
      })
      setMsg(`Registered ${created.serial_number}`)
      setForm({ serial_number: '', device_name: '', model: '', location_name: '' })
      await load()
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Failed')
    }
  }

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">
        Status refreshes every 5s. Devices push punches themselves; the API never dials the
        machine. After first contact, status stays ONLINE (use Last seen for freshness).
      </p>

      <Panel>
        <div className="flex items-center gap-2">
          <Plus size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">Add device</h2>
        </div>
        <form className="mt-4 grid gap-3" onSubmit={onSubmit}>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Serial *">
              <Input
                required
                value={form.serial_number}
                onChange={(e) => setForm((s) => ({ ...s, serial_number: e.target.value }))}
                placeholder="CKJG123456789"
              />
            </Field>
            <Field label="Name">
              <Input
                value={form.device_name}
                onChange={(e) => setForm((s) => ({ ...s, device_name: e.target.value }))}
              />
            </Field>
            <Field label="Model">
              <Input
                value={form.model}
                onChange={(e) => setForm((s) => ({ ...s, model: e.target.value }))}
                placeholder="K40 Pro"
              />
            </Field>
            <Field label="Location">
              <Input
                value={form.location_name}
                onChange={(e) => setForm((s) => ({ ...s, location_name: e.target.value }))}
              />
            </Field>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="submit">
              <Plus size={14} className="mr-2" />
              Register
            </Button>
            <Button type="button" variant="ghost" onClick={() => void load()}>
              <RefreshCw size={14} className="mr-2" />
              Refresh
            </Button>
          </div>
          <Msg text={msg} ok={ok} />
        </form>
      </Panel>

      <Panel>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <h2 className="m-0 text-base font-semibold">Registered</h2>
          <Badge>{total}</Badge>
          <span className="text-xs text-muted">auto · 5s</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-muted">
                <th className="border-b border-line py-2 pr-2 font-medium">Serial</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Name</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Location</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Status</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Last seen</th>
                <th className="border-b border-line py-2 font-medium">Punches</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-muted">
                    No devices
                  </td>
                </tr>
              ) : (
                items.map((d) => (
                  <tr key={d.id}>
                    <td className="border-b border-line py-2 pr-2 font-mono font-medium">{d.serial_number}</td>
                    <td className="border-b border-line py-2 pr-2">{d.device_name || '—'}</td>
                    <td className="border-b border-line py-2 pr-2">{d.location_name || '—'}</td>
                    <td className="border-b border-line py-2 pr-2">
                      <StatusPill status={d.status} />
                    </td>
                    <td className="border-b border-line py-2 pr-2">{formatWhen(d.last_seen_at)}</td>
                    <td className="border-b border-line py-2">{d.total_punches_received}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  )
}
