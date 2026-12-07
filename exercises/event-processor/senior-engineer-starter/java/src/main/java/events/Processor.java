package events;

import com.fasterxml.jackson.core.json.JsonReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.json.JsonMapper;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Writer;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * Order event processor v1: reads the order event feed and works out each order's state.
 * Usage: mvn -q compile exec:java -Dexec.args="../data/events/order_events.jsonl --out ../findings.json"
 */
public class Processor {

    static final Map<String, String> STATUS = Map.of(
        "OrderPlaced", "placed",
        "PaymentFailed", "payment_failed",
        "PaymentCaptured", "paid",
        "OrderCancelled", "cancelled",
        "OrderShipped", "shipped",
        "OrderDelivered", "delivered",
        "ReturnRequested", "return_requested",
        "RefundIssued", "refunded");

    static final JsonMapper MAPPER = JsonMapper.builder()
        .enable(JsonReadFeature.ALLOW_NON_NUMERIC_NUMBERS)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .build();

    // compare two JSON values the way Python does: numbers with numbers, strings with strings
    static final Comparator<JsonNode> ORDER = (a, b) -> {
        if (a.isNumber() && b.isNumber()) return a.decimalValue().compareTo(b.decimalValue());
        if (a.isTextual() && b.isTextual()) return a.textValue().compareTo(b.textValue());
        throw new ClassCastException("cannot compare " + a.getNodeType() + " and " + b.getNodeType());
    };

    public static Map<String, List<Object>> process(String feedPath, String deadletterPath) throws IOException {
        Set<JsonNode> seen = new HashSet<>();
        Set<JsonNode> duplicates = new HashSet<>();
        List<Object> malformed = new ArrayList<>();
        Map<JsonNode, Object[]> status = new HashMap<>();
        Map<JsonNode, JsonNode> latest = new HashMap<>();
        Set<JsonNode> outOfOrder = new HashSet<>();
        Map<JsonNode, BigDecimal> captured = new HashMap<>();
        Map<JsonNode, BigDecimal> refunded = new HashMap<>();

        Writer dead = Files.newBufferedWriter(Path.of(deadletterPath), StandardCharsets.UTF_8,
            StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        try (BufferedReader f = Files.newBufferedReader(Path.of(feedPath), StandardCharsets.UTF_8)) {
            int n = 0;
            String line;
            while ((line = f.readLine()) != null) {
                n++;
                JsonNode e;
                JsonNode eventId;
                JsonNode eventType;
                JsonNode orderId;
                JsonNode occurredAt;
                try {
                    e = MAPPER.readTree(line);
                    if (!e.isObject()) throw new IllegalArgumentException("not an object");
                    for (String k : List.of("event_id", "event_type", "order_id", "occurred_at")) {
                        if (!e.has(k)) throw new IllegalArgumentException(k);
                    }
                    eventId = e.get("event_id");
                    eventType = e.get("event_type");
                    orderId = e.get("order_id");
                    occurredAt = e.get("occurred_at");
                    if (!eventType.isTextual() || !STATUS.containsKey(eventType.textValue())) {
                        throw new IllegalArgumentException(eventType.toString());
                    }
                } catch (Exception ex) {
                    malformed.add(n);
                    dead.write(line + "\n");
                    continue;
                }

                if (eventType.textValue().equals("PaymentCaptured")) {
                    captured.merge(orderId, new BigDecimal(e.get("payload").get("amount").asText().strip()), BigDecimal::add);
                } else if (eventType.textValue().equals("RefundIssued")) {
                    refunded.merge(orderId, new BigDecimal(e.get("payload").get("amount").asText().strip()), BigDecimal::add);
                }

                if (seen.contains(eventId)) {
                    duplicates.add(eventId);
                    continue;
                }
                seen.add(eventId);

                if (latest.containsKey(orderId) && ORDER.compare(occurredAt, latest.get(orderId)) < 0) {
                    outOfOrder.add(orderId);
                }
                if (!latest.containsKey(orderId) || ORDER.compare(occurredAt, latest.get(orderId)) > 0) {
                    latest.put(orderId, occurredAt);
                }

                Object[] current = status.get(orderId);
                if (current == null || ORDER.compare(occurredAt, (JsonNode) current[0]) >= 0) {
                    status.put(orderId, new Object[] {occurredAt, STATUS.get(eventType.textValue())});
                }
            }
        }
        dead.close();

        Map<String, List<Object>> out = new LinkedHashMap<>();
        out.put("event_malformed", malformed);
        out.put("event_duplicate", duplicates.stream().sorted(ORDER).collect(Collectors.toList()));
        out.put("event_out_of_order", outOfOrder.stream().sorted(ORDER).collect(Collectors.toList()));
        out.put("order_status", status.entrySet().stream().sorted(Map.Entry.comparingByKey(ORDER))
            .map(en -> (Object) List.of(en.getKey(), en.getValue()[1])).collect(Collectors.toList()));
        out.put("order_captured_total", captured.entrySet().stream().sorted(Map.Entry.comparingByKey(ORDER))
            .map(en -> (Object) List.of(en.getKey(), en.getValue().setScale(2, RoundingMode.HALF_EVEN).toPlainString()))
            .collect(Collectors.toList()));
        out.put("order_refunded_total", refunded.entrySet().stream().sorted(Map.Entry.comparingByKey(ORDER))
            .map(en -> (Object) List.of(en.getKey(), en.getValue().setScale(2, RoundingMode.HALF_EVEN).toPlainString()))
            .collect(Collectors.toList()));
        return out;
    }

    public static void main(String[] args) throws IOException {
        String feed = null;
        String outPath = "findings.json";
        for (int i = 0; i < args.length; i++) {
            if (args[i].equals("--out")) outPath = args[++i];
            else feed = args[i];
        }
        Map<String, List<Object>> findings = process(feed, "deadletter.jsonl");
        MAPPER.writerWithDefaultPrettyPrinter().writeValue(Path.of(outPath).toFile(), Map.of("findings", findings));
        for (Map.Entry<String, List<Object>> e : findings.entrySet()) {
            System.out.println(e.getKey() + ": " + e.getValue().size());
        }
    }
}
