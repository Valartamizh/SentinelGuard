import { useEffect, useState } from 'react';
import { adminApi } from '../api/adminApi';

export default function AnalysisPolicyPage({ settings = false }) {
  const [data, setData] = useState(null);
  const [employee, setEmployee] = useState('');
  const [page, setPage] = useState(0);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let current = true;
    setData(null);
    setError('');
    Promise.all([adminApi.getPolicy(), settings ? [] : adminApi.getDecisions(employee, page),
      settings ? [] : adminApi.getEmployees()]).then(([policy, rows, people]) => {
      if (current) setData({policy, rows, people});
    }).catch(() => { if (current) setError('Could not load analysis data. Check backend and worker health.'); });
    return () => { current = false; };
  }, [employee, page, settings, refresh]);
  return <section className="space-y-4 p-5">
    <h1 className="text-2xl font-bold">{settings ? 'System settings' : 'LOUO peer analysis'}</h1>
    <button className="rounded border px-3 py-1" onClick={() => setRefresh(n => n + 1)}>Refresh</button>
    {error ? <p role="alert">{error}</p> : !data ? <p>Loading…</p> : settings ?
      <div className="sentinel-card p-4">
        <p className="mb-3">Effective worker configuration. Change these values in the deployment environment and restart the AI service.</p>
        <dl className="grid gap-2 sm:grid-cols-2">{Object.entries(data.policy).map(([label, value]) =>
          <div key={label}><dt className="text-sm text-[var(--text-muted)]">{label}</dt><dd>{String(value)}</dd></div>)}</dl>
      </div> : <>
        <p>Each comparison excludes the employee across all their devices. Expand a scored window to inspect its peer population and deviations.</p>
        <label htmlFor="peer-employee">Employee</label>{' '}
        <select id="peer-employee" className="max-w-full" value={employee} onChange={e => { setEmployee(e.target.value); setPage(0); }}>
          <option value="">All employees</option>{data.people.map(e => <option key={e.id} value={e.id}>{e.employeeCode}</option>)}
        </select>
        {!data.rows.length && <p>No scored windows for this selection.</p>}
        {data.rows.map(row => <details key={row.id} className="sentinel-card p-3">
          <summary className="cursor-pointer">{row.employeeCode} · {row.deviceCode} · {row.windowStart} UTC · Score {row.score} · {row.peer.status}</summary>
          <p className="my-2">{row.peer.peerCount} eligible peers · {row.peer.windowCount} observations · {row.peer.grouping}
            {' · '}{row.peer.periodStartUtc} to {row.peer.periodEndUtc} UTC</p>
          <p>Policy {row.policyId} · Model {row.modelVersion}</p>
          {!!row.peer.features.length && <div className="overflow-x-auto"><table className="w-full text-left text-sm">
            <thead><tr>{['Feature','Observed','Peer median','MAD','Robust z','Deviation'].map(h => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{row.peer.features.map(f => <tr key={f.feature}><td>{f.feature}</td><td>{f.observed}</td><td>{f.median}</td>
              <td>{f.mad}</td><td>{f.robustZ}</td><td>{f.unusual ? 'Unusual' : 'Within threshold'}</td></tr>)}</tbody>
          </table></div>}
        </details>)}
        <div className="flex gap-4"><button disabled={!page} onClick={() => setPage(n => n - 1)}>Previous</button>
          <span>Page {page + 1}</span><button disabled={data.rows.length < 20} onClick={() => setPage(n => n + 1)}>Next</button></div>
      </>}
  </section>;
}
