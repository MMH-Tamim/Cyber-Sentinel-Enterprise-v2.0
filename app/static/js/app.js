"use strict";

const input = document.getElementById("draft-input");
const count = document.getElementById("post-count");
const analyzeButton = document.getElementById("analyze-button");
const inputError = document.getElementById("input-error");
const resultsSection = document.getElementById("results-section");
const csvInput = document.getElementById("csv-file");

const themeToggle = document.getElementById("theme-toggle");
const THEME_STORAGE_KEY = "cyber-sentinel-enterprise-v2.0-theme";

function initialTheme() {
  try {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch (error) {
    // Storage may be disabled by browser policy; use a non-persistent preference.
  }
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

function applyTheme(theme, persist = false) {
  const selected = theme === "light" ? "light" : "dark";
  document.body.dataset.theme = selected;
  document.documentElement.style.colorScheme = selected;
  const nextAction = selected === "dark" ? "Switch to white mode" : "Switch to dark mode";
  themeToggle.textContent = nextAction;
  themeToggle.setAttribute("aria-label", nextAction);
  themeToggle.setAttribute("aria-pressed", String(selected === "light"));
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.setAttribute("content", selected === "light" ? "#f4f7fb" : "#101a2b");
  if (persist) {
    try { localStorage.setItem(THEME_STORAGE_KEY, selected); } catch (error) { /* Theme remains active for this page. */ }
  }
}

applyTheme(initialTheme());
themeToggle.addEventListener("click", () => {
  applyTheme(document.body.dataset.theme === "dark" ? "light" : "dark", true);
});
let latestResult = null;
let latestRequest = null;
let latestRecommendations = [];
let latestRecommendationCount = 0;
let recommendationOffset = 0;
let requestSequence = 0;
const FINDING_PAGE_SIZE = 100;
const RECOMMENDATION_PAGE_SIZE = 50;
const MAX_CONTEXT_NOTES_DISPLAY = 100;

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = String(text);
  return element;
}

function parseDrafts() {
  return input.value.split(/\n\s*\n+/).map((part) => part.trim()).filter(Boolean)
    .map((text, index) => ({ id: `Draft ${index + 1}`, text }));
}

function updateCount() {
  count.textContent = String(parseDrafts().length);
}

function showError(message) {
  inputError.textContent = message;
  inputError.hidden = !message;
}

function appendEmpty(container, message) {
  container.appendChild(makeElement("p", "empty-state", message));
}

function renderFindings(result) {
  const container = document.getElementById("findings-list");
  container.replaceChildren();
  document.getElementById("shown-count").textContent = String(result.findings_count || 0);
  const offset = result.findings_offset || 0;
  const pageSize = result.findings_limit || 1000;
  const total = result.total_findings_count || 0;
  document.getElementById("previous-findings").disabled = offset <= 0;
  document.getElementById("next-findings").disabled = !result.findings_has_more;
  document.getElementById("finding-page-label").textContent = `Page ${Math.floor(offset / pageSize) + 1} of ${Math.max(1, Math.ceil(total / pageSize))}`;
  if (!result.findings || result.findings.length === 0) {
    appendEmpty(container, "No supported pattern was detected in the supplied drafts. This is not proof that the sequence is safe; review every post manually.");
    return;
  }
  for (const finding of result.findings) {
    const card = makeElement("article", "finding-card");
    const top = makeElement("div", "finding-top");
    top.appendChild(makeElement("h4", "", finding.category));
    const impact = makeElement("span", `impact impact-${String(finding.potential_impact || "low").toLowerCase()}`, finding.potential_impact || "Review");
    top.appendChild(impact);
    card.appendChild(top);
    card.appendChild(makeElement("p", "", finding.possible_inference || "A possible privacy inference was detected."));
    card.appendChild(makeElement("p", "", finding.why_a_viewer_might_infer_it || ""));
    const meta = makeElement("div", "finding-meta");
    meta.appendChild(makeElement("span", "tag", `${finding.supporting_post_count || 0} supporting drafts`));
    meta.appendChild(makeElement("span", "tag", `Confidence: ${finding.evidence_strength || "Unrated"}`));
    meta.appendChild(makeElement("span", "tag", `Subject: ${finding.affected_subject || "author"}`));
    card.appendChild(meta);
    if (finding.evidence && finding.evidence.length) {
      const evidence = makeElement("div", "evidence");
      evidence.appendChild(makeElement("strong", "", "SUPPORTING EVIDENCE"));
      for (const item of finding.evidence) {
        evidence.appendChild(makeElement("blockquote", "", `${item.post_id}: ${item.excerpt}`));
      }
      if (finding.evidence_truncated) {
        evidence.appendChild(makeElement("small", "", `Showing ${finding.evidence.length} of ${finding.evidence_count} supporting excerpts. All post IDs remain in the analysis export.`));
      }
      card.appendChild(evidence);
    }
    if (finding.precautions) card.appendChild(makeElement("p", "", `Suggested precaution: ${finding.precautions}`));
    if (finding.important_limit) card.appendChild(makeElement("p", "", `Limit: ${finding.important_limit}`));
    container.appendChild(card);
  }
  if (result.findings_truncated) {
    const warning = makeElement("p", "empty-state", `The report displays ${result.findings_count} of ${result.total_findings_count} findings. Export the JSON report to preserve the complete result set.`);
    container.appendChild(warning);
  }
}

function renderRecommendations(result) {
  const container = document.getElementById("recommendations-list");
  container.replaceChildren();
  const recommendations = result.recommendations || [];
  document.getElementById("recommendation-count").textContent = String(result.recommendation_count || 0);
  const pageCount = Math.max(1, Math.ceil(recommendations.length / RECOMMENDATION_PAGE_SIZE));
  const pageIndex = Math.min(Math.floor(recommendationOffset / RECOMMENDATION_PAGE_SIZE), pageCount - 1);
  recommendationOffset = pageIndex * RECOMMENDATION_PAGE_SIZE;
  document.getElementById("previous-recommendations").disabled = recommendationOffset <= 0;
  document.getElementById("next-recommendations").disabled = recommendationOffset + RECOMMENDATION_PAGE_SIZE >= recommendations.length;
  document.getElementById("recommendation-page-label").textContent = `Page ${pageIndex + 1} of ${pageCount}`;
  if (recommendations.length === 0) {
    appendEmpty(container, "No post-specific replacement was required by the detected findings. Review the complete analysis before publishing.");
    return;
  }

  const entityLabels = {
    person: "Person", place: "Place", place_alias: "Place alias", place_category: "Place type",
    organization: "Organization", address: "Address", email: "Email", phone: "Phone",
    time: "Time", weekday: "Weekday", date: "Date",
  };
  const copySuggestion = async (text, button) => {
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = "Copied";
    } catch (error) {
      button.textContent = "Copy unavailable";
    }
  };

  for (const recommendation of recommendations.slice(recommendationOffset, recommendationOffset + RECOMMENDATION_PAGE_SIZE)) {
    const card = makeElement("article", "recommendation-card");
    const heading = makeElement("div", "rewrite-heading");
    heading.appendChild(makeElement("h4", "", `Draft ${recommendation.post_id}`));
    const verified = recommendation.status === "suggestion_generated"
      && recommendation.post_rewrite_screening
      && recommendation.post_rewrite_screening.status === "zero_detected_residuals";
    heading.appendChild(makeElement("span", verified ? "rewrite-status rewrite-status-safe" : "rewrite-status", verified ? "0 detected residuals" : "Review wording"));
    card.appendChild(heading);

    card.appendChild(makeElement("div", "draft-label", "BEST READY-TO-POST VERSION"));
    card.appendChild(makeElement("div", "draft-text suggested rewrite-primary", recommendation.suggested_rewrite || ""));
    const primaryActions = makeElement("div", "rewrite-actions");
    const primaryCopy = makeElement("button", "copy-button", "Copy recommended version");
    primaryCopy.type = "button";
    primaryCopy.addEventListener("click", () => copySuggestion(recommendation.suggested_rewrite || "", primaryCopy));
    primaryActions.appendChild(primaryCopy);
    card.appendChild(primaryActions);

    const targets = recommendation.redaction_targets || [];
    if (targets.length) {
      const targetPanel = makeElement("div", "rewrite-targets");
      targetPanel.appendChild(makeElement("strong", "", "TYPED DETAILS GENERALIZED"));
      const targetList = makeElement("div", "target-list");
      for (const target of targets) {
        const typeName = entityLabels[target.type] || "Sensitive detail";
        targetList.appendChild(makeElement("span", "target-chip", `${typeName}: ${target.value}`));
      }
      targetPanel.appendChild(targetList);
      card.appendChild(targetPanel);
    }

    const alternatives = recommendation.alternatives || [];
    if (alternatives.length) {
      card.appendChild(makeElement("div", "draft-label alternatives-label", "OTHER DISTINCT VERSIONS"));
      const alternativeList = makeElement("div", "alternative-list");
      alternatives.forEach((alternative, index) => {
        const item = makeElement("div", "alternative-item");
        item.appendChild(makeElement("p", "", alternative));
        const button = makeElement("button", "copy-button copy-button-small", `Copy option ${index + 1}`);
        button.type = "button";
        button.addEventListener("click", () => copySuggestion(alternative, button));
        item.appendChild(button);
        alternativeList.appendChild(item);
      });
      card.appendChild(alternativeList);
    }

    const originalDetails = document.createElement("details");
    originalDetails.className = "original-draft-details";
    originalDetails.appendChild(makeElement("summary", "", "View original draft"));
    originalDetails.appendChild(makeElement("div", "draft-text", recommendation.original_text || ""));
    card.appendChild(originalDetails);

    card.appendChild(makeElement("p", "rewrite-footnote", "The scan found no remaining known cue from this finding in the replacement. This is not a guarantee against information outside the submitted drafts or patterns the system cannot recognize."));
    if (recommendation.media_actions && recommendation.media_actions.length) {
      for (const action of recommendation.media_actions) card.appendChild(makeElement("p", "rewrite-footnote", action));
    }
    container.appendChild(card);
  }
}

