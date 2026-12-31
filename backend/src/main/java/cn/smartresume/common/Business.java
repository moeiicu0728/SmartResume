package cn.smartresume.common;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.sql.Statement;
import java.util.*;
import org.slf4j.MDC;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

@Component
public class Business {
    public final JdbcTemplate db;
    private final ObjectMapper json;
    public Business(JdbcTemplate db, ObjectMapper json) { this.db = db; this.json = json; }
    public static long uid() {
        return Long.parseLong(SecurityContextHolder.getContext().getAuthentication().getName());
    }
    public String encode(Object data) {
        try { return json.writeValueAsString(data); }
        catch (JsonProcessingException e) { throw Problem.invalid(); }
    }
    public Object decode(Object value) {
        try { return json.readTree(value.toString()); }
        catch (JsonProcessingException e) { throw new IllegalStateException(); }
    }
    public Map<String,Object> one(String sql, Object... args) {
        return db.queryForList(sql,args).stream().findFirst().orElseThrow(Problem::missing);
    }
    public long insert(String sql, Object... args) {
        var keys = new GeneratedKeyHolder();
        db.update(c -> {
            var st = c.prepareStatement(sql,Statement.RETURN_GENERATED_KEYS);
            for (int i=0;i<args.length;i++) st.setObject(i+1,args[i]);
            return st;
        },keys);
        return Objects.requireNonNull(keys.getKey()).longValue();
    }
    public void audit(String action,String target,long id) {
        db.update("INSERT INTO activity_logs(kind,actor_id,operation,target_type,target_id,trace_id,result_code) VALUES('ADMIN',?,?,?,?,?,'OK')",
                uid(),action,target,Long.toString(id),MDC.get("traceId"));
    }
}
