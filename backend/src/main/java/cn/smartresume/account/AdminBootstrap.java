package cn.smartresume.account;

import cn.smartresume.common.Business;
import jakarta.validation.Validator;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.Locale;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** 仅在维护窗口显式运行，从环境接收管理员凭据，绝不提升或覆盖已注册用户。 */
@Component
@Profile("bootstrap-admin & !local-seed & !docker-demo")
public class AdminBootstrap implements CommandLineRunner {
    private record Login(@NotBlank @Email @Size(max=254) String email) {}
    private final Business b;
    private final Credentials auth;
    private final Validator validator;
    private final String email;
    private final String password;

    public AdminBootstrap(Business b, Credentials auth,Validator validator,
            @Value("${BOOTSTRAP_ADMIN_EMAIL:}") String email,
            @Value("${BOOTSTRAP_ADMIN_PASSWORD:}") String password) {
        this.b=b;
        this.auth=auth;
        this.validator=validator;
        this.email=email.strip().toLowerCase(Locale.ROOT);
        this.password=password;
    }

    @Override @Transactional
    public void run(String... args) {
        if(!validator.validate(new Login(email)).isEmpty() || password.length()<12)
            throw new IllegalStateException("请为初始化指定有效邮箱和至少 12 位独立口令");
        b.one("SELECT version FROM schema_versions WHERE version=5 FOR UPDATE");
        if(b.db.queryForObject("SELECT COUNT(*) FROM users WHERE role='ADMIN' OR email=?",Integer.class,email)>0)
            throw new IllegalStateException("已有管理员或邮箱已注册，未变更权限");
        long id=b.insert("INSERT INTO users(email,display_name,role,password_hash) VALUES(?,?,'ADMIN',?)",
                email,"系统管理员",auth.hash(password));
        b.db.update("""
            INSERT INTO activity_logs(kind,actor_id,operation,target_type,target_id,trace_id,result_code)
            VALUES('ADMIN',?,'BOOTSTRAP','USER',?,UUID(),'OK')
            """,id,Long.toString(id));
    }
}
