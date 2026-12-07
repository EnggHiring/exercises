package audit;

import java.sql.SQLException;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Order audit v1 service: GET /findings runs the audit on store.db and returns the results. */
@SpringBootApplication
@RestController
public class AuditApplication {

    @Value("${store.db}")
    String dbPath;

    @GetMapping("/api/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping(value = "/findings", produces = MediaType.APPLICATION_JSON_VALUE)
    public String findings(@RequestParam(required = false) String since) throws SQLException {
        return Audit.toJson(Audit.run(dbPath, since));
    }

    public static void main(String[] args) {
        SpringApplication.run(AuditApplication.class, args);
    }
}
