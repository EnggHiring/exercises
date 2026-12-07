package events;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ProcessorTest {

    static final ObjectMapper JSON = new ObjectMapper();

    @TempDir
    Path tmp;

    String feed(Object... events) throws Exception {
        StringBuilder sb = new StringBuilder();
        for (Object e : events) {
            sb.append(e instanceof String ? (String) e : JSON.writeValueAsString(e)).append("\n");
        }
        Path path = Files.createTempFile(tmp, "feed", ".jsonl");
        Files.writeString(path, sb.toString());
        return path.toString();
    }

    static Map<String, Object> ev(String eventId, String eventType, int orderId, String occurredAt, Object... payload) {
        Map<String, Object> e = new LinkedHashMap<>();
        e.put("event_id", eventId);
        e.put("event_type", eventType);
        e.put("order_id", orderId);
        e.put("occurred_at", occurredAt);
        e.put("source", "test");
        Map<String, Object> p = new LinkedHashMap<>();
        for (int i = 0; i < payload.length; i += 2) p.put((String) payload[i], payload[i + 1]);
        e.put("payload", p);
        return e;
    }

    Map<String, List<Object>> process(String feed) throws Exception {
        return Processor.process(feed, tmp.resolve("deadletter.jsonl").toString());
    }

    static String json(Object o) throws Exception {
        return JSON.writeValueAsString(o);
    }

    @Test
    void statusFollowsOccurredAt() throws Exception {
        Map<String, List<Object>> out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"),
            ev("c", "OrderShipped", 1, "2026-10-18T12:00:00Z"),
            ev("b", "PaymentCaptured", 1, "2026-10-18T11:00:00Z", "amount", "10.00")));
        assertEquals("[[1,\"shipped\"]]", json(out.get("order_status")));
        assertEquals("[1]", json(out.get("event_out_of_order")));
    }

    @Test
    void duplicate() throws Exception {
        Map<String, List<Object>> out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"),
            ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z")));
        assertEquals("[\"a\"]", json(out.get("event_duplicate")));
    }

    @Test
    void malformed() throws Exception {
        Map<String, List<Object>> out = process(feed(ev("a", "OrderPlaced", 1, "2026-10-18T10:00:00Z"), "{not json",
            Map.of("event_id", "b", "event_type", "OrderPlaced")));
        assertEquals("[2,3]", json(out.get("event_malformed")));
    }

    @Test
    void totals() throws Exception {
        Map<String, List<Object>> out = process(feed(ev("a", "PaymentCaptured", 1, "2026-10-18T10:00:00Z", "amount", "20.00"),
            ev("b", "RefundIssued", 1, "2026-10-19T10:00:00Z", "amount", "5.50")));
        assertEquals("[[1,\"20.00\"]]", json(out.get("order_captured_total")));
        assertEquals("[[1,\"5.50\"]]", json(out.get("order_refunded_total")));
    }
}
