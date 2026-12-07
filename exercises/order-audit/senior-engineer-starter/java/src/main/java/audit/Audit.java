package audit;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Order audit v1: checks store.db against the finance rules. AuditApplication serves the results at GET /findings.
 */
public class Audit {

    public static Map<String, List<Object>> run(String dbPath, String since) throws SQLException {
        Map<String, List<Object>> out = new LinkedHashMap<>();
        try (Connection con = DriverManager.getConnection("jdbc:sqlite:" + dbPath);
             Statement st = con.createStatement()) {

            // duplicate emails
            Map<String, Long> seen = new HashMap<>();
            List<Object> dups = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT customer_id, email FROM customers ORDER BY customer_id")) {
                while (rs.next()) {
                    String k;
                    try {
                        k = rs.getString("email").trim().toLowerCase(Locale.ROOT);
                    } catch (Exception e) {
                        continue;
                    }
                    if (seen.containsKey(k)) {
                        dups.add(rs.getLong("customer_id"));
                    } else {
                        seen.put(k, rs.getLong("customer_id"));
                    }
                }
            }
            out.put("duplicate_customer_email", dups);

            // lines pointing at products that don't exist
            List<Object> res = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT l.order_id, l.line_no FROM order_lines l "
                    + "LEFT JOIN products p ON p.product_id = l.product_id WHERE p.product_id IS NULL")) {
                while (rs.next()) {
                    res.add(List.of(rs.getLong(1), rs.getLong(2)));
                }
            }
            out.put("order_line_orphan_product", res);

            // quantity must be at least 1
            res = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT order_id, line_no FROM order_lines WHERE quantity <= 0")) {
                while (rs.next()) {
                    res.add(List.of(rs.getLong(1), rs.getLong(2)));
                }
            }
            out.put("order_line_nonpositive_quantity", res);

            // line_total = quantity x unit_price, and subtotal = sum of line totals
            res = new ArrayList<>();
            Map<Long, BigDecimal> totals = new HashMap<>();
            try (ResultSet rs = st.executeQuery(
                    "SELECT order_id, line_no, quantity, unit_price, line_total FROM order_lines")) {
                while (rs.next()) {
                    long oid = rs.getLong(1);
                    BigDecimal lt = new BigDecimal(rs.getString(5));
                    if (new BigDecimal(rs.getString(4)).multiply(BigDecimal.valueOf(rs.getLong(3))).compareTo(lt) != 0) {
                        res.add(List.of(oid, rs.getLong(2)));
                    }
                    totals.merge(oid, lt, BigDecimal::add);
                }
            }
            out.put("order_line_total_mismatch", res);

            String where = "";
            if (since != null) {
                where = " WHERE o.placed_at >= '" + since + "'";
            }

            res = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT o.order_id, o.subtotal FROM orders o" + where)) {
                while (rs.next()) {
                    BigDecimal sum = totals.getOrDefault(rs.getLong(1), BigDecimal.ZERO);
                    if (new BigDecimal(rs.getString(2)).compareTo(sum) != 0) {
                        res.add(rs.getLong(1));
                    }
                }
            }
            out.put("order_subtotal_mismatch", res);

            // grand_total = subtotal - discount_total + tax_total + shipping_total
            res = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT o.order_id, o.subtotal, o.discount_total, o.tax_total, "
                    + "o.shipping_total, o.grand_total FROM orders o" + where)) {
                while (rs.next()) {
                    long expected = Math.round(Double.parseDouble(rs.getString(2)) * 100)
                            - Math.round(Double.parseDouble(rs.getString(3)) * 100)
                            + Math.round(Double.parseDouble(rs.getString(4)) * 100)
                            + Math.round(Double.parseDouble(rs.getString(5)) * 100);
                    if (Math.round(Double.parseDouble(rs.getString(6)) * 100) != expected) {
                        res.add(rs.getLong(1));
                    }
                }
            }
            out.put("order_grand_total_mismatch", res);

            // a return must be requested within 30 days of its parcel
            res = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT r.return_id, r.requested_at, s.shipped_at FROM returns r "
                    + "JOIN shipment_lines sl ON sl.order_id = r.order_id AND sl.line_no = r.line_no "
                    + "JOIN shipments s ON s.shipment_id = sl.shipment_id WHERE s.delivered_at IS NOT NULL")) {
                while (rs.next()) {
                    Instant requested = Instant.parse(rs.getString(2));
                    Instant shipped = Instant.parse(rs.getString(3));
                    if (requested.isAfter(shipped.plus(Duration.ofDays(30)))) {
                        res.add(rs.getLong(1));
                    }
                }
            }
            out.put("return_outside_window", res);

            // payments use the order's currency
            res = new ArrayList<>();
            try (ResultSet rs = st.executeQuery("SELECT p.payment_id FROM payments p JOIN orders o "
                    + "ON o.order_id = p.order_id WHERE p.currency != o.currency")) {
                while (rs.next()) {
                    res.add(rs.getLong(1));
                }
            }
            out.put("payment_currency_mismatch", res);
        }
        return out;
    }

    static String toJson(Map<String, List<Object>> findings) {
        StringBuilder sb = new StringBuilder("{\"findings\": {\n");
        int i = 0;
        for (Map.Entry<String, List<Object>> e : findings.entrySet()) {
            sb.append(" \"").append(e.getKey()).append("\": ").append(e.getValue().toString());
            sb.append(++i < findings.size() ? ",\n" : "\n");
        }
        return sb.append("}}\n").toString();
    }
}
