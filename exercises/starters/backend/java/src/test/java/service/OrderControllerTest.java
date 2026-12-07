package service;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    /**
     * Creates a database at db with every table of data/store.db and no rows. Each test adds only the rows it
     * needs, naming the columns it sets; the others stay NULL.
     */
    static Connection emptyStore(Path db) throws Exception {
        List<String> tables = new ArrayList<>();
        try (Connection src = DriverManager.getConnection("jdbc:sqlite:file:../data/store.db?mode=ro");
             ResultSet rs = src.createStatement().executeQuery("SELECT sql FROM sqlite_master WHERE type = 'table'")) {
            while (rs.next()) {
                tables.add(rs.getString(1));
            }
        }
        Connection conn = DriverManager.getConnection("jdbc:sqlite:" + db);
        try (Statement st = conn.createStatement()) {
            for (String sql : tables) {
                st.execute(sql);
            }
        }
        return conn;
    }

    /** The real tables with one order, so tests don't depend on the data in data/store.db. */
    @DynamicPropertySource
    static void storeDb(DynamicPropertyRegistry registry) throws Exception {
        Path db = Files.createTempFile("store", ".db");
        Files.delete(db);
        db.toFile().deleteOnExit();
        try (Connection conn = emptyStore(db); Statement st = conn.createStatement()) {
            st.execute("INSERT INTO orders (order_id, status, currency, placed_at, grand_total)"
                    + " VALUES (1, 'delivered', 'USD', '2025-11-01T00:00:00Z', '29.50')");
        }
        registry.add("store.db", db::toString);
    }

    @Test
    void healthReturnsOk() throws Exception {
        mvc.perform(get("/api/health"))
                .andExpect(status().isOk())
                .andExpect(content().json("{\"status\": \"ok\"}", true));
    }

    @Test
    void returnsOrderWithMoneyAsString() throws Exception {
        mvc.perform(get("/api/orders/1"))
                .andExpect(status().isOk())
                .andExpect(content().json("""
                        {"order_id": 1, "status": "delivered", "currency": "USD",
                         "placed_at": "2025-11-01T00:00:00Z", "grand_total": "29.50"}
                        """, true));
    }

    @Test
    void unknownOrderIs404() throws Exception {
        mvc.perform(get("/api/orders/999"))
                .andExpect(status().isNotFound())
                .andExpect(content().json("{\"error\": \"order not found\"}", true));
    }
}
