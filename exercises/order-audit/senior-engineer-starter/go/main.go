// Order audit v1 service: GET /findings runs the audit on store.db and returns the results.
package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
)

func env(name, dflt string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return dflt
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

func newMux(dbPath string) *http.ServeMux {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/health", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /findings", func(w http.ResponseWriter, r *http.Request) {
		findings, err := Run(dbPath, r.URL.Query().Get("since"))
		if err != nil {
			writeJSON(w, http.StatusInternalServerError, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, http.StatusOK, map[string]any{"findings": findings})
	})
	return mux
}

func main() {
	addr := ":" + env("PORT", "8080")
	log.Printf("order audit listening on %s", addr)
	log.Fatal(http.ListenAndServe(addr, newMux(env("STORE_DB", "../data/store.db"))))
}