function renderNotes(result) {
  const container = document.getElementById("context-notes");
  const list = document.getElementById("limitations-list");
  container.replaceChildren();
  list.replaceChildren();
  const notes = [...(result.context_notes || []), ...(result.data_quality_warnings || [])];
  for (const note of notes.slice(0, MAX_CONTEXT_NOTES_DISPLAY)) {
    container.appendChild(makeElement("div", "context-note", note.message || note.code));
  }
  if (notes.length > MAX_CONTEXT_NOTES_DISPLAY) {
    container.appendChild(makeElement("p", "metric-sub", `Showing ${MAX_CONTEXT_NOTES_DISPLAY} of ${notes.length} context/data-quality notes. The complete JSON export retains all notes.`));
  }
  if (!notes.length) container.appendChild(makeElement("p", "metric-sub", "No context or data-quality notes."));
  for (const limitation of result.limitations || []) list.appendChild(makeElement("li", "", limitation));
}

function renderResults(result) {
  latestResult = result;
  document.getElementById("result-summary").textContent = result.summary || "Analysis completed.";
  document.getElementById("risk-score").replaceChildren(document.createTextNode(String(result.risk_score || 0)), makeElement("span", "", "/100"));
  const level = document.getElementById("risk-level");
  level.textContent = result.risk_level || "Low";
  level.className = `risk-label risk-${String(result.risk_level || "low").toLowerCase()}`;
  document.getElementById("finding-count").textContent = String(result.total_findings_count || 0);
  document.getElementById("reviewed-count").textContent = String(result.post_count || 0);
  document.getElementById("rewrite-count").textContent = String(result.recommendation_count || 0);
  renderFindings(result);
  renderRecommendations(result);
  renderNotes(result);
  resultsSection.hidden = false;
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function analyze(payload, contentType = "application/json", offset = 0, remember = true) {
  const requestId = ++requestSequence;
  showError("");
  if (remember) {
    latestRequest = { body: payload, contentType };
    latestResult = null;
    latestRecommendations = [];
    latestRecommendationCount = 0;
    recommendationOffset = 0;
    resultsSection.hidden = true;
  }
  analyzeButton.disabled = true;
  analyzeButton.querySelector("span:first-child").textContent = "Analyzing…";
  try {
    const endpoint = contentType === "text/csv" ? "/api/analyze-csv" : "/api/analyze";
    const query = new URLSearchParams({ findings_offset: String(offset), findings_limit: String(FINDING_PAGE_SIZE), include_recommendations: String(remember) });
    const response = await fetch(`${endpoint}?${query.toString()}`, {
      method: "POST", headers: { "Content-Type": contentType }, body: payload,
      credentials: "same-origin", cache: "no-store",
    });
    const body = await response.json();
    if (requestId !== requestSequence) return;
    if (!response.ok) {
      const detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail || body);
      throw new Error(detail || `Request failed (${response.status}).`);
    }
    if (remember) {
      latestRecommendations = body.recommendations || [];
      latestRecommendationCount = body.recommendation_count || 0;
    } else {
      body.recommendations = latestRecommendations;
      body.recommendation_count = latestRecommendationCount;
      body.recommendations_omitted = false;
    }
    renderResults(body);
  } catch (error) {
    if (requestId === requestSequence) {
      showError(error instanceof Error ? error.message : "The analysis request failed.");
    }
  } finally {
    if (requestId === requestSequence) {
      analyzeButton.disabled = false;
      analyzeButton.querySelector("span:first-child").textContent = "Analyze sequence";
    }
  }
}

