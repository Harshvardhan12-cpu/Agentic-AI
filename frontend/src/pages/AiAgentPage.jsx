import { useState } from 'react';
import {
  Play,
  ListChecks,
  TerminalSquare,
  CheckSquare,
  AlertTriangle,
  FolderSearch,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import PageHeader from '../components/PageHeader';
import StatusBadge from '../components/StatusBadge';
import EmptyState from '../components/EmptyState';
import ReportTagList from '../components/ReportTagList';
import ExecutionFlow from '../components/ExecutionFlow';
import AgentConsoleView from '../components/AgentConsoleView';
import {
  authorizeAgentFolder,
  browseProjectLocation,
  executeAgentTask,
} from '../api/client';

const EXAMPLE_PROMPTS = [
  'Create a Python project folder, organize related files, generate a README, and create a project summary report.',
  'Organize my Desktop by file type.',
  'Find duplicate files in my Downloads folder.',
  'Create a React project named Parking_System.',
  'Find all PDF files in my documents folder and generate a report.',
];

export default function AiAgentPage() {
  const [instruction, setInstruction] = useState('');
  const [selectedDirectory, setSelectedDirectory] = useState('');
  const [submittedInstruction, setSubmittedInstruction] = useState('');
  const [agentStatus, setAgentStatus] = useState('idle');
  const [currentStep, setCurrentStep] = useState('');
  const [plan, setPlan] = useState([]);
  const [toolsRequired, setToolsRequired] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [progress, setProgress] = useState(0);
  const [requestedDir, setRequestedDir] = useState('');
  const [approvalPreview, setApprovalPreview] = useState(null);
  const [verifications, setVerifications] = useState([]);
  const [reportPath, setReportPath] = useState('');
  const [reportTags, setReportTags] = useState([]);
  const [retryCount, setRetryCount] = useState(0);
  const [durationMs, setDurationMs] = useState(null);
  const [agentResponse, setAgentResponse] = useState('');
  const [finalResult, setFinalResult] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');

  const runAgent = async (text, dirOverride = selectedDirectory, approved = false) => {
    const trimmed = text.trim();
    if (!trimmed) return;

    setSubmittedInstruction(trimmed);
    setRunning(true);
    setError('');
    setAgentStatus('running');
    setCurrentStep(approved ? 'Executing approved file operations & verifying...' : 'Understanding intent & planning...');
    if (!approved) {
      setPlan([]);
      setToolsRequired([]);
      setTasks([]);
      setProgress(15);
      setRequestedDir('');
      setApprovalPreview(null);
      setVerifications([]);
      setReportPath('');
      setReportTags([]);
      setRetryCount(0);
      setDurationMs(null);
      setAgentResponse('');
      setFinalResult(null);
    }

    try {
      const data = await executeAgentTask(trimmed, dirOverride, approved);
      setAgentStatus(data.status || 'completed');
      setPlan(Array.isArray(data.plan) ? data.plan : []);
      setToolsRequired(Array.isArray(data.tools_required) ? data.tools_required : []);
      setTasks(Array.isArray(data.tasks) ? data.tasks : []);
      setVerifications(Array.isArray(data.verifications) ? data.verifications : []);
      setReportPath(data.report_path || '');
      setReportTags(Array.isArray(data.report_tags) ? data.report_tags : []);
      setRetryCount(data.retry_count ?? 0);
      setDurationMs(data.duration_ms ?? null);
      setAgentResponse(data.agent_response || '');
      setFinalResult(data.final_result ?? null);

      if (data.status === 'folder_access_required') {
        setRequestedDir(data.requested_directory || '');
        setCurrentStep('Waiting for folder access authorization');
        setProgress(25);
      } else if (data.status === 'approval_required') {
        setApprovalPreview(data.approval_preview || null);
        setCurrentStep('Waiting for human approval before moving/modifying files');
        setProgress(60);
      } else {
        setRequestedDir('');
        setApprovalPreview(null);
        setCurrentStep(data.status === 'completed' ? 'Completed & verified' : 'Finished with errors');
        setProgress(data.progress ?? 100);
      }
    } catch (err) {
      setAgentStatus('failed');
      setCurrentStep('Execution failed');
      setProgress(0);
      setError(
        err.message ||
          'Unable to reach the AI Agent backend. Start the Python backend server to execute real agent workflows.'
      );
    } finally {
      setRunning(false);
    }
  };

  const handleExecute = (e) => {
    e.preventDefault();
    runAgent(instruction, selectedDirectory, false);
  };

  const handleBrowseDirectory = async () => {
    try {
      const data = await browseProjectLocation();
      if (data.status === 'success' && data.path) {
        setSelectedDirectory(data.path);
      }
    } catch (err) {
      setError(err.message || 'Unable to open folder picker.');
    }
  };

  const handleAuthorizeAndContinue = async () => {
    if (!requestedDir) return;
    setRunning(true);
    setError('');
    try {
      const auth = await authorizeAgentFolder(requestedDir);
      const authorizedPath = auth.path || requestedDir;
      setSelectedDirectory(authorizedPath);
      setRequestedDir('');
      await runAgent(submittedInstruction, authorizedPath, false);
    } catch (err) {
      setRunning(false);
      setError(err.message || 'Failed to authorize folder.');
    }
  };

  const handleApproveAndExecute = () => {
    runAgent(submittedInstruction, selectedDirectory, true);
  };

  const handleCancelApproval = () => {
    setApprovalPreview(null);
    setRequestedDir('');
    setAgentStatus('cancelled');
    setCurrentStep('Cancelled by user');
  };

  return (
    <div>
      <PageHeader
        title="AI Agent"
        subtitle="Central autonomous interface — describe any task in natural language and AutoPilot AI will plan, select tools, execute, and verify."
      />

      <ExecutionFlow
        status={agentStatus}
        hasPlan={plan.length > 0}
        hasTasks={tasks.length > 0}
        hasVerifications={verifications.length > 0}
        retryCount={retryCount}
      />

      <div className="card" style={{ marginBottom: '20px' }}>
        <form onSubmit={handleExecute}>
          <div className="form-group">
            <label htmlFor="agent-instruction" className="form-label">
              Natural-Language Instruction
            </label>
            <textarea
              id="agent-instruction"
              className="textarea"
              placeholder="e.g., Organize my Desktop. Separate PDFs, images, documents and programming files. Also identify duplicates."
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              rows={4}
            />
          </div>

          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '16px' }}>
            {EXAMPLE_PROMPTS.map((sample) => (
              <button
                key={sample}
                type="button"
                className="btn btn-secondary"
                style={{ padding: '6px 10px', fontSize: '0.78rem' }}
                onClick={() => setInstruction(sample)}
              >
                {sample}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleBrowseDirectory}
                disabled={running}
              >
                <FolderSearch size={16} />
                <span>Select Target Folder</span>
              </button>
              <span className="mono" style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                {selectedDirectory || 'Auto-detect / Default Workspace'}
              </span>
            </div>

            <button type="submit" className="btn btn-primary" disabled={running || !instruction.trim()}>
              <Play size={16} />
              <span>{running ? 'Running Agent...' : 'Execute'}</span>
            </button>
          </div>
        </form>
      </div>

      {error && (
        <div className="alert alert-danger">
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            <strong>Execution error:</strong> {error}
          </div>
        </div>
      )}

      {agentStatus === 'folder_access_required' && requestedDir && (
        <div className="alert alert-warning" style={{ flexDirection: 'column', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <ShieldCheck size={18} />
            <strong>Folder Access Authorization Required</strong>
          </div>
          <p style={{ fontSize: '0.88rem' }}>
            The agent needs permission to access <span className="mono">{requestedDir}</span>.
          </p>
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-primary" onClick={handleAuthorizeAndContinue} disabled={running}>
              Authorize & Continue
            </button>
            <button type="button" className="btn btn-secondary" onClick={handleCancelApproval}>
              Cancel
            </button>
          </div>
        </div>
      )}

      {agentStatus === 'approval_required' && approvalPreview && (
        <div className="alert alert-warning" style={{ flexDirection: 'column', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <ShieldCheck size={18} />
            <strong>Human Approval Required Before Modifying Files</strong>
          </div>
          <p style={{ fontSize: '0.88rem' }}>{approvalPreview.message}</p>
          {Array.isArray(approvalPreview.planned_moves) && approvalPreview.planned_moves.length > 0 && (
            <div style={{ maxHeight: '160px', overflowY: 'auto', width: '100%', fontSize: '0.8rem' }} className="mono">
              {approvalPreview.planned_moves.slice(0, 15).map((m, idx) => (
                <div key={idx}>
                  {m.filename} → {m.category}/
                </div>
              ))}
              {approvalPreview.planned_moves.length > 15 && (
                <div>...and {approvalPreview.planned_moves.length - 15} more file(s)</div>
              )}
            </div>
          )}
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-primary" onClick={handleApproveAndExecute} disabled={running}>
              Approve & Execute
            </button>
            <button type="button" className="btn btn-secondary" onClick={handleCancelApproval}>
              Cancel
            </button>
          </div>
        </div>
      )}

      {submittedInstruction && (
        <div className="card" style={{ marginBottom: '20px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap', marginBottom: '10px' }}>
            <div className="card-title" style={{ marginBottom: 0 }}>
              <TerminalSquare size={18} color="#22d3ee" />
              <span>Execution Status</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              {durationMs !== null && (
                <span className="mono" style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                  {(durationMs / 1000).toFixed(2)}s
                </span>
              )}
              <StatusBadge status={agentStatus} />
            </div>
          </div>

          <p style={{ color: 'var(--text-primary)', fontSize: '0.94rem' }}>{submittedInstruction}</p>
          {currentStep && (
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.82rem', marginTop: '6px' }}>
              Current Step: {currentStep}
            </p>
          )}

          {toolsRequired.length > 0 && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginTop: '12px' }}>
              <Wrench size={14} color="#6366f1" />
              {toolsRequired.map((tool) => (
                <span key={tool} className="badge badge-neutral mono">
                  {tool}
                </span>
              ))}
            </div>
          )}

          <div style={{ marginTop: '16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '6px' }}>
              <span>Execution Progress</span>
              <span>{progress}%</span>
            </div>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${progress}%` }} />
            </div>
          </div>
        </div>
      )}

      <AgentConsoleView
        instruction={submittedInstruction}
        status={agentStatus}
        plan={plan}
        tasks={tasks}
        verifications={verifications}
        reportPath={reportPath}
      />

      <div className="two-col-grid" style={{ marginBottom: '20px' }}>
        <div className="card">
          <div className="card-title">
            <ListChecks size={18} color="#6366f1" />
            <span>Agent Planning Display</span>
          </div>
          {plan.length === 0 ? (
            <EmptyState
              icon={ListChecks}
              title="No execution plan yet"
              description="Submit an instruction to inspect the LangGraph planner's multi-step decomposition."
            />
          ) : (
            <div className="stack">
              {plan.map((step, idx) => (
                <div key={idx} className="list-item">
                  <span>
                    <strong style={{ color: 'var(--accent-cyan)', marginRight: '8px' }}>
                      {idx + 1}.
                    </strong>
                    {typeof step === 'string' ? step : step.description || step.title}
                  </span>
                  {step.tool && <span className="badge badge-neutral mono">{step.tool}</span>}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-title">
            <CheckSquare size={18} color="#10b981" />
            <span>Tool Execution Logs</span>
          </div>
          {tasks.length === 0 ? (
            <EmptyState
              icon={CheckSquare}
              title="No tool logs yet"
              description="Each selected tool's execution status and output will appear here."
            />
          ) : (
            <div className="stack">
              {tasks.map((task, idx) => (
                <div key={task.id || idx} className="list-item" style={{ alignItems: 'flex-start' }}>
                  <div>
                    <div style={{ fontWeight: 500 }}>{task.name || task.description}</div>
                    {task.tool && (
                      <div className="mono" style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                        Tool: {task.tool}
                      </div>
                    )}
                    {task.output?.message && (
                      <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '4px' }}>
                        {task.output.message}
                      </div>
                    )}
                  </div>
                  <StatusBadge status={task.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="card" style={{ marginBottom: '20px' }}>
        <div className="card-title">
          <TerminalSquare size={18} color="#22d3ee" />
          <span>Agent Response</span>
        </div>

        {agentResponse ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div
              style={{
                whiteSpace: 'pre-wrap',
                fontSize: '0.94rem',
                lineHeight: 1.65,
                color: 'var(--text-primary)',
                backgroundColor: 'var(--bg-input)',
                padding: '16px',
                borderRadius: '10px',
                border: '1px solid var(--border-subtle)',
              }}
            >
              {agentResponse}
            </div>

            {tasks.map((task, idx) => {
              const out = task.output || {};
              const folders = Array.isArray(out.folders) ? out.folders : [];
              const files = Array.isArray(out.files) ? out.files : [];
              const duplicates = Array.isArray(out.duplicate_groups) ? out.duplicate_groups : [];

              if (folders.length === 0 && files.length === 0 && duplicates.length === 0) {
                return null;
              }

              return (
                <div key={idx} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {folders.length > 0 && (
                    <div>
                      <div className="form-label">
                        Folders Found ({out.total_folders ?? folders.length})
                      </div>
                      <div className="table-wrap">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>#</th>
                              <th>Folder Name</th>
                              <th>Path</th>
                            </tr>
                          </thead>
                          <tbody>
                            {folders.map((folder, fIdx) => (
                              <tr key={folder.path || fIdx}>
                                <td className="mono">{fIdx + 1}</td>
                                <td style={{ fontWeight: 500 }}>{folder.name}</td>
                                <td className="mono" style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
                                  {folder.path}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                  {files.length > 0 && (
                    <div>
                      <div className="form-label">
                        Files Found ({out.total_files ?? files.length})
                      </div>
                      <div className="table-wrap">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>#</th>
                              <th>File Name</th>
                              <th>Category</th>
                              <th>Size</th>
                            </tr>
                          </thead>
                          <tbody>
                            {files.slice(0, 50).map((file, fileIdx) => (
                              <tr key={file.path || fileIdx}>
                                <td className="mono">{fileIdx + 1}</td>
                                <td className="mono" style={{ fontSize: '0.84rem' }}>{file.name}</td>
                                <td>
                                  <span className="badge badge-neutral">{file.category || file.type || 'File'}</span>
                                </td>
                                <td className="mono" style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                                  {file.size !== undefined ? `${file.size} B` : '—'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                  {duplicates.length > 0 && (
                    <div>
                      <div className="form-label">
                        Duplicate File Groups ({duplicates.length})
                      </div>
                      <div className="stack">
                        {duplicates.map((grp, gIdx) => (
                          <div key={grp.hash || gIdx} className="list-item" style={{ flexDirection: 'column', alignItems: 'flex-start' }}>
                            <div style={{ fontWeight: 600, fontSize: '0.84rem' }}>
                              Group {gIdx + 1} — {grp.count} identical files ({grp.size_bytes} bytes)
                            </div>
                            <div className="mono" style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                              {(grp.files || []).join('\n')}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No agent response yet"
            description="Run an instruction to see the AI assistant's natural-language response and actual tool output."
          />
        )}
      </div>

      <div className="card">
        <div className="card-title">
          <span>Final Execution Summary</span>
        </div>
        {finalResult ? (
          <div>
            {reportPath && (
              <div className="alert alert-info" style={{ flexDirection: 'column', gap: '8px' }}>
                <span>
                  Completion Report saved at: <strong className="mono">{reportPath}</strong>
                </span>
                <ReportTagList tags={reportTags} />
              </div>
            )}
            {verifications.length > 0 && (
              <div className="stack" style={{ marginBottom: '12px' }}>
                {verifications.map((v, i) => (
                  <div key={i} className="list-item">
                    <span style={{ fontSize: '0.86rem' }}>{v.explanation}</span>
                    <StatusBadge status={v.verified ? 'verified' : 'failed'} />
                  </div>
                ))}
              </div>
            )}
            <pre
              className="mono"
              style={{
                whiteSpace: 'pre-wrap',
                fontSize: '0.86rem',
                color: 'var(--text-primary)',
                backgroundColor: 'var(--bg-input)',
                padding: '14px',
                borderRadius: '10px',
                border: '1px solid var(--border-subtle)',
              }}
            >
              {typeof finalResult === 'string' ? finalResult : JSON.stringify(finalResult, null, 2)}
            </pre>
          </div>
        ) : (
          <EmptyState
            title="No final result yet"
            description="Verified output and any generated report paths will be displayed here after execution."
          />
        )}
      </div>
    </div>
  );
}
