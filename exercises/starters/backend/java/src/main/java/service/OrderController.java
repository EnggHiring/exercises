package service;

import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    /** Money columns are TEXT (e.g. "29.59") and stay strings. */
    record Order(long orderId, String status, String currency, String placedAt, String grandTotal) {}

    private final JdbcTemplate jdbc;

    OrderController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/orders/{orderId}")
    ResponseEntity<?> getOrder(@PathVariable String orderId) {
        long id;
        try {
            id = Long.parseLong(orderId);
        } catch (NumberFormatException e) {
            return error(HttpStatus.NOT_FOUND, "order not found");
        }
        List<Order> orders = jdbc.query(
                "SELECT order_id, status, currency, placed_at, grand_total FROM orders WHERE order_id = ?",
                (rs, i) -> new Order(
                        rs.getLong("order_id"),
                        rs.getString("status"),
                        rs.getString("currency"),
                        rs.getString("placed_at"),
                        rs.getString("grand_total")),
                id);
        if (orders.isEmpty()) {
            return error(HttpStatus.NOT_FOUND, "order not found");
        }
        return ResponseEntity.ok(orders.get(0));
    }

    private static ResponseEntity<Map<String, String>> error(HttpStatus status, String message) {
        return ResponseEntity.status(status).body(Map.of("error", message));
    }
}