input.addEventListener("input", updateCount);
analyzeButton.addEventListener("click", () => {
  const posts = parseDrafts();
  if (!posts.length) {
    showError("Add at least one draft before starting the analysis.");
    input.focus();
    return;
  }
  analyze(JSON.stringify({ posts }));
});

document.getElementById("clear-button").addEventListener("click", () => {
  requestSequence += 1;
  latestResult = null;
  latestRequest = null;
  latestRecommendations = [];
  latestRecommendationCount = 0;
  recommendationOffset = 0;
  resultsSection.hidden = true;
  analyzeButton.disabled = false;
  analyzeButton.querySelector("span:first-child").textContent = "Analyze sequence";
  input.value = "";
  updateCount();
  showError("");
  input.focus();
});

document.getElementById("sample-button").addEventListener("click", async () => {
  showError("");
  try {
    const response = await fetch("/samples/test_cases.json", { cache: "no-store" });
    if (!response.ok) throw new Error("Sample sequence could not be loaded.");
    const sample = await response.json();
    input.value = sample.posts.map((post) => post.text).join("\n\n");
    updateCount();
  } catch (error) {
    showError(error.message || "Sample sequence could not be loaded.");
  }
});

csvInput.addEventListener("change", async () => {
  const file = csvInput.files && csvInput.files[0];
  if (!file) return;
  if (file.size > 25 * 1024 * 1024) {
    showError("CSV files must be 25 MiB or smaller.");
    csvInput.value = "";
    return;
  }
  try {
    const csv = await file.text();
    await analyze(csv, "text/csv");
  } finally {
    csvInput.value = "";
  }
});

