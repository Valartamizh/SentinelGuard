import { useEffect, useState } from 'react';
import { adminApi } from '../api/adminApi';
import IncidentReview from '../components/IncidentReview';
import Modal from '../components/common/Modal';

export default function RiskPage() {
  const [rows, setRows] = useState(null);
  const [alert, setAlert] = useState(null);
  const [error, setError] = useState('');
  async function load() {
    setError('');
    try { setRows(await adminApi.getRiskQueue()); }
    catch { setError('Could not load the risk queue.'); }
  }
  useEffect(() => { load(); }, []);
  async function inspect(id) {
    try { setAlert(await adminApi.getAnomalyById(id)); }
    catch { setError('Could not load the supporting alert.'); }
  }
  return <div className="space-y-5 p-6">
    <h1 className="text-2xl font-bold">Employee risk review</h1>
    <p>Priority is the highest alert score from the last seven days with linked events. Dismissed alerts are excluded.
      The score describes observed activity and cannot establish intent.</p>
    <button className="rounded border px-3 py-1" onClick={load}>Refresh queue</button>
    {error && <p role="alert">{error}</p>}
    {rows === null ? <p>Loading…</p> : !rows.length ? <p>No qualifying alerts in the last seven days.</p> :
      <div className="overflow-x-auto"><table className="w-full text-left"><thead><tr>
        {['Employee', 'Priority / 100', 'Distinct windows', 'History', 'Evidence'].map(label => <th key={label}>{label}</th>)}
      </tr></thead><tbody>{rows.map(row => <tr key={row.employeeId}>
        <td>{row.employeeName} ({row.employeeCode})</td><td>{row.score}</td><td>{row.windows}</td><td>{row.confidenceStatus}</td>
        <td><button className="underline" onClick={() => inspect(row.alertId)}>Inspect alert</button></td>
      </tr>)}</tbody></table></div>}
    <Modal isOpen={!!alert} onClose={() => setAlert(null)} title="Supporting alert">
      {alert && <div className="space-y-3">
        <p>{alert.hostname} · {alert.windowStart} UTC · {alert.eventCount} events</p>
        {alert.reasons.map((r, i) => <p key={i}>{r.description}</p>)}
        <IncidentReview alert={alert} onReviewed={updated => { setAlert(updated); load(); }} />
      </div>}
    </Modal>
  </div>;
}
