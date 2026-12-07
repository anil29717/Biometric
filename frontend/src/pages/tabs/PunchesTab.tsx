import { useCallback, useEffect, useRef, useState } from 'react'
import { Database, Radio } from 'lucide-react'
import { PunchesApi, type Punch } from '../../api/client'
import { formatWhen } from '../../lib/format'
import { Badge, Field, Input, Msg, Panel } from '../../components/ui'

const LIVE_MS = 5000

export function PunchesTab() {
  const [live, setLive] = useState<Punch[]>([])
  const [liveTotal, setLiveTotal] = useState(0)
  const [all, setAll] = useState<Punch[]>([])
  const [allTotal, setAllTotal] = useState(0)
  const [liveMsg, setLiveMsg] = useState('')
  const [allMsg, setAllMsg] = useState('')
  const [liveOk, setLiveOk] = useState(true)
  const [allOk, setAllOk] = useState(true)
  const [filters, setFilters] = useState({
    employee_code: '',
    device_serial: '',
    start_date: '',
    end_date: '',
  })
  const known = useRef<Set<number>>(new Set())
  const [flashIds, setFlashIds] = useState<Set<number>>(new Set())

  const loadLive = useCallback(async (silent = false) => {
    try {
      const data = await PunchesApi.live()
      const next = new Set(data.items.map((p) => p.id))
      const arrived = data.items.filter((p) => !known.current.has(p.id)).map((p) => p.id)
      setFlashIds(new Set(arrived))
      known.current = next
      setLive(data.items)
      setLiveTotal(data.total)
      if (arrived.length && silent) {
        setLiveMsg(`${arrived.length} new`)
        setLiveOk(true)
      } else if (!silent) {
        setLiveMsg('')
      }
      setLiveOk(true)
    } catch (err) {
      setLiveOk(false)
      setLiveMsg(err instanceof Error ? err.message : 'Live feed failed')
    }
  }, [])

  const loadStored = useCallback(
    async (silent = false) => {
      const params = new URLSearchParams({ page_size: '200' })
      if (filters.employee_code.trim()) params.set('employee_code', filters.employee_code.trim())
      if (filters.device_serial.trim()) params.set('device_serial', filters.device_serial.trim())
      if (filters.start_date) params.set('start_date', new Date(filters.start_date).toISOString())
      if (filters.end_date) params.set('end_date', new Date(filters.end_date).toISOString())
      try {
        const data = await PunchesApi.all(params)
        setAll(data.items)
        setAllTotal(data.total)
        if (!silent) setAllMsg(`${data.total} in DB`)
        setAllOk(true)
      } catch (err) {
        setAllOk(false)
        setAllMsg(err instanceof Error ? err.message : 'DB load failed')
      }
    },
    [filters],
  )

  useEffect(() => {
    void loadLive(false)
    void loadStored(true)
    const id = window.setInterval(() => {
      void loadLive(true)
      void loadStored(true)
    }, LIVE_MS)
    return () => window.clearInterval(id)
  }, [loadLive, loadStored])

  return (
    <div className="grid gap-4">
      <p className="m-0 text-sm text-muted">
        Devices push attendance automatically (ADMS). Server saves every punch to Postgres. This
        page only reads the DB every 5s — no manual pull from the machine.
      </p>

      <Panel>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <Radio size={16} className="text-ok" />
          <h2 className="m-0 text-base font-semibold">Live</h2>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-ok/50 px-2 py-0.5 text-[11px] font-semibold tracking-wider text-ok">
            <span className="h-1.5 w-1.5 rounded-full bg-ok [animation:livePulse_1.4s_ease-out_infinite]" />
            LIVE
          </span>
          <Badge>{liveTotal}</Badge>
          <span className="text-xs text-muted">auto · 5s · from DB</span>
        </div>
        <Msg text={liveMsg} ok={liveOk} />
        <div className="mt-2 overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-muted">
                <th className="border-b border-line py-2 pr-2 font-medium">Received</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Employee</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Time</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Type</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Verify</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Device</th>
                <th className="border-b border-line py-2 font-medium">Location</th>
              </tr>
            </thead>
            <tbody>
              {live.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-muted">
                    Waiting for device pushes…
                  </td>
                </tr>
              ) : (
                live.map((p) => (
                  <tr key={p.id} className={flashIds.has(p.id) ? 'flash-new' : ''}>
                    <td className="border-b border-line py-2 pr-2">{formatWhen(p.received_at)}</td>
                    <td className="border-b border-line py-2 pr-2">{p.employee_code}</td>
                    <td className="border-b border-line py-2 pr-2">{formatWhen(p.punch_datetime)}</td>
                    <td className="border-b border-line py-2 pr-2">{p.punch_type}</td>
                    <td className="border-b border-line py-2 pr-2">{p.verification_type}</td>
                    <td className="border-b border-line py-2 pr-2 font-mono">{p.device_serial || p.device_id}</td>
                    <td className="border-b border-line py-2">{p.location_name || '—'}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      <Panel>
        <div className="flex flex-wrap items-center gap-2">
          <Database size={16} className="text-accent" />
          <h2 className="m-0 text-base font-semibold">All records</h2>
          <Badge>{allTotal}</Badge>
          <span className="text-xs text-muted">Postgres · auto every 5s · HRMS API reads same table</span>
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <Field label="Employee">
            <Input
              value={filters.employee_code}
              onChange={(e) => setFilters((s) => ({ ...s, employee_code: e.target.value }))}
            />
          </Field>
          <Field label="Device">
            <Input
              value={filters.device_serial}
              onChange={(e) => setFilters((s) => ({ ...s, device_serial: e.target.value }))}
            />
          </Field>
          <Field label="From">
            <Input
              type="datetime-local"
              value={filters.start_date}
              onChange={(e) => setFilters((s) => ({ ...s, start_date: e.target.value }))}
            />
          </Field>
          <Field label="To">
            <Input
              type="datetime-local"
              value={filters.end_date}
              onChange={(e) => setFilters((s) => ({ ...s, end_date: e.target.value }))}
            />
          </Field>
        </div>
        <Msg text={allMsg} ok={allOk} />
        <div className="mt-3 overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-muted">
                <th className="border-b border-line py-2 pr-2 font-medium">Employee</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Time</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Type</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Verify</th>
                <th className="border-b border-line py-2 pr-2 font-medium">Device</th>
                <th className="border-b border-line py-2 font-medium">Location</th>
              </tr>
            </thead>
            <tbody>
              {all.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-muted">
                    No rows in DB yet
                  </td>
                </tr>
              ) : (
                all.map((p) => (
                  <tr key={p.id}>
                    <td className="border-b border-line py-2 pr-2">{p.employee_code}</td>
                    <td className="border-b border-line py-2 pr-2">{formatWhen(p.punch_datetime)}</td>
                    <td className="border-b border-line py-2 pr-2">{p.punch_type}</td>
                    <td className="border-b border-line py-2 pr-2">{p.verification_type}</td>
                    <td className="border-b border-line py-2 pr-2 font-mono">{p.device_serial || p.device_id}</td>
                    <td className="border-b border-line py-2">{p.location_name || '—'}</td>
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