document.getElementById("previous-findings").addEventListener("click", () => {
  if (!latestResult || !latestRequest || !latestResult.findings_has_previous) return;
  const size = latestResult.findings_limit || FINDING_PAGE_SIZE;
  analyze(latestRequest.body, latestRequest.contentType, Math.max(0, (latestResult.findings_offset || 0) - size), false);
});

document.getElementById("next-findings").addEventListener("click", () => {
  if (!latestResult || !latestRequest || !latestResult.findings_has_more) return;
  const size = latestResult.findings_limit || FINDING_PAGE_SIZE;
  analyze(latestRequest.body, latestRequest.contentType, (latestResult.findings_offset || 0) + size, false);
});

document.getElementById("previous-recommendations").addEventListener("click", () => {
  if (!latestResult || recommendationOffset <= 0) return;
  recommendationOffset = Math.max(0, recommendationOffset - RECOMMENDATION_PAGE_SIZE);
  renderRecommendations(latestResult);
});

document.getElementById("next-recommendations").addEventListener("click", () => {
  if (!latestResult || recommendationOffset + RECOMMENDATION_PAGE_SIZE >= (latestResult.recommendations || []).length) return;
  recommendationOffset += RECOMMENDATION_PAGE_SIZE;
  renderRecommendations(latestResult);
});

