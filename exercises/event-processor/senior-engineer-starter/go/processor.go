// Order event processor v1: reads the order event feed and works out each order's state.
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"os"
	"sort"
	"strings"
)

type Findings map[string][]any

var STATUS = map[string]string{
	"OrderPlaced":     "placed",
	"PaymentFailed":   "payment_failed",
	"PaymentCaptured": "paid",
	"OrderCancelled":  "cancelled",
	"OrderShipped":    "shipped",
	"OrderDelivered":  "delivered",
	"ReturnRequested": "return_requested",
	"RefundIssued":    "refunded",
}

// compare two JSON values the way Python does: numbers with numbers, strings with strings
func compare(a, b any) int {
	switch x := a.(type) {
	case json.Number:
		if y, ok := b.(json.Number); ok {
			p, _ := new(big.Rat).SetString(string(x))
			q, _ := new(big.Rat).SetString(string(y))
			return p.Cmp(q)
		}
	case string:
		if y, ok := b.(string); ok {
			return strings.Compare(x, y)
		}
	}
	panic(fmt.Sprintf("TypeError: cannot compare %T and %T", a, b))
}

// "12.34" -> exact decimal
func decimal(v any) *big.Rat {
	var s string
	switch x := v.(type) {
	case string:
		s = strings.TrimSpace(x)
	case json.Number:
		s = string(x)
	default:
		panic(fmt.Sprintf("invalid decimal: %v", v))
	}
	r, ok := new(big.Rat).SetString(s)
	if !ok {
		panic("invalid decimal: " + s)
	}
	return r
}

// round half-even to 2 places: "123.40"
func money(v *big.Rat) string {
	x := new(big.Rat).Mul(v, big.NewRat(100, 1))
	neg := x.Sign() < 0
	x.Abs(x)
	q, r := new(big.Int).QuoRem(x.Num(), x.Denom(), new(big.Int))
	switch new(big.Int).Mul(r, big.NewInt(2)).Cmp(x.Denom()) {
	case 1:
		q.Add(q, big.NewInt(1))
	case 0:
		if q.Bit(0) == 1 {
			q.Add(q, big.NewInt(1))
		}
	}
	s := q.String()
	for len(s) < 3 {
		s = "0" + s
	}
	s = s[:len(s)-2] + "." + s[len(s)-2:]
	if neg {
		s = "-" + s
	}
	return s
}

func sortedKeys[V any](m map[any]V) []any {
	keys := make([]any, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	sort.Slice(keys, func(i, j int) bool { return compare(keys[i], keys[j]) < 0 })
	return keys
}

func Process(feedPath, deadletterPath string) (Findings, error) {
	seen := map[any]bool{}
	duplicates := map[any]bool{}
	malformed := []any{}
	type state struct {
		at     any
		status string
	}
	status := map[any]state{}
	latest := map[any]any{}
	outOfOrder := map[any]bool{}
	captured := map[any]*big.Rat{}
	refunded := map[any]*big.Rat{}

	dead, err := os.OpenFile(deadletterPath, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return nil, err
	}
	data, err := os.ReadFile(feedPath)
	if err != nil {
		return nil, err
	}
	text := strings.ReplaceAll(strings.ReplaceAll(string(data), "\r\n", "\n"), "\r", "\n")
	lines := strings.Split(text, "\n")
	if lines[len(lines)-1] == "" {
		lines = lines[:len(lines)-1]
	}
	for i, line := range lines {
		n := i + 1
		var e map[string]any
		var eventID, eventType, orderID, occurredAt any
		err := func() (err error) {
			defer func() {
				if r := recover(); r != nil {
					err = fmt.Errorf("%v", r)
				}
			}()
			dec := json.NewDecoder(strings.NewReader(line))
			dec.UseNumber()
			var v any
			if err := dec.Decode(&v); err != nil {
				return err
			}
			if _, err := dec.Token(); err != io.EOF {
				return fmt.Errorf("extra data")
			}
			e = v.(map[string]any)
			var ok bool
			for _, k := range []string{"event_id", "event_type", "order_id", "occurred_at"} {
				if _, ok = e[k]; !ok {
					return fmt.Errorf("missing %s", k)
				}
			}
			eventID, eventType, orderID, occurredAt = e["event_id"], e["event_type"], e["order_id"], e["occurred_at"]
			if _, ok = STATUS[eventType.(string)]; !ok {
				return fmt.Errorf("%v", eventType)
			}
			return nil
		}()
		if err != nil {
			malformed = append(malformed, n)
			dead.WriteString(line + "\n")
			continue
		}

		if eventType == "PaymentCaptured" {
			if captured[orderID] == nil {
				captured[orderID] = new(big.Rat)
			}
			captured[orderID].Add(captured[orderID], decimal(e["payload"].(map[string]any)["amount"]))
		} else if eventType == "RefundIssued" {
			if refunded[orderID] == nil {
				refunded[orderID] = new(big.Rat)
			}
			refunded[orderID].Add(refunded[orderID], decimal(e["payload"].(map[string]any)["amount"]))
		}

		if seen[eventID] {
			duplicates[eventID] = true
			continue
		}
		seen[eventID] = true

		last, ok := latest[orderID]
		if ok && compare(occurredAt, last) < 0 {
			outOfOrder[orderID] = true
		}
		if !ok || compare(occurredAt, last) > 0 {
			latest[orderID] = occurredAt
		}

		current, ok := status[orderID]
		if !ok || compare(occurredAt, current.at) >= 0 {
			status[orderID] = state{occurredAt, STATUS[eventType.(string)]}
		}
	}
	dead.Close()

	out := Findings{
		"event_malformed":      malformed,
		"event_duplicate":      sortedKeys(duplicates),
		"event_out_of_order":   sortedKeys(outOfOrder),
		"order_status":         []any{},
		"order_captured_total": []any{},
		"order_refunded_total": []any{},
	}
	for _, oid := range sortedKeys(status) {
		out["order_status"] = append(out["order_status"], []any{oid, status[oid].status})
	}
	for _, oid := range sortedKeys(captured) {
		out["order_captured_total"] = append(out["order_captured_total"], []any{oid, money(captured[oid])})
	}
	for _, oid := range sortedKeys(refunded) {
		out["order_refunded_total"] = append(out["order_refunded_total"], []any{oid, money(refunded[oid])})
	}
	return out, nil
}
