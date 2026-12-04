package modelsmetadata

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

// MODELS_METADATA_GRAMMAR and MODELS_METADATA_EXAMPLES override the in-repo defaults, so this test
// also runs where the package is copied into a host tree.
func path(env, fallback string) string {
	if value := os.Getenv(env); value != "" {
		return value
	}
	return fallback
}

func load(t *testing.T) *Grammar {
	t.Helper()
	table, err := os.ReadFile(path("MODELS_METADATA_GRAMMAR", "../grammar.v0.paths.tsv"))
	if err != nil {
		t.Fatal(err)
	}
	return ParseGrammar(string(table))
}

func TestCleanDocumentHasNoWarnings(t *testing.T) {
	raw, err := os.ReadFile(filepath.Join(path("MODELS_METADATA_EXAMPLES", "../../examples"), "facts/openai.gpt-6.1-sol.api.json"))
	if err != nil {
		t.Fatal(err)
	}
	var document any
	if err := json.Unmarshal(raw, &document); err != nil {
		t.Fatal(err)
	}
	if warnings := load(t).Check(document, ""); len(warnings) != 0 {
		t.Fatalf("clean document warned: %v", warnings)
	}
}

func TestOutsideGrammarWarns(t *testing.T) {
	document := map[string]any{
		"bogus":       1,
		"rate_limits": map[string]any{"concurrency": map[string]any{"scope": "galaxy", "requests": "many"}},
	}
	warnings := load(t).Check(document, "")
	if len(warnings) != 3 {
		t.Fatalf("want 3 warnings, got %v", warnings)
	}
}

func TestListingItemOnlyChecksTheExtension(t *testing.T) {
	grammar := load(t)
	item := map[string]any{"id": "vendor-native", "object": "model", "describedby": []any{
		map[string]any{"mediaType": "application/json", "digest": "sha256:abc", "size": 3.0},
	}}
	if warnings := grammar.CheckListingItem(item); len(warnings) != 0 {
		t.Fatalf("extension warned: %v", warnings)
	}
}
