import { useState, useEffect } from 'react';
import {
  BrainCircuit,
  ShieldAlert,
  Activity,
  Laptop,
  Users,
  RefreshCw,
  Search,
  Filter,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Eye,
  Sliders,
  Database,
  Cpu,
  Clock,
  ChevronRight,
  TrendingUp,
  HardDrive,
  Clipboard,
  Tv,
  Calendar,
  Sparkles,
  Info
} from 'lucide-react';
import { adminApi } from '../api/adminApi';
import MetricCard from '../components/common/MetricCard';
import Modal from '../components/common/Modal';
import IncidentReview from '../components/IncidentReview';
import LoadingSkeleton from '../components/common/LoadingSkeleton';
import EmptyState from '../components/common/EmptyState';

export default function AiAnalyticsPage({ entry = 'ai' }) {
  const [activeTab, setActiveTab] = useState(entry === 'ai' ? 'overview' : 'anomalies');

  // Global AI Status
  const [status, setStatus] = useState(null);
  const [loadingStatus, setLoadingStatus] = useState(true);

  // Anomalies State
  const [anomalies, setAnomalies] = useState([]);
  const [totalAnomalies, setTotalAnomalies] = useState(0);
  const [loadingAnomalies, setLoadingAnomalies] = useState(false);
  const [page, setPage] = useState(0);
  const [size] = useState(20);
  const [filterSeverity, setFilterSeverity] = useState('');
  const [filterClass, setFilterClass] = useState('');
  const [filterDetector, setFilterDetector] = useState('');
  const [minScore, setMinScore] = useState(0);
  const [query, setQuery] = useState({});
  const [alertError, setAlertError] = useState('');
  const changeFilter = (name, value) => { setQuery(prev => ({...prev, [name]: value || undefined})); setPage(0); };
  const [selectedAnomaly, setSelectedAnomaly] = useState(null);
  const [anomalyEvents, setAnomalyEvents] = useState([]);
  const [loadingAnomalyEvents, setLoadingAnomalyEvents] = useState(false);

  // Device & Employee Behavior
  const [devices, setDevices] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState('');
  const [deviceBehavior, setDeviceBehavior] = useState(null);
  const [loadingDeviceBehavior, setLoadingDeviceBehavior] = useState(false);
  const [selectedEmployeeId, setSelectedEmployeeId] = useState('');
  const [employeeBehavior, setEmployeeBehavior] = useState(null);
  const [loadingEmployeeBehavior, setLoadingEmployeeBehavior] = useState(false);

  // AI Models
  const [models, setModels] = useState([]);
  const [loadingModels, setLoadingModels] = useState(false);

  // Training & Batch Inference Modals
  const [trainModalOpen, setTrainModalOpen] = useState(false);
  const [training, setTraining] = useState(false);
  const [trainResult, setTrainResult] = useState(null);
  const [batchAnalyzing, setBatchAnalyzing] = useState(false);
  const [batchResult, setBatchResult] = useState(null);

  // Load Status and Initial Data
  useEffect(() => {
    fetchAiStatus();
    loadDevicesAndEmployees();
  }, []);

  // Tab-based fetching
  useEffect(() => {
    if (activeTab === 'anomalies') {
      fetchAnomalies();
    } else if (activeTab === 'models') {
      fetchModels();
    } else if (activeTab === 'devices' && selectedDeviceId) {
      fetchDeviceBehavior(selectedDeviceId);
    } else if (activeTab === 'employees' && selectedEmployeeId) {
      fetchEmployeeBehavior(selectedEmployeeId);
    }
  }, [activeTab, page, filterSeverity, filterClass, filterDetector, minScore, query]);

  const fetchAiStatus = async () => {
    setLoadingStatus(true);
    try {
      const data = await adminApi.getAiStatus();
      setStatus(data);
    } catch (err) {
      console.error('Failed to load AI status:', err);
    } finally {
      setLoadingStatus(false);
    }
  };

  const loadDevicesAndEmployees = async () => {
    try {
      const [devList, empList] = await Promise.all([
        adminApi.getDevices(),
        adminApi.getEmployees()
      ]);
      setDevices(devList || []);
      setEmployees(empList || []);
      if (devList && devList.length > 0) {
        setSelectedDeviceId(devList[0].id);
      }
      if (empList && empList.length > 0) {
        setSelectedEmployeeId(empList[0].id);
      }
    } catch (err) {
      console.error('Failed to load entities:', err);
    }
  };

  const fetchAnomalies = async () => {
    setLoadingAnomalies(true);
    setAlertError('');
    try {
      const params = {
        ...query,
        page,
        size,
        minScore: minScore > 0 ? minScore : undefined,
        classification: filterClass || undefined,
        severity: filterSeverity || undefined,
        detector: filterDetector || undefined
      };
      const res = await adminApi.getAnomalies(params);
      setAnomalies(res.content || []);
      setTotalAnomalies(res.totalElements || 0);
    } catch (err) {
      console.error('Failed to load anomalies:', err);
      setAlertError('Could not load matching alerts. Check the date range or refresh.');
    } finally {
      setLoadingAnomalies(false);
    }
  };

  const fetchModels = async () => {
    setLoadingModels(true);
    try {
      const data = await adminApi.getAiModels();
      setModels(data || []);
    } catch (err) {
      console.error('Failed to load AI models:', err);
    } finally {
      setLoadingModels(false);
    }
  };

  const fetchDeviceBehavior = async (id) => {
    setLoadingDeviceBehavior(true);
    try {
      const data = await adminApi.getDeviceBehavior(id);
      setDeviceBehavior(data);
    } catch (err) {
      console.error('Failed to load device behavior:', err);
      setDeviceBehavior(null);
    } finally {
      setLoadingDeviceBehavior(false);
    }
  };

  const fetchEmployeeBehavior = async (id) => {
    setLoadingEmployeeBehavior(true);
    try {
      const data = await adminApi.getEmployeeBehavior(id);
      setEmployeeBehavior(data);
    } catch (err) {
      console.error('Failed to load employee behavior:', err);
      setEmployeeBehavior(null);
    } finally {
      setLoadingEmployeeBehavior(false);
    }
  };

  const inspectAnomaly = async (anomaly) => {
    setSelectedAnomaly(anomaly);
    setLoadingAnomalyEvents(true);
    try {
      const events = await adminApi.getAnomalyEvents(anomaly.id, 50);
      setAnomalyEvents(events || []);
    } catch (err) {
      console.error('Failed to load supporting events:', err);
      setAnomalyEvents([]);
    } finally {
      setLoadingAnomalyEvents(false);
    }
  };

  const handleTrainModel = async (forceRetrain = false) => {
    setTraining(true);
    setTrainResult(null);
    try {
      const res = await adminApi.trainAiModel({ forceRetrain, windowSizeMinutes: 15 });
      setTrainResult(res);
      fetchAiStatus();
      if (activeTab === 'models') fetchModels();
    } catch (err) {
      setTrainResult({ status: 'FAILED', message: err.message });
    } finally {
      setTraining(false);
    }
  };

  const handleBatchAnalysis = async () => {
    setBatchAnalyzing(true);
    setBatchResult(null);
    try {
      const res = await adminApi.triggerAiBatchAnalysis(200);
      setBatchResult(res);
      fetchAiStatus();
      if (activeTab === 'anomalies') fetchAnomalies();
    } catch (err) {
      setBatchResult({ status: 'FAILED', error: err.message });
    } finally {
      setBatchAnalyzing(false);
    }
  };

  const getScoreColor = (score) => {
    if (score >= 80) return 'var(--status-critical)';
    if (score >= 60) return 'var(--status-warning)';
    return 'var(--status-success)';
  };

  const getSeverityBadge = (severity) => {
    const s = String(severity).toUpperCase();
    if (s === 'CRITICAL' || s === 'HIGH') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-red-500/10 text-red-500 border border-red-500/20">
          <AlertTriangle className="w-3.5 h-3.5" />
          {s}
        </span>
      );
    }
    if (s === 'MEDIUM') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-amber-500/10 text-amber-500 border border-amber-500/20">
          <AlertTriangle className="w-3.5 h-3.5" />
          MEDIUM
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
        <CheckCircle2 className="w-3.5 h-3.5" />
        {s || 'INFO'}
      </span>
    );
  };

  const getClassificationBadge = (cls) => {
    const c = String(cls).toUpperCase();
    if (c === 'ANOMALOUS') {
      return <span className="px-2 py-0.5 rounded text-xs font-bold bg-red-500/15 text-red-400 border border-red-500/30">ANOMALOUS</span>;
    }
    if (c === 'SUSPICIOUS') {
      return <span className="px-2 py-0.5 rounded text-xs font-bold bg-amber-500/15 text-amber-400 border border-amber-500/30">SUSPICIOUS</span>;
    }
    return <span className="px-2 py-0.5 rounded text-xs font-bold bg-slate-500/15 text-slate-400 border border-slate-500/30">NORMAL</span>;
  };

  const getConfidenceBadge = (conf) => {
    const c = String(conf).toUpperCase();
    if (c === 'SUFFICIENT_DATA' || c === 'ACTIVE') {
      return <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">Sufficient Baseline</span>;
    }
    if (c === 'LIMITED_HISTORY') {
      return <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">Limited History</span>;
    }
    return <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-rose-500/10 text-rose-400 border border-rose-500/20">Insufficient Data</span>;
  };

  return (
    <div className="flex-1 flex flex-col p-6 max-w-7xl mx-auto w-full space-y-6">
      {/* ── Page Header ── */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[var(--border-color)]">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-[var(--accent-subtle)] border border-[var(--accent-border)] text-[var(--accent-primary)]">
              <BrainCircuit className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
                {{ ai: 'AI Behavioral Analytics & Insider Threat Detection', alerts: 'Behavioral alerts', reports: 'Incident reports' }[entry]}
              </h1>
              <p className="text-sm text-[var(--text-secondary)] mt-0.5">
                {entry === 'reports' ? 'Inspect an alert to download its evidence and review history.' :
                  'Statistical baselines, anomaly scores and supporting endpoint events'}
              </p>
            </div>
          </div>
        </div>

        {/* Global Action Buttons */}
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            onClick={handleBatchAnalysis}
            disabled={batchAnalyzing}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold border border-[var(--border-color)] bg-[var(--bg-card)] text-[var(--text-primary)] hover:bg-[var(--bg-elevated)] transition-all cursor-pointer shadow-xs disabled:opacity-50"
          >
            <Activity className={`w-4 h-4 text-[var(--accent-primary)] ${batchAnalyzing ? 'animate-spin' : ''}`} />
            {batchAnalyzing ? 'Analyzing Windows...' : 'Run Batch Analysis'}
          </button>

          <button
            onClick={() => setTrainModalOpen(true)}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-white hover:bg-[var(--accent-hover)] transition-all cursor-pointer shadow-sm"
          >
            <Sparkles className="w-4 h-4" />
            Retrain AI Model
          </button>
        </div>
      </div>

      {/* ── Sub Navigation Tabs ── */}
      <div className="flex items-center gap-1 border-b border-[var(--border-color)] overflow-x-auto pb-px">
        {[
          { id: 'overview', label: 'AI Overview', icon: BrainCircuit },
          { id: 'anomalies', label: 'Anomaly Explorer', icon: ShieldAlert, badge: totalAnomalies > 0 ? totalAnomalies : null },
          { id: 'employees', label: 'Employee Behavior', icon: Users },
          { id: 'devices', label: 'Device Behavior', icon: Laptop },
          { id: 'models', label: 'Model Management', icon: Cpu },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`
                flex items-center gap-2 px-4 py-2.5 text-xs font-semibold border-b-2 transition-all cursor-pointer whitespace-nowrap
                ${isActive
                  ? 'border-[var(--accent-primary)] text-[var(--accent-primary)] bg-[var(--accent-subtle)]/40 rounded-t-md'
                  : 'border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:border-[var(--border-strong)]'
                }
              `}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
              {tab.badge && (
                <span className="ml-1 px-1.5 py-0.5 text-[10px] rounded-full bg-red-500/20 text-red-400 font-bold">
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* ── Batch Result Alert ── */}
      {batchResult?.status === 'FAILED' && <p role="alert">Batch analysis failed. {batchResult.error}</p>}
      {batchResult?.status === 'COMPLETED' && (
        <div className="p-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 flex items-center justify-between text-xs animate-fade-in-up">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
            <span>
              Batch Analysis Complete: Evaluated <strong>{batchResult.analyzedWindows}</strong> observation windows.
              Identified <strong>{batchResult.anomaliesDetected}</strong> anomalous/suspicious patterns.
            </span>
          </div>
          <button onClick={() => setBatchResult(null)} className="text-emerald-400/80 hover:text-emerald-300 cursor-pointer">
            Dismiss
          </button>
        </div>
      )}

      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {/* ── VIEW 1: AI OVERVIEW ──────────────────────────────────────────────── */}
      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'overview' && (
        <div className="space-y-6 animate-fade-in">
          {/* Status Metric Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard
              title="AI Engine Status"
              value={status?.status || (loadingStatus ? 'Checking...' : 'READY')}
              icon={BrainCircuit}
              description={status?.activeModelVersion ? `Active: ${status.activeModelVersion}` : 'Model trained & operational'}
              loading={loadingStatus}
              statusColor={status?.status === 'READY' ? 'var(--status-success)' : 'var(--status-warning)'}
            />

            <MetricCard
              title="Analyzed Windows"
              value={status?.totalAnalyzedWindows?.toLocaleString() || '0'}
              icon={Clock}
              description="15-min aggregated telemetry windows"
              loading={loadingStatus}
            />

            <MetricCard
              title="Anomalies Detected"
              value={status?.totalAnomalies?.toLocaleString() || '0'}
              icon={ShieldAlert}
              description="Statistically abnormal behavior patterns"
              loading={loadingStatus}
              statusColor={status?.totalAnomalies > 0 ? 'var(--status-warning)' : 'var(--status-success)'}
            />

            <MetricCard
              title="Baseline Coverage"
              value={`${status?.devicesSufficientHistory || 0} / ${(status?.devicesSufficientHistory || 0) + (status?.devicesAwaitingBaseline || 0)}`}
              icon={Laptop}
              description={`${status?.devicesAwaitingBaseline || 0} devices awaiting sufficient data`}
              loading={loadingStatus}
            />
          </div>

          {/* Operational & Architectural Cards */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Algorithm & Pipeline Card */}
            <div className="sentinel-card p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2.5 mb-3">
                  <div className="p-2 rounded-lg bg-[var(--accent-subtle)] text-[var(--accent-primary)]">
                    <Sliders className="w-5 h-5" />
                  </div>
                  <h3 className="text-sm font-bold text-[var(--text-primary)]">Active AI Pipeline</h3>
                </div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed mb-4">
                  Multi-tier anomaly detection combining non-linear Isolation Forest telemetry clustering with robust statistical baseline profiling (Median, IQR, MAD).
                </p>

                <div className="space-y-2.5 text-xs">
                  <div className="flex justify-between py-1.5 border-b border-[var(--border-subtle)]">
                    <span className="text-[var(--text-muted)]">Algorithm</span>
                    <span className="font-mono font-medium text-[var(--text-primary)]">{status?.algorithm || 'ISOLATION_FOREST'}</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-[var(--border-subtle)]">
                    <span className="text-[var(--text-muted)]">Feature Schema</span>
                    <span className="font-mono font-medium text-[var(--text-primary)]">{status?.featureSchemaVersion || 'v1.0'} (18 Features)</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-[var(--border-subtle)]">
                    <span className="text-[var(--text-muted)]">Aggregation Window</span>
                    <span className="font-mono font-medium text-[var(--text-primary)]">15 Minutes (Aligned UTC)</span>
                  </div>
                  <div className="flex justify-between py-1.5">
                    <span className="text-[var(--text-muted)]">Score Calibration</span>
                    <span className="font-mono font-medium text-[var(--text-primary)]">0 – 100 Calibrated Risk</span>
                  </div>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-[var(--border-color)]">
                <button
                  onClick={() => setActiveTab('anomalies')}
                  className="w-full py-2 px-3 rounded-lg text-xs font-semibold bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)] text-[var(--text-primary)] flex items-center justify-center gap-2 transition-all cursor-pointer"
                >
                  Explore Anomalies
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Telemetry Feature Spectrum Card */}
            <div className="sentinel-card p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2.5 mb-3">
                  <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-400">
                    <Activity className="w-5 h-5" />
                  </div>
                  <h3 className="text-sm font-bold text-[var(--text-primary)]">Feature Spectrum</h3>
                </div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed mb-4">
                  Telemetry vectors aggregated from real-time endpoint lifecycle events without compromising user privacy.
                </p>

                <div className="space-y-3">
                  {[
                    { label: 'Process Lifecycle', desc: 'Execution bursts, unusual starts, process rate per minute', icon: Cpu, color: 'text-blue-400' },
                    { label: 'USB Mass Storage', desc: 'Removable media connect/disconnect and volume changes', icon: HardDrive, color: 'text-amber-400' },
                    { label: 'Privacy Clipboard', desc: 'Sequence number modification velocity & format categories', icon: Clipboard, color: 'text-purple-400' },
                    { label: 'Screen Applications', desc: 'Presence of OBS, Camtasia, Zoom, Teams collaboration apps', icon: Tv, color: 'text-emerald-400' }
                  ].map((item, idx) => {
                    const FeatIcon = item.icon;
                    return (
                      <div key={idx} className="flex items-start gap-3 p-2 rounded-lg bg-[var(--bg-elevated)]/50">
                        <FeatIcon className={`w-4 h-4 mt-0.5 flex-shrink-0 ${item.color}`} />
                        <div>
                          <div className="text-xs font-semibold text-[var(--text-primary)]">{item.label}</div>
                          <div className="text-[11px] text-[var(--text-muted)] leading-tight">{item.desc}</div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Privacy & Ethical Standards Card */}
            <div className="sentinel-card p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2.5 mb-3">
                  <div className="p-2 rounded-lg bg-purple-500/10 text-purple-400">
                    <Info className="w-5 h-5" />
                  </div>
                  <h3 className="text-sm font-bold text-[var(--text-primary)]">Privacy Guarantees</h3>
                </div>
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed mb-4">
                  SentinelGuard is designed for authorized enterprise security monitoring and adheres to zero-invasive privacy protections:
                </p>

                <div className="space-y-2 text-xs text-[var(--text-secondary)]">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                    <span><strong>Zero Clipboard Reading</strong> (sequence counts only)</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                    <span><strong>Zero Screenshots</strong> or screen frame captures</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                    <span><strong>Zero Keystroke Logging</strong> or personal text collection</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0" />
                    <span><strong>Zero Command-Line</strong> argument credential capture</span>
                  </div>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-[var(--border-color)]">
                <div className="text-[11px] text-[var(--text-muted)] italic">
                  Anomalies represent statistical divergence from baselines, not confirmation of malicious intent.
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {/* ── VIEW 2: ANOMALY EXPLORER ─────────────────────────────────────────── */}
      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'anomalies' && (
        <div className="space-y-4 animate-fade-in">
          {/* Filters Bar */}
          <div className="sentinel-card p-4 flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-3 flex-wrap flex-1">
              {/* Severity Filter */}
              <label>Status <select value={query.status || ''} onChange={e => changeFilter('status',e.target.value)}>
                <option value="">All</option>{['OPEN','INVESTIGATING','CONFIRMED','DISMISSED'].map(s => <option key={s}>{s}</option>)}
              </select></label>
              <label>Endpoint <select value={query.deviceId || ''} onChange={e => changeFilter('deviceId',e.target.value)}>
                <option value="">All</option>{devices.map(d => <option key={d.id} value={d.id}>{d.deviceCode}</option>)}
              </select></label>
              <label>From (UTC) <input type="datetime-local" onChange={e => changeFilter('startDate',e.target.value)} /></label>
              <label>Through (UTC) <input type="datetime-local" onChange={e => changeFilter('endDate',e.target.value)} /></label>
              <div className="flex items-center gap-1.5">
                <span className="text-[var(--text-muted)] font-medium">Severity:</span>
                <select
                  value={filterSeverity}
                  onChange={(e) => { setFilterSeverity(e.target.value); setPage(0); }}
                  className="px-2.5 py-1.5 rounded-lg border border-[var(--border-color)] bg-[var(--bg-main)] text-[var(--text-primary)] cursor-pointer"
                >
                  <option value="">All Severities</option>
                  <option value="CRITICAL">Critical</option>
                  <option value="HIGH">High</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="LOW">Low</option>
                </select>
              </div>

              {/* Classification Filter */}
              <div className="flex items-center gap-1.5">
                <span className="text-[var(--text-muted)] font-medium">Classification:</span>
                <select
                  value={filterClass}
                  onChange={(e) => { setFilterClass(e.target.value); setPage(0); }}
                  className="px-2.5 py-1.5 rounded-lg border border-[var(--border-color)] bg-[var(--bg-main)] text-[var(--text-primary)] cursor-pointer"
                >
                  <option value="">All Classes</option>
                  <option value="ANOMALOUS">Anomalous</option>
                  <option value="SUSPICIOUS">Suspicious</option>
                  <option value="NORMAL">Normal</option>
                </select>
              </div>

              {/* Detector Filter */}
              <div className="flex items-center gap-1.5">
                <span className="text-[var(--text-muted)] font-medium">Detector:</span>
                <select
                  value={filterDetector}
                  onChange={(e) => { setFilterDetector(e.target.value); setPage(0); }}
                  className="px-2.5 py-1.5 rounded-lg border border-[var(--border-color)] bg-[var(--bg-main)] text-[var(--text-primary)] cursor-pointer"
                >
                  <option value="">All Detectors</option>
                  <option value="ISOLATION_FOREST">Isolation Forest</option>
                  <option value="BEHAVIORAL_RULE">Behavioral Rules</option>
                  <option value="HYBRID">Hybrid (ML + Rules)</option>
                  <option value="STATISTICAL_BASELINE">Statistical Baseline</option>
                </select>
              </div>

              {/* Min Score Slider */}
              <div className="flex items-center gap-2 pl-2">
                <span className="text-[var(--text-muted)] font-medium">Min Score:</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  step="5"
                  value={minScore}
                  onChange={(e) => { setMinScore(Number(e.target.value)); setPage(0); }}
                  className="w-24 cursor-pointer accent-[var(--accent-primary)]"
                />
                <span className="font-mono font-semibold text-[var(--text-primary)] w-8">{minScore}</span>
              </div>
            </div>

            <button
              onClick={fetchAnomalies}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[var(--border-color)] bg-[var(--bg-elevated)] hover:bg-[var(--bg-hover)] text-[var(--text-primary)] transition-all cursor-pointer self-end md:self-auto"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>
          </div>

          {/* Anomalies Table */}
          <div className="sentinel-card overflow-hidden">
            {alertError ? <p role="alert" className="p-4">{alertError}</p> : loadingAnomalies ? (
              <div className="p-8 space-y-4">
                <LoadingSkeleton count={5} />
              </div>
            ) : anomalies.length === 0 ? (
              <div className="p-12 text-center">
                <EmptyState
                  title="No Anomalies Found"
                  description="No alerts match these filters. Check the observation period and whether analysis has run."
                />
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[var(--border-color)] bg-[var(--bg-elevated)]/60 text-[var(--text-secondary)] font-semibold uppercase tracking-wider">
                      <th className="py-3 px-4">Detected</th>
                      <th className="py-3 px-4">Score</th>
                      <th className="py-3 px-4">Severity</th>
                      <th className="py-3 px-4">Device & Hostname</th>
                      <th className="py-3 px-4">Employee / Dept</th>
                      <th className="py-3 px-4">Detector</th>
                      <th className="py-3 px-4">Primary Reason</th>
                      <th className="py-3 px-4 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)] text-[var(--text-primary)]">
                    {anomalies.map((anom) => {
                      const primaryReason = anom.reasons && anom.reasons.length > 0 ? anom.reasons[0].description : 'Multidimensional statistical deviation';
                      return (
                        <tr key={anom.id} className="hover:bg-[var(--bg-hover)] transition-colors">
                          <td className="py-3.5 px-4 whitespace-nowrap font-mono text-[11px] text-[var(--text-secondary)]">
                            {anom.windowStart ? new Date(anom.windowStart).toLocaleString() : 'N/A'}
                          </td>

                          <td className="py-3.5 px-4 whitespace-nowrap">
                            <div className="flex items-center gap-2">
                              <span
                                className="font-mono font-bold text-sm"
                                style={{ color: getScoreColor(anom.anomalyScore) }}
                              >
                                {anom.anomalyScore?.toFixed(1)}
                              </span>
                              {getClassificationBadge(anom.classification)}
                            </div>
                          </td>

                          <td className="py-3.5 px-4 whitespace-nowrap">
                            {getSeverityBadge(anom.severity)}
                          </td>

                          <td className="py-3.5 px-4">
                            <div className="font-semibold text-[var(--text-primary)]">{anom.hostname || 'Unknown'}</div>
                            <div className="font-mono text-[11px] text-[var(--text-muted)]">{anom.deviceCode}</div>
                          </td>

                          <td className="py-3.5 px-4">
                            <div className="font-medium text-[var(--text-primary)]">{anom.employeeName || 'Unassigned'}</div>
                            <div className="text-[11px] text-[var(--text-muted)]">{anom.departmentName || 'No Department'}</div>
                          </td>

                          <td className="py-3.5 px-4 whitespace-nowrap font-mono text-[11px] text-[var(--text-secondary)]">
                            {anom.detector}
                          </td>

                          <td className="py-3.5 px-4 max-w-xs truncate text-[var(--text-secondary)]" title={primaryReason}>
                            {primaryReason}
                          </td>

                          <td className="py-3.5 px-4 text-right whitespace-nowrap">
                            <button
                              onClick={() => inspectAnomaly(anom)}
                              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-[var(--accent-subtle)] hover:bg-[var(--accent-hover)]/20 text-[var(--accent-primary)] border border-[var(--accent-border)] transition-all cursor-pointer"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              Inspect
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {totalAnomalies > size && !alertError && <nav aria-label="Alert pagination" className="flex items-center justify-end gap-4 border-t p-3">
              <button disabled={page === 0 || loadingAnomalies} onClick={() => setPage(n => n - 1)}>Previous</button>
              <span>Page {page + 1} of {Math.ceil(totalAnomalies / size)}</span>
              <button disabled={(page + 1) * size >= totalAnomalies || loadingAnomalies} onClick={() => setPage(n => n + 1)}>Next</button>
            </nav>}
          </div>
        </div>
      )}

      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {/* ── VIEW 3: EMPLOYEE BEHAVIOR ────────────────────────────────────────── */}
      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'employees' && (
        <div className="space-y-6 animate-fade-in">
          {/* Employee Selector */}
          <div className="sentinel-card p-4 flex items-center gap-4 text-xs">
            <span className="font-semibold text-[var(--text-secondary)]">Select Employee:</span>
            <select
              value={selectedEmployeeId}
              onChange={(e) => {
                setSelectedEmployeeId(e.target.value);
                fetchEmployeeBehavior(e.target.value);
              }}
              className="px-3 py-2 rounded-lg border border-[var(--border-color)] bg-[var(--bg-main)] text-[var(--text-primary)] font-medium cursor-pointer min-w-[280px]"
            >
              {employees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.fullName} ({emp.employeeCode}) — {emp.departmentName || 'No Department'}
                </option>
              ))}
            </select>
          </div>

          {loadingEmployeeBehavior ? (
            <div className="sentinel-card p-8">
              <LoadingSkeleton count={4} />
            </div>
          ) : employeeBehavior ? (
            <div className="space-y-6">
              {/* Profile Summary Card */}
              <div className="sentinel-card p-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-3">
                    <h2 className="text-xl font-bold text-[var(--text-primary)]">{employeeBehavior.entityName}</h2>
                    {getConfidenceBadge(employeeBehavior.confidenceStatus)}
                  </div>
                  <div className="text-xs text-[var(--text-muted)] mt-1 font-mono">
                    Code: {employeeBehavior.code} | Observation Windows: {employeeBehavior.sampleCount}
                  </div>
                </div>

                <div className="text-xs text-[var(--text-secondary)] text-right">
                  <div>Baseline Last Calculated:</div>
                  <div className="font-mono text-[var(--text-primary)]">
                    {employeeBehavior.calculatedAt ? new Date(employeeBehavior.calculatedAt).toLocaleString() : 'N/A'}
                  </div>
                </div>
              </div>

              {/* Baseline Metrics Grid */}
              <div className="sentinel-card p-6">
                <h3 className="text-sm font-bold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-[var(--accent-primary)]" />
                  Statistical Baseline Profile (15-min Intervals)
                </h3>

                {Object.keys(employeeBehavior.baselineMetrics || {}).length === 0 ? (
                  <EmptyState title="Insufficient History" description="Not enough telemetry windows to compute a robust baseline for this employee." />
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    {Object.entries(employeeBehavior.baselineMetrics).slice(0, 8).map(([key, val]) => (
                      <div key={key} className="p-3.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)]/40 space-y-1">
                        <div className="text-[11px] font-semibold text-[var(--text-muted)] uppercase truncate" title={key}>
                          {key.replace(/_/g, ' ')}
                        </div>
                        <div className="text-lg font-bold font-mono text-[var(--text-primary)]">
                          {val.median !== undefined ? val.median.toFixed(1) : '0.0'}
                        </div>
                        <div className="text-[10px] text-[var(--text-secondary)] font-mono">
                          MAD: {val.mad?.toFixed(2)} | Scale: {val.scale?.toFixed(2)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Recent Employee Anomalies */}
              <div className="sentinel-card p-6">
                <h3 className="text-sm font-bold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-amber-400" />
                  Recent Anomalies for this Employee
                </h3>

                {employeeBehavior.recentAnomalies?.length === 0 ? (
                  <div className="text-xs text-[var(--text-muted)] italic py-4">No recent anomalies detected for this employee.</div>
                ) : (
                  <div className="space-y-2">
                    {employeeBehavior.recentAnomalies.map((anom) => (
                      <div key={anom.id} className="p-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-elevated)]/30 flex items-center justify-between text-xs">
                        <div className="flex items-center gap-3">
                          <span className="font-mono font-bold text-sm" style={{ color: getScoreColor(anom.anomalyScore) }}>
                            {anom.anomalyScore?.toFixed(1)}
                          </span>
                          {getClassificationBadge(anom.classification)}
                          <span className="text-[var(--text-secondary)]">
                            {new Date(anom.windowStart).toLocaleString()}
                          </span>
                        </div>
                        <button
                          onClick={() => inspectAnomaly(anom)}
                          className="px-2 py-1 rounded text-xs text-[var(--accent-primary)] hover:underline cursor-pointer"
                        >
                          View Details
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {/* ── VIEW 4: DEVICE BEHAVIOR ──────────────────────────────────────────── */}
      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'devices' && (
        <div className="space-y-6 animate-fade-in">
          {/* Device Selector */}
          <div className="sentinel-card p-4 flex items-center gap-4 text-xs">
            <span className="font-semibold text-[var(--text-secondary)]">Select Monitored Device:</span>
            <select
              value={selectedDeviceId}
              onChange={(e) => {
                setSelectedDeviceId(e.target.value);
                fetchDeviceBehavior(e.target.value);
              }}
              className="px-3 py-2 rounded-lg border border-[var(--border-color)] bg-[var(--bg-main)] text-[var(--text-primary)] font-medium cursor-pointer min-w-[280px]"
            >
              {devices.map((dev) => (
                <option key={dev.id} value={dev.id}>
                  {dev.hostname} ({dev.deviceCode}) — {dev.employeeName || 'Unassigned'}
                </option>
              ))}
            </select>
          </div>

          {loadingDeviceBehavior ? (
            <div className="sentinel-card p-8">
              <LoadingSkeleton count={4} />
            </div>
          ) : deviceBehavior ? (
            <div className="space-y-6">
              {/* Device Profile Header */}
              <div className="sentinel-card p-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-3">
                    <h2 className="text-xl font-bold text-[var(--text-primary)]">{deviceBehavior.entityName}</h2>
                    {getConfidenceBadge(deviceBehavior.confidenceStatus)}
                  </div>
                  <div className="text-xs text-[var(--text-muted)] mt-1 font-mono">
                    Device Code: {deviceBehavior.code} | Observation Windows: {deviceBehavior.sampleCount}
                  </div>
                </div>

                <div className="text-xs text-[var(--text-secondary)] text-right">
                  <div>Baseline Last Calculated:</div>
                  <div className="font-mono text-[var(--text-primary)]">
                    {deviceBehavior.calculatedAt ? new Date(deviceBehavior.calculatedAt).toLocaleString() : 'N/A'}
                  </div>
                </div>
              </div>

              {/* Observed vs Baseline Comparison */}
              <div className="sentinel-card p-6">
                <h3 className="text-sm font-bold text-[var(--text-primary)] mb-4 flex items-center gap-2">
                  <Sliders className="w-4 h-4 text-[var(--accent-primary)]" />
                  Recent Feature Window vs Historical Baseline
                </h3>

                {Object.keys(deviceBehavior.baselineMetrics || {}).length === 0 ? (
                  <EmptyState title="Insufficient History" description="Device is in cold-start state. Telemetry is being collected to establish initial baseline." />
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                    {Object.entries(deviceBehavior.baselineMetrics).slice(0, 9).map(([key, metric]) => {
                      const observed = deviceBehavior.recentFeatures ? Number(deviceBehavior.recentFeatures[key] || 0) : 0;
                      const median = Number(metric.median || 0);
                      const isHigh = observed > median && (observed - median) >= (2 * (metric.scale || 1));

                      return (
                        <div key={key} className={`p-4 rounded-xl border transition-all ${isHigh ? 'border-amber-500/30 bg-amber-500/5' : 'border-[var(--border-subtle)] bg-[var(--bg-elevated)]/30'}`}>
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-xs font-semibold text-[var(--text-secondary)] truncate" title={key}>
                              {key.replace(/_/g, ' ')}
                            </span>
                            {isHigh && (
                              <span className="text-[10px] font-bold text-amber-400 bg-amber-500/10 px-1.5 py-0.5 rounded">
                                Elevated
                              </span>
                            )}
                          </div>

                          <div className="flex items-baseline justify-between font-mono">
                            <div>
                              <span className="text-xs text-[var(--text-muted)]">Observed: </span>
                              <span className={`text-base font-bold ${isHigh ? 'text-amber-400' : 'text-[var(--text-primary)]'}`}>
                                {observed.toFixed(1)}
                              </span>
                            </div>
                            <div>
                              <span className="text-xs text-[var(--text-muted)]">Baseline: </span>
                              <span className="text-sm font-semibold text-[var(--text-secondary)]">
                                {median.toFixed(1)}
                              </span>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </div>
      )}

      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {/* ── VIEW 5: MODEL MANAGEMENT ─────────────────────────────────────────── */}
      {/* ═════════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'models' && (
        <div className="space-y-6 animate-fade-in">
          <div className="sentinel-card p-6 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-[var(--text-primary)]">AI Model Artifacts & Training History</h3>
              <p className="text-xs text-[var(--text-secondary)] mt-0.5">
                Versioned Isolation Forest models trained on historical endpoint observation windows.
              </p>
            </div>
            <button
              onClick={() => setTrainModalOpen(true)}
              className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold bg-[var(--accent-primary)] text-white hover:bg-[var(--accent-hover)] transition-all cursor-pointer shadow-sm"
            >
              <Sparkles className="w-4 h-4" />
              Retrain Model
            </button>
          </div>

          <div className="sentinel-card overflow-hidden">
            {loadingModels ? (
              <div className="p-8">
                <LoadingSkeleton count={4} />
              </div>
            ) : models.length === 0 ? (
              <EmptyState title="No AI Models Found" description="Train your first Isolation Forest model using real telemetry events." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[var(--border-color)] bg-[var(--bg-elevated)]/60 text-[var(--text-secondary)] font-semibold uppercase tracking-wider">
                      <th className="py-3 px-4">Version</th>
                      <th className="py-3 px-4">Algorithm</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">Samples</th>
                      <th className="py-3 px-4">Schema</th>
                      <th className="py-3 px-4">Active</th>
                      <th className="py-3 px-4">Trained At</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-subtle)] text-[var(--text-primary)] font-mono">
                    {models.map((m) => (
                      <tr key={m.id} className="hover:bg-[var(--bg-hover)]">
                        <td className="py-3.5 px-4 font-bold text-[var(--text-primary)]">{m.modelVersion}</td>
                        <td className="py-3.5 px-4">{m.algorithm}</td>
                        <td className="py-3.5 px-4">
                          <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${m.status === 'READY' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'}`}>
                            {m.status}
                          </span>
                        </td>
                        <td className="py-3.5 px-4">{m.trainingSamples}</td>
                        <td className="py-3.5 px-4">{m.featureSchemaVersion}</td>
                        <td className="py-3.5 px-4">
                          {m.isActive ? (
                            <span className="inline-flex items-center gap-1 text-emerald-400 font-bold">
                              <CheckCircle2 className="w-3.5 h-3.5" /> Active
                            </span>
                          ) : (
                            <span className="text-[var(--text-muted)]">Inactive</span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-[var(--text-secondary)]">
                          {m.trainedAt ? new Date(m.trainedAt).toLocaleString() : 'N/A'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── MODAL: Anomaly Details & Supporting Events ── */}
      <Modal
        isOpen={!!selectedAnomaly}
        onClose={() => setSelectedAnomaly(null)}
        title="Anomaly Inspection & Explainability Analysis"
        maxWidth="max-w-4xl"
      >
        {selectedAnomaly && (
          <div className="space-y-6 text-xs text-[var(--text-primary)]">
            {/* Header Metrics */}
            <IncidentReview key={selectedAnomaly.id} alert={selectedAnomaly} onReviewed={updated => {
              setSelectedAnomaly(current => current?.id === updated.id ? updated : current);
              fetchAnomalies();
            }} />
            <div className="p-4 rounded-xl border border-[var(--border-color)] bg-[var(--bg-elevated)]/40 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="text-[11px] text-[var(--text-muted)] font-mono">Anomaly ID: {selectedAnomaly.id}</div>
                <div className="text-base font-bold text-[var(--text-primary)] mt-0.5">
                  {selectedAnomaly.hostname} ({selectedAnomaly.deviceCode})
                </div>
                <div className="text-xs text-[var(--text-secondary)]">
                  Employee: <strong>{selectedAnomaly.employeeName || 'Unassigned'}</strong> | Department: {selectedAnomaly.departmentName || 'N/A'}
                </div>
              </div>

              <div className="text-right">
                <div className="text-2xl font-black font-mono" style={{ color: getScoreColor(selectedAnomaly.anomalyScore) }}>
                  {selectedAnomaly.anomalyScore?.toFixed(1)} / 100
                </div>
                <div className="flex items-center gap-2 mt-1">
                  {getClassificationBadge(selectedAnomaly.classification)}
                  {getSeverityBadge(selectedAnomaly.severity)}
                </div>
              </div>
            </div>

            {/* Explainable Reasons */}
            <div className="space-y-2">
              <h4 className="text-sm font-bold text-[var(--text-primary)] flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-[var(--accent-primary)]" />
                Measurable Deviation Evidence & Explanations
              </h4>

              {selectedAnomaly.reasons && selectedAnomaly.reasons.length > 0 ? (
                <div className="space-y-2.5">
                  {selectedAnomaly.reasons.map((r, i) => (
                    <div key={i} className="p-3.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] shadow-xs">
                      <div className="flex items-center justify-between text-[11px] mb-1">
                        <span className="font-mono font-bold text-[var(--accent-primary)] uppercase">
                          {r.feature || 'Composite Metric'}
                        </span>
                        <span className="text-[var(--text-muted)] font-mono">
                          Observed: <strong>{r.observedValue}</strong>
                          {r.baselineValue != null && <> · Baseline median: <strong>{r.baselineValue}</strong></>}
                          {r.modelScore != null && <> · Model: {r.modelScore}</>}
                          {r.ruleScore != null && <> · Rule: {r.ruleScore}</>}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                        {r.description}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-xs text-[var(--text-muted)] italic">No explicit single-feature rules triggered. Detection driven by composite multidimensional cluster divergence.</div>
              )}
            </div>

            {/* Supporting Raw Events Drilldown */}
            <div className="space-y-2 pt-2 border-t border-[var(--border-color)]">
              <h4 className="text-sm font-bold text-[var(--text-primary)] flex items-center gap-2">
                <Database className="w-4 h-4 text-emerald-400" />
                Supporting Endpoint Events ({anomalyEvents.length})
              </h4>

              {loadingAnomalyEvents ? (
                <LoadingSkeleton count={3} />
              ) : anomalyEvents.length === 0 ? (
                <div className="text-xs text-[var(--text-muted)] italic py-2">No individual events linked directly to this observation window.</div>
              ) : (
                <div className="max-h-60 overflow-y-auto rounded-lg border border-[var(--border-color)] divide-y divide-[var(--border-subtle)]">
                  {anomalyEvents.map((ev) => (
                    <div key={ev.id} className="p-2.5 bg-[var(--bg-card)] hover:bg-[var(--bg-hover)] text-xs flex items-center justify-between">
                      <div>
                        <div className="font-mono text-[11px] font-semibold text-[var(--text-primary)]">
                          [{ev.category}] {ev.eventType}
                        </div>
                        <div className="text-[10px] text-[var(--text-muted)] font-mono">
                          {new Date(ev.occurredAt).toLocaleTimeString()} | Details: {JSON.stringify(ev.details)}
                        </div>
                      </div>
                      <span className="font-mono text-[10px] text-[var(--text-secondary)] px-2 py-0.5 rounded bg-[var(--bg-elevated)]">
                        {ev.severity}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* ── MODAL: Controlled Retraining Trigger ── */}
      <Modal
        isOpen={trainModalOpen}
        onClose={() => setTrainModalOpen(false)}
        title="Retrain AI Behavioral Detection Model"
        maxWidth="max-w-md"
      >
        <div className="space-y-4 text-xs text-[var(--text-primary)]">
          <p className="text-[var(--text-secondary)] leading-relaxed">
            Triggering retraining will aggregate all historical endpoint telemetry windows, recompute personalized device and employee baselines, and calibrate a new Isolation Forest model artifact.
          </p>

          {trainResult && (
            <div className={`p-3 rounded-lg border ${trainResult.status === 'READY' ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400' : 'border-amber-500/30 bg-amber-500/10 text-amber-400'}`}>
              <strong>Status: {trainResult.status}</strong>
              <div className="mt-1">{trainResult.message}</div>
              {trainResult.modelVersion && <div className="mt-1 font-mono text-[11px]">Version: {trainResult.modelVersion}</div>}
            </div>
          )}

          <div className="flex justify-end gap-3 pt-3 border-t border-[var(--border-color)]">
            <button
              onClick={() => setTrainModalOpen(false)}
              className="px-4 py-2 rounded-lg border border-[var(--border-color)] text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] cursor-pointer"
            >
              Close
            </button>
            <button
              onClick={() => handleTrainModel(true)}
              disabled={training}
              className="px-4 py-2 rounded-lg bg-[var(--accent-primary)] hover:bg-[var(--accent-hover)] text-white font-semibold flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {training && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
              {training ? 'Training...' : 'Start Training'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
