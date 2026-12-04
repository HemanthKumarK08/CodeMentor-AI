import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams, Link } from "react-router-dom";
import Editor from "@monaco-editor/react";
import {
  TestTube2,
  CheckCircle2,
  AlertTriangle,
  ShieldCheck,
  ShieldAlert,
  Play,
  Copy,
  Check,
  ArrowLeft,
  Sparkles,
  FileCode,
  Download,
  Terminal,
  Activity,
  Layers,
  FileCheck,
  AlertCircle,
  Loader2,
  History,
  XCircle,
  HelpCircle,
  Code2,
} from "lucide-react";

import { LoadingSpinner } from "../components/ui/LoadingSpinner";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

const TEST_CATEGORIES = [
  { id: "UNIT", label: "Unit Tests", desc: "Isolated function & method tests" },
  { id: "INTEGRATION", label: "Integration", desc: "Component collaboration & flow" },
  { id: "API", label: "API Endpoints", desc: "Request schemas & response status" },
  { id: "EDGE_CASE", label: "Edge Cases", desc: "Boundary limits & null handling" },
  { id: "SECURITY", label: "Defensive Security", desc: "Input sanitization & injections" },
];

export function TestGenerationPage() {
  const { projectId } = useParams();
  const toast = useToast();

  const [project, setProject] = useState(null);
  const [loadingProject, setLoadingProject] = useState(true);

  // Framework detection
  const [frameworkInfo, setFrameworkInfo] = useState(null);
  const [loadingFramework, setLoadingFramework] = useState(false);

  // Suites & selection
  const [suites, setSuites] = useState([]);
  const [selectedSuite, setSelectedSuite] = useState(null);
  const [loadingSuite, setLoadingSuite] = useState(false);

  // Generation form options
  const [targetType, setTargetType] = useState("FILE");
  const [targetIdentifier, setTargetIdentifier] = useState("");
  const [selectedCategories, setSelectedCategories] = useState(["UNIT", "EDGE_CASE"]);
  const [testCount, setTestCount] = useState(5);
  const [isGeneratingSuite, setIsGeneratingSuite] = useState(false);

  // Script workspace
  const [activeTab, setActiveTab] = useState("cases"); // 'cases' | 'script' | 'execution'
  const [currentScript, setCurrentScript] = useState(null);
  const [isGeneratingScript, setIsGeneratingScript] = useState(false);
  const [isApproving, setIsApproving] = useState(false);
  const [copiedScript, setCopiedScript] = useState(false);
  const [copiedCommand, setCopiedCommand] = useState(false);

  // Quality report
  const [qualityReport, setQualityReport] = useState(null);

  // Fetch initial project, framework and test suites
  const loadInitialData = useCallback(async () => {
    try {
      setLoadingProject(true);
      const [projData, fwData, suitesData] = await Promise.all([
        api.get(`/projects/${projectId}`),
        api.get(`/projects/${projectId}/test-generation/framework`).catch(() => null),
        api.get(`/projects/${projectId}/test-generation/suites`).catch(() => []),
      ]);

      setProject(projData);
      setFrameworkInfo(fwData);
      setSuites(suitesData || []);

      // If project has files, default targetIdentifier to first source file
      if (projData && !targetIdentifier) {
        if (fwData?.language === "java") {
          setTargetIdentifier("src/main/java/GamePanel.java");
        } else if (fwData?.language === "python") {
          setTargetIdentifier("app/main.py");
        } else {
          setTargetIdentifier("src/App.jsx");
        }
      }

      if (suitesData && suitesData.length > 0) {
        loadSuiteDetail(suitesData[0].id);
      }
    } catch (err) {
      toast.error("Failed to initialize test generation workspace: " + err.message);
    } finally {
      setLoadingProject(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  // Load specific suite details and quality
  const loadSuiteDetail = async (suiteId) => {
    try {
      setLoadingSuite(true);
      const [suiteDetail, qualityData] = await Promise.all([
        api.get(`/projects/${projectId}/test-generation/suites/${suiteId}`),
        api.get(`/projects/${projectId}/test-generation/suites/${suiteId}/quality`).catch(() => null),
      ]);
      setSelectedSuite(suiteDetail);
      setQualityReport(qualityData);
      setCurrentScript(null); // Reset script until loaded/generated
    } catch (err) {
      toast.error("Failed to load test suite: " + err.message);
    } finally {
      setLoadingSuite(false);
    }
  };

  // Toggle category
  const toggleCategory = (catId) => {
    if (selectedCategories.includes(catId)) {
      if (selectedCategories.length === 1) return; // keep at least 1
      setSelectedCategories(selectedCategories.filter((c) => c !== catId));
    } else {
      setSelectedCategories([...selectedCategories, catId]);
    }
  };

  // Generate Test Suite
  const handleGenerateSuite = async () => {
    if (!targetIdentifier.trim()) {
      toast.error("Please enter a target file or symbol identifier.");
      return;
    }

    try {
      setIsGeneratingSuite(true);
      const payload = {
        target_type: targetType,
        target_identifier: targetIdentifier.trim(),
        framework: frameworkInfo?.detected_framework || "pytest",
        categories: selectedCategories,
        test_count: testCount,
      };

      const suite = await api.post(`/projects/${projectId}/test-generation/generate`, payload);
      toast.success(`Generated ${suite.test_cases?.length || 0} test cases!`);
      setSelectedSuite(suite);

      // Fetch quality report
      const q = await api.get(`/projects/${projectId}/test-generation/suites/${suite.id}/quality`).catch(() => null);
      setQualityReport(q);

      // Refresh suites list
      const updatedSuites = await api.get(`/projects/${projectId}/test-generation/suites`);
      setSuites(updatedSuites || []);
      setActiveTab("cases");
    } catch (err) {
      toast.error("Test generation failed: " + err.message);
    } finally {
      setIsGeneratingSuite(false);
    }
  };

  // Synthesize Test Script
  const handleSynthesizeScript = async () => {
    if (!selectedSuite) return;
    try {
      setIsGeneratingScript(true);
      const script = await api.post(`/projects/${projectId}/test-generation/suites/${selectedSuite.id}/scripts/generate`, {});
      setCurrentScript(script);
      setActiveTab("script");
      toast.success("Synthesized executable test script!");

      // Update quality report after script synthesis
      const q = await api.get(`/projects/${projectId}/test-generation/suites/${selectedSuite.id}/quality`).catch(() => null);
      setQualityReport(q);
    } catch (err) {
      toast.error("Script synthesis failed: " + err.message);
    } finally {
      setIsGeneratingScript(false);
    }
  };

  // Approve Script and Write to Disk
  const handleApproveScript = async (approved) => {
    if (!currentScript) return;
    try {
      setIsApproving(true);
      const res = await api.post(`/projects/${projectId}/test-generation/scripts/${currentScript.id}/approve`, {
        approved: approved,
      });

      if (approved) {
        toast.success(`Test script approved and written to ${res.destination_file}!`);
        setCurrentScript({
          ...currentScript,
          approval_status: "APPROVED_WRITTEN",
        });
      } else {
        toast.info("Test script rejected.");
        setCurrentScript({
          ...currentScript,
          approval_status: "REJECTED",
        });
      }
    } catch (err) {
      toast.error("Script approval failed: " + err.message);
    } finally {
      setIsApproving(false);
    }
  };

  // Copy script content
  const handleCopyScript = () => {
    if (!currentScript?.script_content) return;
    navigator.clipboard.writeText(currentScript.script_content);
    setCopiedScript(true);
    toast.success("Test script copied to clipboard!");
    setTimeout(() => setCopiedScript(false), 2000);
  };

  // Copy CLI command
  const handleCopyCommand = (cmd) => {
    navigator.clipboard.writeText(cmd);
    setCopiedCommand(true);
    toast.success("Command copied to clipboard!");
    setTimeout(() => setCopiedCommand(false), 2000);
  };

  if (loadingProject) {
    return (
      <div className="min-h-screen bg-canvas flex flex-col items-center justify-center gap-3">
        <LoadingSpinner size="lg" />
        <span className="text-xs font-mono text-content-muted">Initializing test generation engine...</span>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-canvas flex flex-col">
      {/* Header */}
      <header className="h-14 border-b border-border-subtle bg-surface-base/80 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-30">
        <div className="flex items-center gap-3">
          <Link
            to={`/projects/${projectId}`}
            className="p-1.5 rounded-lg text-content-muted hover:text-content-primary hover:bg-surface-muted transition-colors"
            title="Back to Project Overview"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div className="h-4 w-[1px] bg-border-subtle" />
          <div className="flex items-center gap-2">
            <TestTube2 className="w-4 h-4 text-accent-primary" />
            <h1 className="text-sm font-semibold text-content-primary">Intelligent Test Generator</h1>
            <span className="text-xs font-mono text-content-muted">/ {project?.name}</span>
          </div>
        </div>

        {/* Framework & Safe Execution Indicator */}
        <div className="flex items-center gap-3">
          {frameworkInfo && (
            <div className="px-2.5 py-1 rounded-lg bg-surface-elevated border border-border-subtle text-xs font-mono flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-accent-success" />
              <span className="text-content-secondary uppercase">{frameworkInfo.detected_framework}</span>
              <span className="text-content-muted">({frameworkInfo.build_tool})</span>
            </div>
          )}
          <div className="px-2.5 py-1 rounded-lg bg-accent-warning/10 border border-accent-warning/30 text-xs font-medium text-accent-warning flex items-center gap-1.5">
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>Safe-Disabled Mode</span>
          </div>
        </div>
      </header>

      {/* 3-Column Workspace */}
      <div className="flex-1 flex overflow-hidden">
        {/* LEFT COLUMN: Target Configuration & Test Suites */}
        <div className="w-80 border-r border-border-subtle bg-surface-base/50 flex flex-col h-[calc(100vh-3.5rem)] overflow-y-auto">
          {/* Framework Banner */}
          <div className="p-4 border-b border-border-subtle bg-surface-elevated/40">
            <div className="text-[11px] font-mono uppercase text-content-muted tracking-wider mb-2">
              Detected Runner
            </div>
            <div className="p-2.5 rounded-xl border border-border-subtle bg-surface-base text-xs space-y-1">
              <div className="flex items-center justify-between font-semibold text-content-primary">
                <span>{frameworkInfo?.detected_framework?.toUpperCase() || "PYTEST"}</span>
                <span className="text-[10px] text-accent-secondary font-mono">{frameworkInfo?.language}</span>
              </div>
              <div className="text-[11px] text-content-muted font-mono truncate">
                Command: {frameworkInfo?.recommended_command || "pytest"}
              </div>
            </div>
          </div>

          {/* Test Target Configuration Form */}
          <div className="p-4 border-b border-border-subtle space-y-4">
            <div>
              <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider block mb-1.5">
                Target Type
              </label>
              <div className="grid grid-cols-2 gap-1.5">
                {["FILE", "SYMBOL", "API", "SECURITY"].map((type) => (
                  <button
                    key={type}
                    onClick={() => setTargetType(type)}
                    className={`py-1.5 px-2 rounded-lg border text-xs font-mono transition-colors ${
                      targetType === type
                        ? "bg-accent-primary/10 border-accent-primary text-accent-secondary"
                        : "bg-surface-elevated border-border-subtle text-content-secondary hover:text-content-primary"
                    }`}
                  >
                    {type}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider block mb-1.5">
                Target Identifier
              </label>
              <input
                type="text"
                value={targetIdentifier}
                onChange={(e) => setTargetIdentifier(e.target.value)}
                placeholder="e.g. ui/GamePanel.java"
                className="w-full px-3 py-1.5 text-xs rounded-lg bg-surface-elevated border border-border-subtle text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary font-mono"
              />
            </div>

            <div>
              <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider block mb-1.5">
                Test Categories
              </label>
              <div className="space-y-1.5">
                {TEST_CATEGORIES.map((cat) => {
                  const isChecked = selectedCategories.includes(cat.id);
                  return (
                    <label
                      key={cat.id}
                      onClick={() => toggleCategory(cat.id)}
                      className={`flex items-start gap-2 p-2 rounded-lg border text-xs cursor-pointer transition-all ${
                        isChecked
                          ? "bg-accent-primary/10 border-accent-primary/40 text-accent-secondary"
                          : "bg-surface-elevated/40 border-border-subtle text-content-secondary hover:bg-surface-elevated"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => {}}
                        className="mt-0.5 rounded border-border-subtle text-accent-primary focus:ring-0 bg-surface-elevated"
                      />
                      <div className="flex-1">
                        <div className="font-semibold text-content-primary">{cat.label}</div>
                        <div className="text-[10px] text-content-muted">{cat.desc}</div>
                      </div>
                    </label>
                  );
                })}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider">
                  Test Case Count
                </label>
                <span className="text-xs font-mono text-accent-secondary">{testCount} cases</span>
              </div>
              <input
                type="range"
                min="3"
                max="10"
                value={testCount}
                onChange={(e) => setTestCount(parseInt(e.target.value, 10))}
                className="w-full accent-accent-primary cursor-pointer"
              />
            </div>

            {/* Action Button */}
            <button
              onClick={handleGenerateSuite}
              disabled={isGeneratingSuite}
              className="w-full py-2.5 px-4 rounded-xl bg-accent-primary hover:bg-accent-secondary text-white font-medium text-xs shadow-glow flex items-center justify-center gap-2 transition-all disabled:opacity-50"
            >
              {isGeneratingSuite ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Synthesizing Test Cases...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Generate Test Suite</span>
                </>
              )}
            </button>
          </div>

          {/* Suites History */}
          <div className="flex-1 p-4 space-y-3">
            <div className="text-[11px] font-mono uppercase text-content-muted tracking-wider flex items-center gap-1.5">
              <History className="w-3 h-3" />
              <span>Generated Suites ({suites.length})</span>
            </div>

            {suites.length === 0 ? (
              <div className="p-4 text-center text-xs text-content-muted border border-dashed border-border-subtle rounded-xl">
                No test suites generated yet.
              </div>
            ) : (
              <div className="space-y-2">
                {suites.map((s) => {
                  const isSelected = selectedSuite && selectedSuite.id === s.id;
                  return (
                    <div
                      key={s.id}
                      onClick={() => loadSuiteDetail(s.id)}
                      className={`p-2.5 rounded-xl border text-xs cursor-pointer transition-all ${
                        isSelected
                          ? "bg-accent-primary/10 border-accent-primary text-accent-secondary"
                          : "bg-surface-elevated/40 border-border-subtle text-content-secondary hover:bg-surface-elevated hover:text-content-primary"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-content-primary truncate">{s.title}</span>
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-muted border border-border-subtle">
                          {s.quality_score}/100
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-[10px] text-content-muted font-mono">
                        <span>{s.test_case_count} cases</span>
                        <span>•</span>
                        <span>{new Date(s.created_at).toLocaleDateString()}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* MIDDLE COLUMN: Workspace (Cases / Script / Safe Execution) */}
        <div className="flex-1 flex flex-col h-[calc(100vh-3.5rem)] overflow-hidden bg-canvas">
          {/* Workspace Tabs Bar */}
          <div className="h-10 px-4 border-b border-border-subtle bg-surface-base flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="text-xs font-semibold text-content-primary truncate">
                {selectedSuite ? selectedSuite.title : "Test Suite Workspace"}
              </span>
            </div>

            {/* Workspace View Selector */}
            <div className="flex items-center gap-1 bg-surface-elevated p-0.5 rounded-lg border border-border-subtle">
              <button
                onClick={() => setActiveTab("cases")}
                className={`px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  activeTab === "cases"
                    ? "bg-accent-primary text-white shadow-sm"
                    : "text-content-muted hover:text-content-primary"
                }`}
              >
                <Layers className="w-3 h-3" />
                <span>Test Cases ({selectedSuite?.test_cases?.length || 0})</span>
              </button>
              <button
                onClick={() => setActiveTab("script")}
                className={`px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  activeTab === "script"
                    ? "bg-accent-primary text-white shadow-sm"
                    : "text-content-muted hover:text-content-primary"
                }`}
              >
                <Code2 className="w-3 h-3" />
                <span>Synthesized Script</span>
              </button>
              <button
                onClick={() => setActiveTab("execution")}
                className={`px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  activeTab === "execution"
                    ? "bg-accent-primary text-white shadow-sm"
                    : "text-content-muted hover:text-content-primary"
                }`}
              >
                <Terminal className="w-3 h-3" />
                <span>Run (Safe-Disabled)</span>
              </button>
            </div>
          </div>

          {/* Main Area */}
          <div className="flex-1 overflow-hidden">
            {loadingSuite ? (
              <div className="h-full flex flex-col items-center justify-center gap-3">
                <LoadingSpinner size="md" />
                <span className="text-xs font-mono text-content-muted">Loading test specifications...</span>
              </div>
            ) : !selectedSuite ? (
              <div className="h-full flex flex-col items-center justify-center p-8 text-center text-content-muted space-y-3">
                <TestTube2 className="w-12 h-12 text-content-muted/40" />
                <div className="max-w-md">
                  <h3 className="text-sm font-semibold text-content-primary mb-1">No Test Suite Selected</h3>
                  <p className="text-xs text-content-muted">
                    Configure your test target on the left panel and click "Generate Test Suite" to synthesize comprehensive test cases.
                  </p>
                </div>
              </div>
            ) : activeTab === "cases" ? (
              /* TAB 1: STRUCTURED TEST CASES */
              <div className="h-full overflow-y-auto p-6 space-y-4">
                <div className="flex items-center justify-between pb-2 border-b border-border-subtle">
                  <div>
                    <h2 className="text-sm font-semibold text-content-primary">Structured Test Cases</h2>
                    <p className="text-xs text-content-muted">
                      Synthesized based on verified AST symbols and repository source logic.
                    </p>
                  </div>
                  <button
                    onClick={handleSynthesizeScript}
                    disabled={isGeneratingScript}
                    className="py-1.5 px-3 rounded-lg bg-accent-primary hover:bg-accent-secondary text-white text-xs font-medium flex items-center gap-1.5 transition-colors disabled:opacity-50"
                  >
                    {isGeneratingScript ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        <span>Synthesizing...</span>
                      </>
                    ) : (
                      <>
                        <Code2 className="w-3.5 h-3.5" />
                        <span>Synthesize Test Script</span>
                      </>
                    )}
                  </button>
                </div>

                <div className="space-y-3">
                  {selectedSuite.test_cases?.map((tc) => (
                    <div
                      key={tc.id}
                      className="p-4 rounded-xl bg-surface-base border border-border-subtle hover:border-accent-primary/40 transition-all space-y-2.5 shadow-sm"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-bold text-accent-secondary px-2 py-0.5 rounded bg-accent-primary/10 border border-accent-primary/30">
                            {tc.test_id}
                          </span>
                          <span className="text-sm font-semibold text-content-primary">{tc.title}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-surface-muted text-content-secondary border border-border-subtle uppercase">
                            {tc.category}
                          </span>
                          <span
                            className={`text-[10px] font-mono px-2 py-0.5 rounded border uppercase ${
                              tc.priority === "HIGH"
                                ? "bg-accent-danger/10 text-accent-danger border-accent-danger/30"
                                : "bg-accent-primary/10 text-accent-primary border-accent-primary/30"
                            }`}
                          >
                            {tc.priority}
                          </span>
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-3 text-xs pt-1">
                        <div className="p-2.5 rounded-lg bg-surface-elevated/40 border border-border-subtle space-y-1">
                          <span className="text-[10px] font-mono text-content-muted uppercase">Preconditions</span>
                          <div className="text-content-secondary">{tc.preconditions || "Standard setup"}</div>
                        </div>
                        <div className="p-2.5 rounded-lg bg-surface-elevated/40 border border-border-subtle space-y-1">
                          <span className="text-[10px] font-mono text-content-muted uppercase">Input Payload</span>
                          <div className="text-content-secondary font-mono">{tc.input_data || "N/A"}</div>
                        </div>
                      </div>

                      <div className="p-2.5 rounded-lg bg-surface-elevated/60 border border-border-subtle space-y-1 text-xs">
                        <span className="text-[10px] font-mono text-content-muted uppercase">Expected Output & Assertion</span>
                        <div className="text-content-primary font-medium">{tc.expected_output}</div>
                        {tc.assertion_strategy && (
                          <div className="text-[11px] text-content-muted font-mono pt-1 border-t border-border-subtle">
                            Strategy: {tc.assertion_strategy}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : activeTab === "script" ? (
              /* TAB 2: SYNTHESIZED TEST SCRIPT & APPROVAL */
              <div className="h-full flex flex-col">
                {!currentScript ? (
                  <div className="h-full flex flex-col items-center justify-center p-8 text-center space-y-3">
                    <Code2 className="w-12 h-12 text-content-muted/40" />
                    <div className="max-w-md">
                      <h3 className="text-sm font-semibold text-content-primary mb-1">No Script Synthesized Yet</h3>
                      <p className="text-xs text-content-muted mb-4">
                        Convert this suite's test cases into an idiomatic executable test script matching your framework conventions.
                      </p>
                      <button
                        onClick={handleSynthesizeScript}
                        disabled={isGeneratingScript}
                        className="py-2 px-4 rounded-xl bg-accent-primary hover:bg-accent-secondary text-white text-xs font-medium flex items-center gap-2 mx-auto shadow-glow transition-all disabled:opacity-50"
                      >
                        {isGeneratingScript ? (
                          <>
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            <span>Synthesizing...</span>
                          </>
                        ) : (
                          <>
                            <Sparkles className="w-3.5 h-3.5" />
                            <span>Synthesize Script</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="h-full flex flex-col">
                    {/* Script Metadata & Approval Banner */}
                    <div className="p-3 border-b border-border-subtle bg-surface-base flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <span className="text-xs font-mono font-semibold text-content-primary">
                          {currentScript.filename}
                        </span>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                            currentScript.safety_status === "STATIC_CHECKS_PASSED"
                              ? "bg-accent-success/10 text-accent-success border-accent-success/30"
                              : "bg-accent-danger/10 text-accent-danger border-accent-danger/30"
                          }`}
                        >
                          {currentScript.safety_status}
                        </span>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                            currentScript.approval_status === "APPROVED_WRITTEN"
                              ? "bg-accent-success/10 text-accent-success border-accent-success/30"
                              : currentScript.approval_status === "REJECTED"
                              ? "bg-accent-danger/10 text-accent-danger border-accent-danger/30"
                              : "bg-accent-warning/10 text-accent-warning border-accent-warning/30"
                          }`}
                        >
                          {currentScript.approval_status}
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          onClick={handleCopyScript}
                          className="px-2.5 py-1 rounded-lg border border-border-subtle bg-surface-elevated hover:bg-surface-muted text-xs font-medium text-content-secondary flex items-center gap-1.5 transition-colors"
                        >
                          {copiedScript ? <Check className="w-3.5 h-3.5 text-accent-success" /> : <Copy className="w-3.5 h-3.5" />}
                          <span>{copiedScript ? "Copied" : "Copy"}</span>
                        </button>

                        {currentScript.approval_status === "PENDING" && (
                          <>
                            <button
                              onClick={() => handleApproveScript(false)}
                              disabled={isApproving}
                              className="px-2.5 py-1 rounded-lg border border-accent-danger/30 bg-accent-danger/10 hover:bg-accent-danger/20 text-xs font-medium text-accent-danger flex items-center gap-1.5 transition-colors disabled:opacity-50"
                            >
                              <XCircle className="w-3.5 h-3.5" />
                              <span>Reject</span>
                            </button>
                            <button
                              onClick={() => handleApproveScript(true)}
                              disabled={isApproving || currentScript.safety_status !== "STATIC_CHECKS_PASSED"}
                              className="px-3 py-1 rounded-lg bg-accent-success hover:bg-accent-success/90 text-white text-xs font-medium flex items-center gap-1.5 shadow-sm transition-colors disabled:opacity-50"
                            >
                              {isApproving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                              <span>Approve & Write to Vault</span>
                            </button>
                          </>
                        )}
                      </div>
                    </div>

                    {/* Monaco Editor */}
                    <div className="flex-1">
                      <Editor
                        height="100%"
                        language={frameworkInfo?.language === "java" ? "java" : frameworkInfo?.language === "python" ? "python" : "javascript"}
                        theme="vs-dark"
                        value={currentScript.script_content}
                        options={{
                          minimap: { enabled: false },
                          fontSize: 13,
                          readOnly: true,
                          scrollBeyondLastLine: false,
                        }}
                      />
                    </div>
                  </div>
                )}
              </div>
            ) : (
              /* TAB 3: SAFE-DISABLED EXECUTION */
              <div className="h-full overflow-y-auto p-8 max-w-3xl mx-auto space-y-6">
                {/* Shield Alert Banner */}
                <div className="p-4 rounded-xl bg-accent-warning/10 border border-accent-warning/30 space-y-2">
                  <div className="flex items-center gap-2 text-accent-warning font-semibold text-sm">
                    <ShieldAlert className="w-4 h-4" />
                    <span>Safe-Disabled Test Execution Mode</span>
                  </div>
                  <p className="text-xs text-content-secondary leading-relaxed">
                    In compliance with CodeMentor AI Phase 6 & Phase 7 security invariants, untrusted test execution is strictly isolated.
                    Tests are <strong>not executed directly on your host machine</strong> without a confirmed container sandbox.
                  </p>
                </div>

                {/* Local Terminal Run Instructions */}
                <div className="p-5 rounded-xl bg-surface-elevated border border-border-subtle space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Terminal className="w-4 h-4 text-accent-primary" />
                      <span className="text-xs font-mono font-semibold text-content-primary">
                        Recommended Local Run Command
                      </span>
                    </div>
                    <button
                      onClick={() => handleCopyCommand(frameworkInfo?.recommended_command || "pytest")}
                      className="px-2.5 py-1 rounded border border-border-subtle bg-surface-base hover:bg-surface-muted text-xs font-mono text-content-secondary flex items-center gap-1.5 transition-colors"
                    >
                      {copiedCommand ? <Check className="w-3 h-3 text-accent-success" /> : <Copy className="w-3 h-3" />}
                      <span>{copiedCommand ? "Copied" : "Copy Command"}</span>
                    </button>
                  </div>

                  <div className="p-3 rounded-lg bg-surface-base border border-border-subtle font-mono text-xs text-accent-secondary overflow-x-auto">
                    $ {frameworkInfo?.recommended_command || "pytest"}
                  </div>

                  {/* Security Sandbox Advisory Banner */}
                  <div className="p-3 rounded-lg bg-accent-warning/10 border border-accent-warning/30 flex items-start gap-2.5 text-xs text-accent-warning">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <p className="font-semibold text-[11px] uppercase tracking-wide">Developer Sandbox Notice</p>
                      <p className="text-[11px] leading-relaxed text-accent-warning/90">
                        Never execute untrusted repository test suites directly on your developer host machine without isolation. Always execute test commands inside an ephemeral disposable container or sandbox environment.
                      </p>
                    </div>
                  </div>

                  <p className="text-[11px] text-content-muted leading-relaxed">
                    Execute inside the isolated repository vault directory: <code className="text-content-primary">{project?.local_path}</code>
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: Test Quality Analyzer & Radar */}
        <div className="w-80 border-l border-border-subtle bg-surface-base/50 flex flex-col h-[calc(100vh-3.5rem)] overflow-y-auto p-4 space-y-5">
          {/* Quality Score Meter */}
          <div className="p-4 rounded-xl bg-surface-elevated border border-border-subtle space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider">
                Test Quality Score
              </span>
              <Activity className="w-4 h-4 text-accent-primary" />
            </div>

            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-bold font-mono text-content-primary">
                {qualityReport?.quality_score || selectedSuite?.quality_score || 0}
              </span>
              <span className="text-xs text-content-muted font-mono">/ 100</span>
              <span className="text-xs text-accent-success font-medium ml-auto">
                {(qualityReport?.quality_score || 0) >= 80 ? "Grade A" : "Grade B"}
              </span>
            </div>

            <div className="w-full h-1.5 rounded-full bg-surface-muted overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-accent-primary to-accent-success rounded-full transition-all duration-500"
                style={{
                  width: `${Math.min(100, qualityReport?.quality_score || selectedSuite?.quality_score || 0)}%`,
                }}
              />
            </div>
          </div>

          {/* Detailed Sub-Metrics */}
          <div className="space-y-3">
            <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider block">
              Multi-Dimensional Metrics
            </span>

            <div className="space-y-2 text-xs">
              <div className="p-2.5 rounded-lg bg-surface-elevated/70 border border-border-subtle flex items-center justify-between">
                <span className="text-content-secondary">Assertion Density</span>
                <span className="font-mono font-semibold text-content-primary">
                  {qualityReport?.assertion_density || 2.0} / test
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface-elevated/70 border border-border-subtle flex items-center justify-between">
                <span className="text-content-secondary">Edge-Case Ratio</span>
                <span className="font-mono font-semibold text-content-primary">
                  {Math.round((qualityReport?.edge_case_ratio || 0.4) * 100)}%
                </span>
              </div>
              <div className="p-2.5 rounded-lg bg-surface-elevated/70 border border-border-subtle flex items-center justify-between">
                <span className="text-content-secondary">Negative Path Ratio</span>
                <span className="font-mono font-semibold text-content-primary">
                  {Math.round((qualityReport?.negative_test_ratio || 0.2) * 100)}%
                </span>
              </div>
            </div>
          </div>

          {/* Missing Scenario Warnings */}
          <div className="space-y-2 pt-2 border-t border-border-subtle">
            <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider block mb-1">
              Coverage Analysis
            </span>

            {qualityReport?.missing_scenarios?.length > 0 ? (
              <div className="space-y-2">
                {qualityReport.missing_scenarios.map((scenario, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-lg bg-accent-warning/10 border border-accent-warning/30 text-xs text-accent-warning flex items-start gap-2"
                  >
                    <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
                    <span>{scenario}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-2.5 rounded-lg bg-accent-success/10 border border-accent-success/30 text-xs text-accent-success flex items-center gap-2">
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                <span>All key edge and negative paths covered.</span>
              </div>
            )}
          </div>

          {/* Improvement Advice */}
          {qualityReport?.improvement_advice && (
            <div className="space-y-2 pt-2 border-t border-border-subtle">
              <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider block">
                Improvement Advice
              </span>
              <p className="text-xs text-content-secondary leading-relaxed p-2.5 rounded-lg bg-surface-elevated/40 border border-border-subtle">
                {qualityReport.improvement_advice}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default TestGenerationPage;
