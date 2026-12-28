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
        String[] cities={"杭州","上海","深圳","成都","北京","广州"};
        String[] teams={"云端协作","支付平台","教育产品","营销中台","智能客服","供应链"};
        String[] roles={"Java 后端开发","Python 开发","前端开发","软件测试","数据分析","AI 应用开发"};
        String[] stacks={"Java,Spring Boot,MySQL","Python,FastAPI,Redis","Vue,TypeScript,CSS",
                "Selenium,Python,SQL","SQL,Excel,Python","LangChain,Python,RAG"};
        String[] tasks={"设计 REST 接口，优化事务与慢查询","编写异步服务和数据处理任务",
                "开发响应式组件并优化加载速度","设计测试用例并维护自动化回归脚本",
                "建设业务指标看板并分析转化情况","开发检索增强问答并评估引用准确性"};
        for (int i=0;i<roles.length;i++) {
            List<Long> ids=new ArrayList<>();
            for (String name:stacks[i].split(",")) {
                b.db.update("INSERT INTO skills(canonical_name,category) VALUES(?,'技术') ON DUPLICATE KEY UPDATE id=id",name);
                long sid=b.db.queryForObject("SELECT id FROM skills WHERE canonical_name=?",Long.class,name);
                String alias=AdminController.normalize(name);
                if (b.db.queryForObject("SELECT COUNT(*) FROM skill_aliases WHERE skill_id=? AND alias_norm=?",Integer.class,sid,alias)==0)
                    b.db.update("INSERT INTO skill_aliases VALUES(?,?)",alias,sid);
                ids.add(sid);
            }
            for (int k=0;k<teams.length;k++) {
                String key="sr-demo-"+i+"-"+k;
                if (b.db.queryForObject("SELECT COUNT(*) FROM jobs WHERE demo_key=?",Integer.class,key)>0) continue;
                long job=b.insert("""
                    INSERT INTO jobs(demo_key,visibility,title,description,company,city,experience_months,
                      education,salary,industry,scale,status)
                    VALUES(?,'PUBLIC',?,?,?,?,?,'本科',?,'企业服务','100–499 人','PUBLISHED')
                    """,key,roles[i]+"工程师 · "+teams[k],"参与"+teams[k]+"项目，"+tasks[i]+"。熟悉 "+stacks[i]+"。",
                    "模拟企业 · "+teams[k],cities[(k+i)%cities.length],k*6,(10+k)+"–"+(16+k*2)+"K");
                for (long sid:ids) b.db.update("INSERT INTO job_skills(job_id,skill_id) VALUES(?,?)",job,sid);
            }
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
