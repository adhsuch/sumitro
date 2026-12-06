package integration

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"strings"
	"time"
)

// Config holds connection settings for the SUMITRO <-> ARTEX integration bridge.
type Config struct {
	ArtexBaseURL   string
	ArtexAPIToken  string
	SumitroBaseURL string
	HTTPTimeout    time.Duration
}

// ConfigFromEnv loads bridge configuration from environment variables.
func ConfigFromEnv() Config {
	artexURL := strings.TrimRight(os.Getenv("ARTEX_BASE_URL"), "/")
	if artexURL == "" {
		artexURL = "http://localhost:8787"
	}
	sumitroURL := strings.TrimRight(os.Getenv("SUMITRO_BASE_URL"), "/")
	if sumitroURL == "" {
		sumitroURL = "http://localhost:8000/api/v1"
	}
	return Config{
		ArtexBaseURL:   artexURL,
		ArtexAPIToken:  os.Getenv("ARTEX_API_TOKEN"),
		SumitroBaseURL: sumitroURL,
		HTTPTimeout:    15 * time.Second,
	}
}

// InvestigationRequest is emitted by SUMITRO when Layer 2 confirms a new judol domain
// and escalates it to ARTEX for deep autonomous syndicate & infrastructure mapping.
type InvestigationRequest struct {
	Domain        string   `json:"domain"`
	ClusterID     string   `json:"cluster_id,omitempty"`
	Confidence    float64  `json:"confidence"`
	Reason        string   `json:"reason"`
	MatchedFields []string `json:"matched_fields,omitempty"`
	Goal          string   `json:"goal"`
}

// DiscoveredAsset represents a sibling/mirror domain or infrastructure node
// uncovered by ARTEX's Asset Graph & Worker agents to be fed back into SUMITRO Layer 1.
type DiscoveredAsset struct {
	Domain       string   `json:"domain"`
	SourceTaskID string   `json:"source_task_id"`
	EvidenceRef  string   `json:"evidence_ref,omitempty"`
	Relations    []string `json:"relations,omitempty"`
}

// Bridge provides HTTP helpers connecting SUMITRO API (:8000) and ARTEX Engine (:8787).
type Bridge struct {
	cfg    Config
	client *http.Client
}

// NewBridge initializes a Bridge with the given Config.
func NewBridge(cfg Config) *Bridge {
	timeout := cfg.HTTPTimeout
	if timeout <= 0 {
		timeout = 15 * time.Second
	}
	return &Bridge{
		cfg:    cfg,
		client: &http.Client{Timeout: timeout},
	}
}

// Enabled returns true when ARTEX_BASE_URL and ARTEX_API_TOKEN are configured.
func (b *Bridge) Enabled() bool {
	return b.cfg.ArtexBaseURL != "" && b.cfg.ArtexAPIToken != ""
}

// TriggerInvestigation dispatches a confirmed judol domain from SUMITRO to ARTEX
// so ARTEX's planner + sandboxed workers can map mirror domains, redirects, and hosting assets.
func (b *Bridge) TriggerInvestigation(ctx context.Context, req InvestigationRequest) error {
	if !b.Enabled() {
		return fmt.Errorf("artex bridge disabled: set ARTEX_BASE_URL and ARTEX_API_TOKEN")
	}
	if req.Goal == "" {
		req.Goal = fmt.Sprintf(
			"Map infrastructure, mirror domains, redirect chains, and shared hosting assets linked to confirmed judol domain %s (reason: %s).",
			req.Domain, req.Reason,
		)
	}

	payload := map[string]any{
		"name":        fmt.Sprintf("SUMITRO Intel: %s", req.Domain),
		"target":      req.Domain,
		"description": req.Goal,
		"metadata": map[string]any{
			"source":         "sumitro-layer2",
			"cluster_id":     req.ClusterID,
			"confidence":     req.Confidence,
			"matched_fields": req.MatchedFields,
		},
	}

	body, err := json.Marshal(payload)
	if err != nil {
		return fmt.Errorf("marshal investigation payload: %w", err)
	}

	httpReq, err := http.NewRequestWithContext(ctx, http.MethodPost, b.cfg.ArtexBaseURL+"/api/tasks", bytes.NewReader(body))
	if err != nil {
		return fmt.Errorf("create artex request: %w", err)
	}
	httpReq.Header.Set("Content-Type", "application/json")
	httpReq.Header.Set("Authorization", "Bearer "+b.cfg.ArtexAPIToken)

	resp, err := b.client.Do(httpReq)
	if err != nil {
		return fmt.Errorf("dispatch artex task: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return fmt.Errorf("artex returned HTTP %d", resp.StatusCode)
	}
	return nil
}

// FeedBackToSumitro sends a domain discovered by ARTEX into SUMITRO's /fingerprint endpoint
// so Layer 1 scores it against known clusters and propagates blocks in real time.
func (b *Bridge) FeedBackToSumitro(ctx context.Context, asset DiscoveredAsset) error {
	body, err := json.Marshal(map[string]string{"domain": asset.Domain})
	if err != nil {
		return fmt.Errorf("marshal sumitro fingerprint payload: %w", err)
	}

	httpReq, err := http.NewRequestWithContext(ctx, http.MethodPost, b.cfg.SumitroBaseURL+"/fingerprint", bytes.NewReader(body))
	if err != nil {
		return fmt.Errorf("create sumitro request: %w", err)
	}
	httpReq.Header.Set("Content-Type", "application/json")

	resp, err := b.client.Do(httpReq)
	if err != nil {
		return fmt.Errorf("post sumitro fingerprint: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return fmt.Errorf("sumitro returned HTTP %d", resp.StatusCode)
	}
	return nil
}
