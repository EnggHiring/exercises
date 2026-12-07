package audit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.Statement;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class AuditTest {

    static final String[] SCHEMA = {
        "CREATE TABLE customers (customer_id INTEGER, email TEXT)",
        "CREATE TABLE products (product_id INTEGER)",
        "CREATE TABLE order_lines (order_id INTEGER, line_no INTEGER, product_id INTEGER, quantity INTEGER, "
            + "unit_price TEXT, line_total TEXT)",
        "CREATE TABLE orders (order_id INTEGER, customer_id INTEGER, currency TEXT, subtotal TEXT, discount_total TEXT, "
            + "tax_total TEXT, shipping_total TEXT, grand_total TEXT, placed_at TEXT)",
        "CREATE TABLE payments (payment_id INTEGER, order_id INTEGER, currency TEXT)",
        "CREATE TABLE shipments (shipment_id INTEGER, order_id INTEGER, shipped_at TEXT, delivered_at TEXT)",
        "CREATE TABLE shipment_lines (shipment_id INTEGER, order_id INTEGER, line_no INTEGER)",
        "CREATE TABLE returns (return_id INTEGER, order_id INTEGER, line_no INTEGER, requested_at TEXT)",
        "INSERT INTO customers VALUES (1, 'ann@example.com')",
        "INSERT INTO products VALUES (10)",
        "INSERT INTO order_lines VALUES (1, 1, 10, 2, '10.00', '20.00')",
        "INSERT INTO payments VALUES (500, 1, 'USD')",
        "INSERT INTO shipments VALUES (700, 1, '2026-03-02T09:00:00Z', '2026-03-02T17:00:00Z')",
        "INSERT INTO shipment_lines VALUES (700, 1, 1)",
    };

    @TempDir
    Path tmp;

    String makeDb(String... extra) throws Exception {
        Path db = tmp.resolve("test.db");
        try (Connection con = DriverManager.getConnection("jdbc:sqlite:" + db); Statement st = con.createStatement()) {
            for (String s : SCHEMA) st.execute(s);
            for (String s : extra) st.execute(s);
        }
        return db.toString();
    }

    @Test
    void cleanOrder() throws Exception {
        Map<String, List<Object>> out = Audit.run(makeDb("INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', "
            + "'7.99', '29.59', '2026-03-01T10:00:00Z')"), null);
        out.forEach((rule, ids) -> assertTrue(ids.isEmpty(), rule));
    }

    @Test
    void duplicateEmail() throws Exception {
        Map<String, List<Object>> out = Audit.run(makeDb("INSERT INTO customers VALUES (2, 'ANN@example.com')",
            "INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', '7.99', '29.59', '2026-03-01T10:00:00Z')"),
            null);
        assertEquals(List.of(2L), out.get("duplicate_customer_email"));
    }

    @Test
    void grandTotal() throws Exception {
        Map<String, List<Object>> out = Audit.run(makeDb("INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', "
            + "'7.99', '30.00', '2026-03-01T10:00:00Z')"), null);
        assertEquals(List.of(1L), out.get("order_grand_total_mismatch"));
    }

    @Test
    void lateReturn() throws Exception {
        Map<String, List<Object>> out = Audit.run(makeDb("INSERT INTO orders VALUES (1, 1, 'USD', '20.00', '0.00', '1.60', "
            + "'7.99', '29.59', '2026-03-01T10:00:00Z')",
            "INSERT INTO returns VALUES (900, 1, 1, '2026-03-20T10:00:00Z')",
            "INSERT INTO returns VALUES (901, 1, 1, '2026-04-10T10:00:00Z')"), null);
        assertEquals(List.of(901L), out.get("return_outside_window"));
    }

    @Test
    void health() throws Exception {
        MockMvcBuilders.standaloneSetup(new AuditApplication()).build()
            .perform(get("/api/health"))
            .andExpect(content().json("{\"status\": \"ok\"}"));
    }
}
