export function reportRows(report) {
  const a = report.alert;
  return [
    ['Section', 'Field / UTC time', 'Value', 'Context'],
    ['Incident', a.id, a.status, a.deviceCode],
    ['Endpoint', a.hostname, a.employeeCode, a.departmentName],
    ['Window', a.windowStart, a.windowEnd, 'UTC'],
    ['Score', a.anomalyScore, a.severity, a.confidenceStatus],
    ['Model', a.modelVersion, report.decision?.policyId, a.detector],
    ...a.reasons.map(r => ['Reason', r.feature, r.observedValue, r.description]),
    ...report.events.map(e => ['Event', e.occurred_at, e.event_type, e.id]),
    ...report.history.map(h => ['Review', h.reviewed_at, h.status, [h.reviewer, h.note].filter(Boolean).join(' · ')]),
  ];
}

export function reportCsv(report) {
  function cell(value) {
    let text = String(value ?? '');
    if (/^[\s]*[=+@-]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  }
  return reportRows(report).map(row => row.map(cell).join(',')).join('\r\n');
}

export function printReport(report, target) {
  const doc = target.document;
  doc.title = 'Incident ' + report.alert.id;
  const heading = doc.createElement('h1');
  heading.textContent = 'SentinelGuard incident report';
  const style = doc.createElement('style');
  style.textContent = 'body{font:12px system-ui;margin:24px;color:#172438}table{border-collapse:collapse;width:100%}td,th{padding:6px;border:1px solid #aaa;text-align:left;overflow-wrap:anywhere}tr{break-inside:avoid}thead{display:table-header-group}@page{margin:15mm}';
  doc.head.append(style);
  const table = doc.createElement('table');
  const rows = reportRows(report);
  const header = table.createTHead().insertRow();
  for (const label of rows.shift()) header.appendChild(doc.createElement('th')).textContent = label;
  const body = table.createTBody();
  for (const fields of rows) {
    const row = body.insertRow();
    for (const value of fields) row.insertCell().textContent = value ?? '';
  }
  const print = doc.createElement('button');
  print.textContent = 'Print / Save PDF';
  print.onclick = () => target.print();
  style.textContent += '@media print{button{display:none}}';
  doc.body.replaceChildren(heading, print, table);
  target.focus();
}
