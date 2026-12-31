package cn.smartresume.jobs;

import cn.smartresume.account.Credentials;
import cn.smartresume.common.Business;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** 仅由本机初始化脚本显式启用，重复执行不重置口令或覆盖编辑。 */
@Component
@Profile("(local-seed | docker-demo) & !prod & !bootstrap-admin")
public class DemoSeed implements CommandLineRunner {
    private final Business b;
    private final Credentials auth;
    private final String userPassword,adminPassword;
    public DemoSeed(Business b,Credentials auth,@Value("${DEMO_USER_PASSWORD}") String userPassword,
                    @Value("${DEMO_ADMIN_PASSWORD}") String adminPassword) {
        this.b=b; this.auth=auth; this.userPassword=userPassword; this.adminPassword=adminPassword;
    }
    @Override @Transactional
    public void run(String... args) {
        var url=b.db.getDataSource();
        try (var connection=url.getConnection()) {
            var jdbc=connection.getMetaData().getURL();
            var schema=connection.getCatalog();
            boolean local=jdbc.startsWith("jdbc:mysql://127.0.0.1:13306/") && schema.equals("smart_resume");
            boolean demo=jdbc.startsWith("jdbc:mysql://mysql:3306/") && schema.equals("smart_resume_demo");
            boolean desktop=jdbc.startsWith("jdbc:mysql://127.0.0.1:") && schema.equals("smart_resume_desktop");
            if(!local && !demo && !desktop) throw new IllegalStateException("仅允许专用演示库");
        } catch (java.sql.SQLException e) { throw new IllegalStateException("数据库连接失败"); }
        account("user","体验用户","USER",userPassword);
        account("admin","演示管理员","ADMIN",adminPassword);
        for(String name:List.of("Java","Spring Boot","MySQL","Python","FastAPI","Redis","Vue","TypeScript","CSS",
                "Selenium","SQL","Excel","LangChain","RAG")) {
            b.db.update("INSERT INTO skills(canonical_name,category,aliases) VALUES(?,'技术',JSON_ARRAY(?)) ON DUPLICATE KEY UPDATE id=id",
                    name,AdminController.normalize(name));
        }
    }
    private void account(String name,String display,String role,String password) {
        String email=name+"@demo.invalid";
        var rows=b.db.queryForList("SELECT role FROM users WHERE email=?",email);
        if (rows.isEmpty())
            b.db.update("INSERT INTO users(email,display_name,role,password_hash) VALUES(?,?,?,?)",email,display,role,auth.hash(password));
        else if (!rows.get(0).get("role").equals(role)) throw new IllegalStateException("演示邮箱冲突");
    }
}
