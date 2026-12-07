// HTTP service over the store database (data/store.db).
//
// Run with: go run .
package main

import (
	"database/sql"
	"log"
	"net/http"
	"os"

	_ "modernc.org/sqlite" // registers the "sqlite" database/sql driver
)

func main() {
	dbPath := getenv("STORE_DB", "../data/store.db")
	port := getenv("PORT", "8080")

	db, err := openDB(dbPath)
	if err != nil {
		log.Fatal(err)
	}
	defer db.Close()

	log.Printf("Listening on http://localhost:%s (database: %s)", port, dbPath)
	log.Fatal(http.ListenAndServe(":"+port, newServer(db)))
}

// openDB opens the SQLite database read-only.
func openDB(path string) (*sql.DB, error) {
	db, err := sql.Open("sqlite", "file:"+path+"?mode=ro")
	if err != nil {
		return nil, err
	}
	return db, db.Ping()
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
