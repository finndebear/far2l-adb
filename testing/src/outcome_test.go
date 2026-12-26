package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSmokeOutcome(t *testing.T) {
	initVM()
	file := filepath.Join(t.TempDir(), "test.js")
	if err := os.WriteFile(file, []byte("0;"), 0600); err != nil {
		t.Fatal(err)
	}
	runTest(file)
	if err := os.WriteFile(file, []byte("7;"), 0600); err != nil {
		t.Fatal(err)
	}
	defer func() {
		if message, ok := recover().(string); !ok || !strings.Contains(message, "[FAILED] Error 7") {
			t.Fatalf("nonzero result did not fail the test: %q", message)
		}
	}()
	runTest(file)
}
