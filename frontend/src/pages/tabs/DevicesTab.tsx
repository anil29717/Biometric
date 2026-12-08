import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  Download,
  Eye,
  History,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from 'lucide-react'
import { DevicesApi, PunchesApi, type Device, type Punch } from '../../api/client'
import { formatDate, formatTime, formatWhen } from '../../lib/format'
import { Badge, Button, Field, Input, Msg, Panel, StatusPill } from '../../components/ui'

const REFRESH_MS = 5000

type ModalMode = 'view' | 'edit' | 'history' | null

export function DevicesTab() {
  const [items, setItems] = useState<Device[]>([])
  const [total, setTotal] = useState(0)
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(true)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [modal, setModal] = useState<ModalMode>(null)
  const [selected, setSelected] = useState<Device | null>(null)
  const [history, setHistory] = useState<Punch[]>([])
  const [historyTotal, setHistoryTotal] = useState(0)
  const [form, setForm] = useState({
    serial_number: '',
    device_name: '',
    model: '',
    location_name: '',
  })
  const [editForm, setEditForm] = useState({
    device_name: '',
    model: '',
    location_name: '',
    notes: '',
    is_active: true,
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

  function openView(d: Device) {
    setSelected(d)
    setModal('view')
  }

  function openEdit(d: Device) {
    setSelected(d)
    setEditForm({
      device_name: d.device_name || '',
      model: d.model || '',
      location_name: d.location_name || '',
      notes: d.notes || '',
      is_active: d.is_active !== false,
    })
    setModal('edit')
  }

  async function openHistory(d: Device) {
    setSelected(d)
    setModal('history')
    setHistory([])
    try {
      const params = new URLSearchParams({
        page_size: '200',
        device_serial: d.serial_number,
      })
      const data = await PunchesApi.all(params)
      setHistory(data.items)
      setHistoryTotal(data.total)
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'History failed')
    }
  }

  async function saveEdit(e: FormEvent) {
    e.preventDefault()
    if (!selected) return
    setBusyId(selected.id)
    try {
      await DevicesApi.update(selected.id, {
        device_name: editForm.device_name.trim() || null,
        model: editForm.model.trim() || null,
        location_name: editForm.location_name.trim() || null,
        notes: editForm.notes.trim() || null,
        is_active: editForm.is_active,
      })
      setMsg(`Updated ${selected.serial_number}`)
      setOk(true)
      setModal(null)
      await load()
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Update failed')
    } finally {
      setBusyId(null)
    }
  }

  async function removeDevice(d: Device) {
    const okConfirm = window.confirm(
      `Delete device ${d.serial_number}?\nThis removes the device and related DB rows. Cannot undo.`,
    )
    if (!okConfirm) return
    setBusyId(d.id)
    try {
      await DevicesApi.remove(d.id)
      setMsg(`Deleted ${d.serial_number}`)
      setOk(true)
      if (selected?.id === d.id) setModal(null)
      await load()
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Delete failed')
    } finally {
      setBusyId(null)
    }
  }

  async function requestPrevious(d: Device) {
    setBusyId(d.id)
    setMsg('')
    setOk(true)
    try {
      await DevicesApi.enqueueCommand(d.id, 'DATA_QUERY')
      await DevicesApi.enqueueCommand(d.id, 'CHECK')
      setMsg(
        `Sync queued for ${d.serial_number}. Machine will push previous punches on next poll (~5s) into DB.`,
      )
      await load()
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Sync request failed')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">
        Status refreshes every 5s. Use actions to view, edit, delete, open punch history, or request
        previous punches from the machine (ADMS command — saved to DB automatically).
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
                autoComplete="off"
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
                placeholder="Mumbai / Delhi"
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
                <th className="border-b border-line py-2 pr-2 font-medium">Punches</th>
                <th className="border-b border-line py-2 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-muted">
                    No devices
                  </td>
                </tr>
              ) : (
                items.map((d) => (
                  <tr key={d.id}>
                    <td className="border-b border-line py-2 pr-2 font-mono font-medium">
                      {d.serial_number}
                    </td>
                    <td className="border-b border-line py-2 pr-2">{d.device_name || '—'}</td>
                    <td className="border-b border-line py-2 pr-2">{d.location_name || '—'}</td>
                    <td className="border-b border-line py-2 pr-2">
                      <StatusPill status={d.status} />
                    </td>
                    <td className="border-b border-line py-2 pr-2">{formatWhen(d.last_seen_at)}</td>
                    <td className="border-b border-line py-2 pr-2">{d.total_punches_received}</td>
                    <td className="border-b border-line py-2">
                      <div className="flex flex-wrap gap-1">
                        <Button
                          type="button"
                          variant="icon"
                          title="View"
                          aria-label={`View ${d.serial_number}`}
                          onClick={() => openView(d)}
                        >
                          <Eye size={14} />
                        </Button>
                        <Button
                          type="button"
                          variant="icon"
                          title="Edit"
                          aria-label={`Edit ${d.serial_number}`}
                          onClick={() => openEdit(d)}
                        >
                          <Pencil size={14} />
                        </Button>
                        <Button
                          type="button"
                          variant="icon"
                          title="Punch history"
                          aria-label={`History ${d.serial_number}`}
                          onClick={() => void openHistory(d)}
                        >
                          <History size={14} />
                        </Button>
                        <Button
                          type="button"
                          variant="icon"
                          title="Request previous punches"
                          aria-label={`Sync ${d.serial_number}`}
                          disabled={busyId === d.id}
                          onClick={() => void requestPrevious(d)}
                        >
                          <Download size={14} />
                        </Button>
                        <Button
                          type="button"
                          variant="icon"
                          title="Delete"
                          aria-label={`Delete ${d.serial_number}`}
                          className="hover:border-danger/50 hover:text-danger"
                          disabled={busyId === d.id}
                          onClick={() => void removeDevice(d)}
                        >
                          <Trash2 size={14} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      {modal && selected && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/60 p-4">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-[12px] border border-line bg-panel p-4 shadow-xl md:p-5">
            <div className="mb-3 flex items-start justify-between gap-2">
              <div>
                <h3 className="m-0 text-base font-semibold">
                  {modal === 'view' && 'Device details'}
                  {modal === 'edit' && 'Edit device'}
                  {modal === 'history' && 'Punch history'}
                </h3>
                <p className="m-0 mt-1 font-mono text-xs text-muted">{selected.serial_number}</p>
              </div>
              <Button type="button" variant="icon" aria-label="Close" onClick={() => setModal(null)}>
                <X size={14} />
              </Button>
            </div>

            {modal === 'view' && (
              <dl className="grid gap-2 text-sm">
                {[
                  ['Name', selected.device_name || '—'],
                  ['Model', selected.model || '—'],
                  ['Location', selected.location_name || '—'],
                  ['Status', selected.status],
                  ['Last seen', formatWhen(selected.last_seen_at)],
                  ['Punches', String(selected.total_punches_received)],
                  ['Registered', formatWhen(selected.registered_at)],
                  ['Active', selected.is_active === false ? 'No' : 'Yes'],
                ].map(([k, v]) => (
                  <div key={k} className="grid grid-cols-[100px_1fr] gap-2 border-b border-line py-2">
                    <dt className="text-muted">{k}</dt>
                    <dd className="m-0 text-ink">{v}</dd>
                  </div>
                ))}
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button type="button" onClick={() => openEdit(selected)}>
                    <Pencil size={14} className="mr-2" />
                    Edit
                  </Button>
                  <Button type="button" variant="ghost" onClick={() => void openHistory(selected)}>
                    <History size={14} className="mr-2" />
                    History
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={busyId === selected.id}
                    onClick={() => void requestPrevious(selected)}
                  >
                    <Download size={14} className="mr-2" />
                    Request previous
                  </Button>
                </div>
              </dl>
            )}

            {modal === 'edit' && (
              <form className="grid gap-3" onSubmit={saveEdit}>
                <Field label="Name">
                  <Input
                    value={editForm.device_name}
                    onChange={(e) => setEditForm((s) => ({ ...s, device_name: e.target.value }))}
                  />
                </Field>
                <Field label="Model">
                  <Input
                    value={editForm.model}
                    onChange={(e) => setEditForm((s) => ({ ...s, model: e.target.value }))}
                  />
                </Field>
                <Field label="Location">
                  <Input
                    value={editForm.location_name}
                    onChange={(e) => setEditForm((s) => ({ ...s, location_name: e.target.value }))}
                  />
                </Field>
                <Field label="Notes">
                  <Input
                    value={editForm.notes}
                    onChange={(e) => setEditForm((s) => ({ ...s, notes: e.target.value }))}
                  />
                </Field>
                <label className="flex items-center gap-2 text-sm text-muted">
                  <input
                    type="checkbox"
                    checked={editForm.is_active}
                    onChange={(e) => setEditForm((s) => ({ ...s, is_active: e.target.checked }))}
                  />
                  Active
                </label>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" disabled={busyId === selected.id}>
                    Save
                  </Button>
                  <Button type="button" variant="ghost" onClick={() => setModal(null)}>
                    Cancel
                  </Button>
                </div>
              </form>
            )}

            {modal === 'history' && (
              <div className="grid gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge>{historyTotal}</Badge>
                  <span className="text-xs text-muted">from DB</span>
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={busyId === selected.id}
                    onClick={() => void requestPrevious(selected)}
                  >
                    <Download size={14} className="mr-2" />
                    Request previous punches
                  </Button>
                </div>
                <div className="max-h-[50vh] overflow-auto">
                  <table className="w-full border-collapse text-sm">
                    <thead>
                      <tr className="text-left text-xs uppercase tracking-wide text-muted">
                        <th className="border-b border-line py-2 pr-2 font-medium">Employee</th>
                        <th className="border-b border-line py-2 pr-2 font-medium">Date</th>
                        <th className="border-b border-line py-2 font-medium">Time</th>
                      </tr>
                    </thead>
                    <tbody>
                      {history.length === 0 ? (
                        <tr>
                          <td colSpan={3} className="py-4 text-center text-muted">
                            No punches in DB yet
                          </td>
                        </tr>
                      ) : (
                        history.map((p) => (
                          <tr key={p.id}>
                            <td className="border-b border-line py-2 pr-2">{p.employee_code}</td>
                            <td className="border-b border-line py-2 pr-2">
                              {formatDate(p.punch_datetime)}
                            </td>
                            <td className="border-b border-line py-2">
                              {formatTime(p.punch_datetime)}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
