package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"strconv"
)

type server struct {
	db *sql.DB
}

// newServer registers every route. Add new endpoints here.
func newServer(db *sql.DB) http.Handler {
	s := &server{db: db}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/health", s.health)
	mux.HandleFunc("GET /api/orders/{id}", s.getOrder)
	return mux
}

func (s *server) health(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
}

// Order mirrors a row of the orders table. Money columns are TEXT
// (e.g. "29.59") and stay strings.
type Order struct {
	OrderID    int64  `json:"order_id"`
	Status     string `json:"status"`
	Currency   string `json:"currency"`
	PlacedAt   string `json:"placed_at"`
	GrandTotal string `json:"grand_total"`
}

func (s *server) getOrder(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		writeError(w, http.StatusNotFound, "order not found")
		return
	}

	var o Order
	err = s.db.QueryRowContext(r.Context(),
		`SELECT order_id, status, currency, placed_at, grand_total
		   FROM orders WHERE order_id = ?`, id,
	).Scan(&o.OrderID, &o.Status, &o.Currency, &o.PlacedAt, &o.GrandTotal)
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "order not found")
		return
	}
	if err != nil {
		log.Print(err)
		writeError(w, http.StatusInternalServerError, "internal error")
		return
	}
	writeJSON(w, http.StatusOK, o)
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

func writeError(w http.ResponseWriter, status int, message string) {
	writeJSON(w, status, map[string]string{"error": message})
}
