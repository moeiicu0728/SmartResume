package cn.smartresume.jobs;

import cn.smartresume.common.Business;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.ArrayList;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** 公开列表摘录，详情见 docs/岗位数据来源.md。重复启动不覆盖停用记录。 */
@Component
@Profile("!bootstrap-admin")
@ConditionalOnProperty(name="catalog.bootstrap",matchIfMissing=true)
public class BossCatalog implements CommandLineRunner {
    private final Business b;
    private final ObjectMapper json;
    public BossCatalog(Business b,ObjectMapper json) { this.b=b;this.json=json; }
    record Row(String key,String title,String company,String city,String salary,String description,String[] skills,String degree) {}

    @Override @Transactional
    public void run(String... args) throws IOException {
        try(var input=new ClassPathResource("boss-jobs.json").getInputStream()) {
            for(Row row:json.readValue(input,Row[].class)) {
                if(!row.key.matches("[a-zA-Z0-9_~-]{1,40}")) throw new IOException("职位标识无效");
                // 复用原有的导入去重键。区分大小写的职位 ID 不交给模型构造。
                String key="boss:"+row.key;
                if(!b.db.queryForList("SELECT id FROM jobs WHERE demo_key=?",key).isEmpty()) continue;
                var ids=new ArrayList<Long>();
                for(String skill:row.skills) {
                    String alias=AdminController.normalize(skill);
                    var existing=b.db.queryForList("SELECT id FROM skills WHERE ? MEMBER OF (aliases)",Long.class,alias);
                    if(existing.isEmpty()) {
                        b.db.update("""
                            INSERT INTO skills(canonical_name,category,aliases) VALUES(?,'技术',JSON_ARRAY(?))
                            ON DUPLICATE KEY UPDATE id=id
                            """,skill,alias);
                        ids.add(b.db.queryForObject("SELECT id FROM skills WHERE ? MEMBER OF (aliases)",Long.class,alias));
                    } else ids.add(existing.get(0));
                }
                b.db.update("""
                    INSERT INTO jobs(demo_key,visibility,title,company,city,salary,description,education,required_ids,status)
                    VALUES(?,'PUBLIC',?,?,?,?,?,?,?,'PUBLISHED') ON DUPLICATE KEY UPDATE id=id
                    """,key,row.title,row.company,row.city,row.salary,row.description,row.degree,b.encode(ids));
            }
        }
    }
}
