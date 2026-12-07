package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
)

// Usage: go run . --out ../findings.json ../data/events/order_events.jsonl
func main() {
	outPath := flag.String("out", "findings.json", "where to write findings")
	flag.Parse()

	findings, err := Process(flag.Arg(0), "deadletter.jsonl")
	if err != nil {
		log.Fatal(err)
	}
	b, _ := json.MarshalIndent(map[string]any{"findings": findings}, "", " ")
	if err := os.WriteFile(*outPath, b, 0o644); err != nil {
		log.Fatal(err)
	}
	for _, rule := range []string{"event_malformed", "event_duplicate", "event_out_of_order", "order_status",
		"order_captured_total", "order_refunded_total"} {
		fmt.Printf("%s: %d\n", rule, len(findings[rule]))
	}
}
