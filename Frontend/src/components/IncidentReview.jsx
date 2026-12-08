import { useState } from 'react';
import { adminApi } from '../api/adminApi';
import { reportCsv, printReport } from './incidentExport';

export default function IncidentReview({ alert, onReviewed }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [note, setNote] = useState('');
  const [history, setHistory] = useState(null);
  const actions = alert.status === 'OPEN' ? ['INVESTIGATING']
    : alert.status === 'INVESTIGATING' ? ['CONFIRMED', 'DISMISSED'] : [];

  async function act(status, format = 'json') {
    setBusy(true);
    setError('');
    const target = format === 'print' ? window.open('', '_blank') : null;
    try {
      if (status) {
        onReviewed(await adminApi.reviewAlert(alert.id, alert.status, status, note));
        setNote('');
        setHistory(null);
      } else {
        const report = await adminApi.getAlertReport(alert.id);
        if (format === 'history') { setHistory(report.history); return; }
        if (format === 'print') {
          if (!target) throw new Error('Allow the print window to open.');
          target.opener = null;
          printReport(report, target);
          return;
        }
        const csv = format === 'csv';
        const file = URL.createObjectURL(new Blob([csv ? reportCsv(report) : JSON.stringify(report, null, 2)],
          { type: csv ? 'text/csv;charset=utf-8' : 'application/json' }));
        const link = document.createElement('a');
        link.href = file;
        link.download = `incident-${alert.id}.${format}`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(file), 1000);
      }
    } catch (err) {
      target?.close();
      setError(err.response?.data?.detail || err.message || 'The review request failed.');
    } finally {
      setBusy(false);
    }
  }

  return <section aria-label="Incident review" className="space-y-2">
    <h4 className="text-sm font-bold">Incident review · {alert.status}</h4>
    {!!actions.length && <label className="block">Investigation note
      <textarea value={note} maxLength={1000} onChange={e => setNote(e.target.value)}
        placeholder="Record the finding. Omit credentials and private content." className="block w-full rounded border p-2" />
    </label>}
    <div className="flex flex-wrap gap-2">
      {actions.map(status => <button className="rounded border px-3 py-2" key={status}
        disabled={busy} onClick={() => act(status)}>
        {{ INVESTIGATING: 'Start investigation', CONFIRMED: 'Confirm finding', DISMISSED: 'Dismiss finding' }[status]}
      </button>)}
      <button className="rounded border px-3 py-2" disabled={busy} onClick={() => act(null)}>Download report</button>
      <button className="rounded border px-3 py-2" disabled={busy} onClick={() => act(null, 'csv')}>Export CSV</button>
      <button className="rounded border px-3 py-2" disabled={busy} onClick={() => act(null, 'print')}>Print / Save PDF</button>
      <button className="rounded border px-3 py-2" disabled={busy} onClick={() => act(null, 'history')}>Review history</button>
    </div>
    {history && (history.length ? <ol>{history.map((h,i) => <li key={i}>{h.reviewed_at} · {h.reviewer} · {h.status} · {h.note}</li>)}</ol>
      : <p>No review actions yet.</p>)}
    {error && <p role="alert">{error}</p>}
  </section>;
}