async function buildCompleteExport() {
  if (!latestResult || !latestRequest) return null;
  const total = latestResult.total_findings_count || 0;
  const recommendations = latestRecommendations;
  const pageSize = 1000;
  let base = null;
  const allFindings = [];
  const nodeMap = new Map();
  const edgeMap = new Map();
  let graphTruncated = false;
  const endpoint = latestRequest.contentType === "text/csv" ? "/api/analyze-csv" : "/api/analyze";
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  for (let page = 0; page < pageCount; page += 1) {
    const query = new URLSearchParams({ findings_offset: String(page * pageSize), findings_limit: String(pageSize), include_recommendations: "false" });
    const response = await fetch(`${endpoint}?${query.toString()}`, {
      method: "POST", headers: { "Content-Type": latestRequest.contentType }, body: latestRequest.body,
      credentials: "same-origin", cache: "no-store",
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail || "A finding page could not be exported.");
    if (!base) base = body;
    allFindings.push(...(body.findings || []));
    const graph = body.evidence_graph || {};
    graphTruncated = graphTruncated || Boolean(graph.truncated);
    for (const node of graph.nodes || []) {
      if (nodeMap.has(node.id)) continue;
      if (nodeMap.size < 10000) nodeMap.set(node.id, node);
      else graphTruncated = true;
    }
    for (const edge of graph.edges || []) {
      const key = `${edge.source}|${edge.target}|${edge.relation}|${edge.subject || ""}`;
      if (edgeMap.has(key)) continue;
      if (!nodeMap.has(edge.source) || !nodeMap.has(edge.target)) {
        graphTruncated = true;
        continue;
      }
      if (edgeMap.size < 25000) edgeMap.set(key, edge);
      else graphTruncated = true;
    }
  }
  const complete = { ...base, findings: allFindings, recommendations, recommendation_count: latestRecommendationCount, findings_offset: 0,
    findings_count: total, findings_limit: total, findings_has_previous: false, findings_has_more: false,
    findings_truncated: false, recommendations_omitted: false,
    export_note: "All findings and recommendations were retrieved. The evidence graph is bounded separately and may be truncated." };
  complete.evidence_graph = { nodes: Array.from(nodeMap.values()), edges: Array.from(edgeMap.values()),
    node_count: nodeMap.size, edge_count: edgeMap.size, truncated: graphTruncated };
  complete.performance = { ...complete.performance, export_pages: pageCount };
  return complete;
}

document.getElementById("export-button").addEventListener("click", async () => {
  if (!latestResult) return;
  const button = document.getElementById("export-button");
  button.disabled = true;
  button.textContent = "Preparing JSON…";
  try {
    const report = await buildCompleteExport();
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "cyber-sentinel-analysis-v2.0.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  } catch (error) {
    showError(error instanceof Error ? error.message : "The complete report could not be exported.");
  } finally {
    button.disabled = false;
    button.textContent = "Export JSON ↓";
  }
});

updateCount();
