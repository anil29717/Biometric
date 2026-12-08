import { useCallback, useEffect, useMemo, useState } from 'react'
import { ClipboardList, MapPin } from 'lucide-react'
import { DevicesApi, PunchesApi, type Punch } from '../../api/client'
import { formatDate, formatTime, formatWhen } from '../../lib/format'
import { Badge, Field, Input, Msg, Panel } from '../../components/ui'

const REFRESH_MS = 5000

export function AttendanceTab() {
  const [items, setItems] = useState<Punch[]>([])
  const [total, setTotal] = useState(0)
  const [locations, setLocations] = useState<string[]>([])
  const [location, setLocation] = useState('')
  const [employee, setEmployee] = useState('')
  const [msg, setMsg] = useState('')
  const [ok, setOk] = useState(true)

  const loadLocations = useCallback(async () => {
    const data = await DevicesApi.list()
    const set = new Set<string>()
    for (const d of data.items) {
      if (d.location_name?.trim()) set.add(d.location_name.trim())
    }
    setLocations([...set].sort((a, b) => a.localeCompare(b)))
  }, [])

  const load = useCallback(async () => {
    const params = new URLSearchParams({ page_size: '200', page: '1' })
    if (location.trim()) params.set('location_name', location.trim())
    if (employee.trim()) params.set('employee_code', employee.trim())
    try {
      const data = await PunchesApi.all(params)
      setItems(data.items)
      setTotal(data.total)
      setOk(true)
      setMsg('')
    } catch (err) {
      setOk(false)
      setMsg(err instanceof Error ? err.message : 'Failed to load attendance')
    }
  }, [location, employee])

  useEffect(() => {
    void loadLocations().catch(() => {})
  }, [loadLocations])

  useEffect(() => {
    void load()
    const id = window.setInterval(() => void load(), REFRESH_MS)
    return () => window.clearInterval(id)
  }, [load])

  const subtitle = useMemo(() => {
    if (location) return `Location: ${location}`
    return 'All locations'
  }, [location])

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">
        All punches from Postgres (auto every 5s). HRMS API reads the same table — no manual
        machine pull needed for this list.
      </p>

      <Panel>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <ClipboardList size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">Attendance</h2>
          <Badge>{total}</Badge>
          <span className="text-xs text-muted">{subtitle} · 5s</span>
        </div>

        <div className="grid gap-3 md:grid-cols-3">
          <Field label="Location">
            <select
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              className="w-full rounded-lg border border-line bg-panel-2 px-3 py-2.5 text-ink outline-none focus:border-accent"
            >
              <option value="">All locations</option>
              {locations.map((loc) => (
                <option key={loc} value={loc}>
                  {loc}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Employee code">
            <Input
              value={employee}
              onChange={(e) => setEmployee(e.target.value)}
              placeholder="e.g. VPL5352"
            />
          </Field>
          <div className="flex items-end gap-2 text-xs text-muted">
            <MapPin size={14} />
            Filter applies to DB query
          </div>
        </div>

        <Msg text={msg} ok={ok} />

        <div className="mt-3 overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-muted">
                <th className="border-b border-line py-2 pr-2 font-medium">Employee</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Date</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Punch time</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Type</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Device</th>
                <th className="border-b border-line py-2 font-medium">Location</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-muted">
                    No attendance rows
                  </td>
                </tr>
              ) : (
                items.map((p) => (
                  <tr key={p.id}>
                    <td className="border-b border-line py-2 pr-2 font-medium">{p.employee_code}</td>
                    <td className="border-b border-line py-2 pr-2">{formatDate(p.punch_datetime)}</td>
                    <td className="border-b border-line py-2 pr-2">{formatTime(p.punch_datetime)}</td>
                    <td className="border-b border-line py-2 pr-2">{p.punch_type}</td>
                    <td className="border-b border-line py-2 pr-2 font-mono text-xs">
                      {p.device_serial || p.device_id}
                    </td>
                    <td className="border-b border-line py-2">{p.location_name || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {items[0]?.received_at && (
          <p className="mt-2 m-0 text-xs text-muted">
            Latest received {formatWhen(items[0].received_at)}
          </p>
        )}
      </Panel>
    </div>
  )
}
