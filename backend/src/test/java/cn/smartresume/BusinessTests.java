package cn.smartresume;

import com.fasterxml.jackson.databind.*;
import java.util.*;
import java.io.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.*;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;

@SpringBootTest(properties="catalog.bootstrap=false")
@AutoConfigureMockMvc
@EnabledIfEnvironmentVariable(named="SR_TEST_DB",matches="sr_it_[a-f0-9]{12}")
class BusinessTests {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate db;
    String password=UUID.randomUUID().toString();
    String a,b,admin;
    String email(String name) { return name+password+"@example.invalid"; }
    @BeforeEach void setup() throws Exception {
        assertThat(db.queryForObject("SELECT DATABASE()",String.class)).isEqualTo(System.getenv("SR_TEST_DB"));
        for (String name:List.of("a","b","admin"))
            call("POST","/auth/register","",Map.of("email",email(name),"password",password,"displayName",name),200);
        db.update("UPDATE users SET role='ADMIN' WHERE email=?",email("admin"));
        a=login("a"); b=login("b"); admin=login("admin");
    }
    @Autowired cn.smartresume.agent.ExportCache exportCache;

    @Test void exportExpiresBeforeCleanupAndCanBeReissued() throws Exception {
        long user=call("GET","/me",a,null,200).get("id").asLong();
        long chat=call("POST","/conversations",a,null,200).get("id").asLong();
        long version=call("POST","/resumes",a,Map.of("title","过期下载验收"),200).at("/current/id").asLong();
        for(int hours:List.of(25,1)) {
            db.update("""
                INSERT INTO agent_runs(user_id,conversation_id,version_id,request_key,request_hash,trace_id,
                    task_type,status,input_snapshot,result_json,finished_at)
                VALUES(?,?,?,?,?,?,'CHAT','SUCCEEDED','{}','{"pdf":"JVBERi0=","keep":true}',UTC_TIMESTAMP(3)-INTERVAL ? HOUR)
                """,user,chat,version,UUID.randomUUID().toString(),"0".repeat(64),UUID.randomUUID().toString(),hours);
            long run=db.queryForObject("SELECT MAX(id) FROM agent_runs WHERE user_id=?",Long.class,user);
            db.update("UPDATE agent_runs SET answer='导出完成' WHERE user_id=? AND conversation_id=? AND id=?",user,chat,run);
            String path="/runs/"+run;
            call("GET",path+"/pdf",b,null,404);
            var row=call("GET",path,a,null,200);
            var message=call("GET","/conversations",a,null,200).at("/0/messages/"+(hours==25 ? 0 : 1));
            if(hours==25) {
                call("GET",path+"/pdf",a,null,404);
                assertThat(row.path("resultRef").isNull()).isTrue();
                assertThat(message.path("exportId").isNull()).isTrue();
            } else {
                assertThat(row.get("resultRef").asLong()).isEqualTo(run);
                assertThat(message.get("exportId").asLong()).isEqualTo(run);
                exportCache.expire();
                exportCache.expire();
                mvc.perform(get("/api/v1"+path+"/pdf").header("Authorization","Bearer "+a))
                    .andExpect(org.springframework.test.web.servlet.result.MockMvcResultMatchers.status().isOk())
                    .andExpect(org.springframework.test.web.servlet.result.MockMvcResultMatchers.header().string("Cache-Control","no-store"));
            }
        }
        assertThat(db.queryForObject("SELECT COUNT(*) FROM agent_runs WHERE user_id=? AND result_json->>'$.keep'='true'",Integer.class,user)).isEqualTo(2);
        assertThat(db.queryForObject("SELECT COUNT(*) FROM agent_runs WHERE user_id=? AND result_json->>'$.pdf' IS NOT NULL",Integer.class,user)).isOne();
    }

    String login(String name) throws Exception {
        return call("POST","/auth/login","",Map.of("email",email(name),"password",password),200).path("accessToken").asText();
    }
    JsonNode call(String method,String path,String token,Object body,int expected) throws Exception {
        var req=request(HttpMethod.valueOf(method),"/api/v1"+path);
        if (body!=null) req.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsBytes(body));
        return check(req,token,expected);
    }
    JsonNode check(MockHttpServletRequestBuilder req,String token,int expected) throws Exception {
        if (!token.isEmpty()) req.header("Authorization","Bearer "+token);
        req.with(r->{r.setRemoteAddr(password);return r;});
        var res=mvc.perform(req).andReturn().getResponse();
        var node=json.readTree(res.getContentAsByteArray());
        assertThat(res.getStatus()).as("code=%s",node.path("code")).isEqualTo(expected);
        assertThat(node.path("traceId").asText()).isEqualTo(res.getHeader("X-Trace-Id"));
        return node.path("data");
    }
    @org.springframework.test.context.bean.override.mockito.MockitoBean cn.smartresume.system.AiClient ai;

    @Test void publicationIsolation() throws Exception {
        for (String name: List.of("matching-policies","templates","models","prompts","ai-logs"))
            call("GET","/admin/"+name,a,null,403);
        call("GET","/admin/stats/series",a,null,403);
        call("GET","/admin/stats/series?days=91",admin,null,400);
        var days=call("GET","/admin/stats/series?days=7",admin,null,200);
        assertThat(days.size()).isEqualTo(7);
        assertThat(days.get(6).get("registrations").asInt()).isPositive();
        String path="/admin/matching-policies";
        int base=call("GET",path,admin,null,200).get(0).get("version").asInt();
        var weights=Map.of("baseVersion",base,"weights",List.of(40,20,20,10,10));
        call("POST",path,admin,Map.of("baseVersion",base,"weights",List.of(39,20,20,10,10)),400);
        call("POST",path,a,weights,403);
        var pool=Executors.newFixedThreadPool(2);
        try {
            Callable<Integer> send=()->mvc.perform(post("/api/v1"+path).header("Authorization","Bearer "+admin)
                .contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsBytes(weights))).andReturn().getResponse().getStatus();
            var one=pool.submit(send); var two=pool.submit(send);
            assertThat(List.of(one.get(),two.get())).containsExactlyInAnyOrder(200,409);
        } finally { pool.shutdownNow(); }
        var current=call("GET",path,admin,null,200);
        assertThat(current.get(0).get("active").asBoolean()).isTrue();
        call("PUT",path+"/"+current.get(1).get("id").asText()+"/activate",admin,Map.of("baseVersion",base+1),200);
        assertThat(db.queryForObject("SELECT COUNT(*) FROM config_versions WHERE kind='POLICY' AND enabled=1",Integer.class)).isOne();

        String templates="/admin/templates";
        var original=call("GET",templates,admin,null,200);
        var resume=call("POST","/resumes",a,Map.of("title","保存旧布局","templateId","classic"),200);
        call("POST",templates,admin,Map.of("code","classic","name","<script>","description","非法布局","baseVersion",1),400);
        call("POST",templates,admin,Map.of("code","classic","name","标准布局","description","技术方向","baseVersion",1),200);
        var rows=call("GET",templates,admin,null,200);
        for(var r:rows) if(!r.get("code").asText().equals("modern") && r.get("enabled").asBoolean())
            call("PATCH",templates+"/"+r.get("id").asText()+"/status",admin,Map.of("enabled",false),200);
        var last=call("GET","/templates",a,null,200);
        assertThat(last.size()).isOne();
        var modern=original.get(2).get("id").asText();
        call("PATCH",templates+"/"+modern+"/status",admin,Map.of("enabled",false),409);
        call("POST","/resumes",a,Map.of("title","停用模板","templateId","classic"),400);
        call("PATCH","/resumes/"+resume.get("id").asText(),a,Map.of("baseRevision",1,"title","保留原模板"),200);
        for(var r:original) call("PATCH",templates+"/"+r.get("id").asText()+"/status",admin,Map.of("enabled",true),200);
        assertThat(call("GET","/templates",a,null,200).size()).isEqualTo(3);
    }

    @Test void modelPromptsAndLogs() throws Exception {
        var model=Map.of("enabled",false,"timeoutSeconds",8,"maxTokens",300,"baseRevision",0);
        call("PUT","/admin/models/chat",a,model,403);
        call("PUT","/admin/models/chat",admin,Map.of("enabled",true,"timeoutSeconds",16,"maxTokens",300,"baseRevision",0),400);
        assertThat(call("PUT","/admin/models/chat",admin,model,200).path("enabled").asBoolean()).isFalse();
        call("PUT","/admin/models/chat",admin,model,409);
        call("PUT","/admin/models/chat",admin,Map.of("enabled",true,"timeoutSeconds",15,"maxTokens",400,"baseRevision",1),200);
        String path="/admin/prompts";
        call("POST",path,admin,Map.of("baseVersion",0,"scenario","agent","body","{{apiKey}}"),400);
        var p=Map.of("baseVersion",0,"scenario","knowledge","body","{{scenario}} 以简洁中文回答");
        var first=call("POST",path,admin,p,200).get("id").asText();
        call("POST",path,admin,p,409);
        call("POST",path,admin,Map.of("baseVersion",1,"scenario","knowledge","body","精炼要点"),200);
        call("PUT",path+"/"+first+"/activate",admin,Map.of("baseVersion",2),200);
        org.mockito.Mockito.when(ai.knowledge(org.mockito.ArgumentMatchers.eq("search"),org.mockito.ArgumentMatchers.any()))
            .thenAnswer(inv->{
                Map<?,?> args=inv.getArgument(1);
                assertThat(args.get("policy").toString()).contains("knowledge 以简洁中文回答");
                return json.valueToTree(Map.of("usage",List.of(Map.of("operation","knowledge","resultCode","OK","durationMs",5,
                        "inputTokens",300,"modelName","test-only","hidden","不应记录"))));
            });
        var result=call("POST","/admin/knowledge/search",admin,Map.of("query","测试样本","generate",true),200);
        assertThat(result.has("usage")).isFalse();
        var logs=call("GET","/admin/ai-logs?resultCode=OK",admin,null,200);
        assertThat(logs.at("/items/0/inputTokens").asInt()).isEqualTo(300);
        assertThat(logs.at("/items/0/outputTokens").isNull()).isTrue();
        assertThat(logs.at("/items/0/promptVersion").asInt()).isOne();
        assertThat(logs.toString()).doesNotContain("不应记录","测试样本","简洁中文");
        call("GET","/admin/ai-logs?resultCode=NONE",admin,null,400);
        call("DELETE",path+"/"+first+"/activation",admin,null,200);
        assertThat(db.queryForObject("SELECT COUNT(*) FROM config_versions WHERE kind='PROMPT' AND enabled=1",Integer.class)).isZero();
    }

    @Test void reviewBoundary() throws Exception {
        var r=call("POST","/resumes",a,Map.of("title","审核测试"),200);
        var path="/resumes/"+r.path("id").asText();
        var c=(com.fasterxml.jackson.databind.node.ObjectNode)r.at("/current/content");
        ((com.fasterxml.jackson.databind.node.ObjectNode)c.get("basics"))
                 .put("name","甲").put("role","研发").put("summary","我负责了 Java 测试。");
        var v=call("POST",path+"/versions",a,Map.of("baseRevision",1,"content",c),200);
        var input=Map.of("resumeId",r.get("id"),"versionId",v.at("/current/id"),"type","POLISH");
        call("POST",path+"/parse",b,null,404);
        call("POST",path+"/pdf",b,Map.of("versionId",v.at("/current/id"),"confirmed",true),404);
        call("POST",path+"/pdf",a,Map.of("versionId",v.at("/current/id"),"confirmed",false),400);
        call("POST","/reviews",b,input,404);
        var candidate=Map.of("id","summary","before","我负责了 Java 测试。","after","负责 Java 测试。","verified",true);
        org.mockito.Mockito.when(ai.resume(org.mockito.ArgumentMatchers.eq("review"),org.mockito.ArgumentMatchers.any()))
                .thenReturn(json.valueToTree(Map.of("type","POLISH","verified",true,"changes",List.of(candidate))));
        var id=call("POST","/reviews",a,input,200).get("id").asText();
        assertThat(call("GET","/reviews",b,null,200).path("total").asInt()).isZero();
        assertThat(call("GET","/reviews",a,null,200).at("/items/0/details/verified").asBoolean()).isTrue();
        var accept=Map.of("reviewId",id,"baseRevision",2,"accepted",List.of("summary"));
        call("POST",path+"/apply",b,accept,404);
        call("POST",path+"/apply",a,Map.of("reviewId",id,"baseRevision",2,"accepted",List.of("unknown")),400);
        call("POST",path+"/apply",a,Map.of("reviewId",id,"baseRevision",2,"accepted",List.of("summary"),"after","虚构"),400);
        var applied=call("POST",path+"/apply",a,accept,200);
        assertThat(applied.at("/current/content/basics/summary").asText()).isEqualTo("负责 Java 测试。");
        assertThat(applied.at("/current/source").asText()).isEqualTo("POLISH");
        call("POST",path+"/apply",a,accept,409);
        call("DELETE","/reviews/"+id,b,null,404);
        call("DELETE","/reviews/"+id,a,null,200);
    }

    @Test void adviceUsesOnlyAuthorizedTopic() throws Exception {
        var resume=call("POST","/resumes",a,Map.of("title","隐私样本"),200);
        var c=resume.at("/current/content");
        ((com.fasterxml.jackson.databind.node.ObjectNode)c.get("basics"))
            .put("name","隐私样本").put("role","研发").put("summary","不可外发");
        var saved=call("POST","/resumes/"+resume.get("id").asText()+"/versions",a,Map.of("baseRevision",1,"content",c),200);
        var input=Map.of("resumeId",resume.get("id"),"versionId",saved.at("/current/id"),"type","DIAGNOSIS");
        var metrics=List.of(Map.of("label","成果依据","score",20),Map.of("label","不可外发","score",0));
        org.mockito.Mockito.when(ai.resume(org.mockito.ArgumentMatchers.eq("review"),org.mockito.ArgumentMatchers.any()))
            .thenReturn(json.valueToTree(Map.of("type","DIAGNOSIS","issues",List.of(),"metrics",metrics)));
        var id=call("POST","/reviews",a,input,200).get("id").asText();
        var request=Map.of("type","DIAGNOSIS","reportId",id,"generate",true);
        call("POST","/advice",b,request,404);
        call("POST","/advice",admin,request,404);
        call("POST","/advice",a,request,403);
        call("POST","/advice",a,Map.of("type","DIAGNOSIS","reportId",id,"query","任意文本"),400);
        var prefs=call("GET","/me/preferences",a,null,200);
        ((com.fasterxml.jackson.databind.node.ObjectNode)prefs).put("externalAiEnabled",true);
        call("PUT","/me/preferences",a,prefs,200);
        org.mockito.Mockito.when(ai.knowledge(org.mockito.ArgumentMatchers.eq("search"),org.mockito.ArgumentMatchers.any()))
            .thenAnswer(inv->{
                Map<?,?> args=inv.getArgument(1);
                assertThat(args.get("query").toString()).contains("成果依据").doesNotContain("隐私样本","不可外发","20");
                assertThat(args.get("generate")).isEqualTo(true);
                return json.valueToTree(Map.of("mode","empty","citations",List.of(),"usage",List.of()));
            });
        var result=call("POST","/advice",a,request,200);
        assertThat(result.at("/result/mode").asText()).isEqualTo("empty");
        assertThat(result.at("/result/usage").isMissingNode()).isTrue();
        call("DELETE","/reviews/"+id,a,null,200);
        call("POST","/advice",a,request,404);
    }

    @Test void matchingIsolation() throws Exception {
        var r=call("POST","/resumes",a,Map.of("title","测试匹配"),200);
        var job=call("POST","/jobs/private",a,Map.of("title","Java岗位","description","参与项目"),200);
        var input=Map.of("resumeId",r.get("id"),"versionId",r.at("/current/id"),"jobId",job.get("id"),"revision",1);
        call("POST","/matches",b,input,404);
        var other=call("POST","/resumes",b,Map.of("title","独立用户"),200);
        call("POST","/matches",b,Map.of("resumeId",other.get("id"),"versionId",other.at("/current/id"),"jobId",job.get("id"),"revision",1),404);
        org.mockito.Mockito.when(ai.match(org.mockito.ArgumentMatchers.any())).thenReturn(
            json.valueToTree(Map.of("job",job.get("id"),"total_score",75,"dimension_scores",Map.of("项目",75))));
        var id=call("POST","/matches",a,input,200).get("id").asText();
        assertThat(call("GET","/matches",b,null,200).path("total").asInt()).isZero();
        assertThat(call("GET","/matches",a,null,200).at("/items/0/details/total_score").asInt()).isEqualTo(75);
        call("DELETE","/matches/"+id,b,null,404);
        call("DELETE","/matches/"+id,a,null,200);
    }

    @Test void knowledgeLifecycle() throws Exception {
        String base="/admin/knowledge";
        call("GET",base,a,null,403);
        call("POST",base+"/search",a,Map.of("query","Java"),403);
        call("POST",base+"/search",admin,Map.of("query","Java","topK",11),400);
        var file=new MockMultipartFile("file","guide.md","text/markdown","测试文档".getBytes());
        check(multipart("/api/v1"+base).file(file).param("category","STAR法则").param("licenseNote","自编").param("approved","false"),admin,400);
        org.mockito.Mockito.when(ai.knowledge(org.mockito.ArgumentMatchers.eq("index"),org.mockito.ArgumentMatchers.any()))
            .thenAnswer(inv->{
                Map<?,?> args=inv.getArgument(1);
                return json.valueToTree(Map.of("model","stub","chunkSize",300,"chunkOverlap",30,
                    "chunks",List.of(Map.of("locator","正文","vectorKey",args.get("key")+"-1"))));
            });
        var doc=check(multipart("/api/v1"+base).file(file).param("category","STAR法则")
                .param("licenseNote","自编").param("approved","true"),admin,200);
        var path=base+"/"+doc.path("id").asText();
        call("DELETE",path+"?revision=1",b,null,403);
        call("POST",path+"/reindex",admin,Map.of("revision",1),200);
        call("POST",path+"/reindex",admin,Map.of("revision",1),409);
        assertThat(call("GET",base,admin,null,200).path("items").get(0).path("revision").asInt()).isEqualTo(2);
        call("DELETE",path+"?revision=2",admin,null,200);
        assertThat(call("GET",base,admin,null,200).path("items")).isEmpty();
    }
    @Test void memoryBoundary() throws Exception {
        String path="/conversations/"+call("POST","/conversations",a,null,200).get("id").asText()+"/memory";
        call("DELETE",path,b,null,404);
        call("DELETE",path,a,null,200);
        var prefs=new HashMap<String,Object>(Map.of("roles",List.of("研发"),"cities",List.of("上海"),
            "writingStyle","自然表达","externalAiEnabled",true,"memoryEnabled",true,"expectedSalary",16000,
            "directions",List.of("Java"),"workType","全职"));
        call("PUT","/me/preferences",a,prefs,200);
        assertThat(call("GET","/me/preferences",a,null,200).path("expectedSalary").asInt()).isEqualTo(16000);
        assertThat(call("GET","/me/preferences",b,null,200).path("directions").isEmpty()).isTrue();
        prefs.put("expectedSalary",-1);
        call("PUT","/me/preferences",a,prefs,400);
        call("DELETE","/me/memory",b,null,200);
        assertThat(call("GET","/me/preferences",a,null,200).path("workType").asText()).isEqualTo("全职");
        var cleared=call("DELETE","/me/memory",a,null,200);
        assertThat(cleared.path("memoryEnabled").asBoolean()).isFalse();
        assertThat(cleared.path("externalAiEnabled").asBoolean()).isTrue();
        assertThat(cleared.path("roles").isEmpty()).isTrue();
    }

    @Test void personalModelIsolation() throws Exception {
        var path="/me/chat-model";
        var secret=UUID.randomUUID().toString();
        var form=Map.of("provider","DEEPSEEK","model","sample","apiKey",secret,"authorized",true);
        call("GET",path,"",null,401);
        var result=call("PUT",path,a,form,200);
        assertThat(result.path("configured").asBoolean()).isTrue();
        assertThat(result.toString()).doesNotContain(secret,"apiKey");
        assertThat(call("GET",path,b,null,200).path("configured").asBoolean()).isFalse();
        call("PUT",path,b,Map.of("provider","DEEPSEEK","model","sample","authorized",true),400);
        call("PUT",path,a,Map.of("provider","OPENAI","model","sample","authorized",true),400);
        call("PUT",path,a,Map.of("provider","DEEPSEEK","model","new","authorized",false),200);
        call("POST",path+"/test",a,Map.of("provider","DEEPSEEK","model","new","authorized",false),403);
        call("DELETE",path,b,null,200);
        assertThat(call("GET",path,a,null,200).path("model").asText()).isEqualTo("new");
        assertThat(call("DELETE",path,a,null,200).path("authorized").asBoolean()).isFalse();
    }

    @Test void assistantScope() throws Exception {
        var path="/conversations/"+call("POST","/conversations",a,null,200).get("id").asText();
        var version=call("POST","/resumes",b,Map.of("title","别人的简历"),200);
        var body=Map.of("message","分析","requestKey",UUID.randomUUID(),"resumeId",version.get("id"),
              "versionId",version.get("current").get("id"));
        call("POST",path+"/stream",a,body,404);
        call("POST",path+"/stream",b,body,404);
        call("POST",path+"/stream",a,Map.of("message","分析","requestKey",UUID.randomUUID(),"user_id","1"),400);
        call("POST",path+"/stream",a,Map.of("message","分析","requestKey",UUID.randomUUID(),"confirmedExport",true),400);
        call("DELETE",path,b,null,404);
        call("GET","/conversations",a,null,200);
        call("DELETE",path,a,null,200);
    }
    @Test void accountsAndRevocation() throws Exception {
        call("GET","/admin/stats",a,null,403);
        call("GET","/admin/stats",admin,null,200);
        call("POST","/auth/login","",Map.of("email",email("a"),"password",password+"!"),401);
        var prefs=Map.of("roles",List.of("Java"),"cities",List.of("上海"),"memoryEnabled",true,"externalAiEnabled",false,"writingStyle","专业");
        call("PATCH","/me",a,Map.of("displayName","甲","preferences",prefs),200);
        assertThat(call("GET","/me/preferences",a,null,200).path("roles").get(0).asText()).isEqualTo("Java");
        call("DELETE","/me/preferences",a,null,200);
        var users=call("GET","/admin/users?size=2",admin,null,200);
        assertThat(users.path("items").size()).isEqualTo(2);
        var id=call("GET","/me",b,null,200).path("id").asText();
        call("PATCH","/admin/users/"+id+"/status",admin,Map.of("status","DISABLED"),200);
        call("GET","/me",b,null,401);
        call("PATCH","/admin/users/"+id+"/status",admin,Map.of("status","ACTIVE"),200);
        call("GET","/me",b,null,401);
        call("POST","/auth/logout",login("b"),null,200);
        call("PUT","/me/password",a,Map.of("oldPassword",password,"newPassword",password+"x"),200);
        call("GET","/me",a,null,401);
        call("POST","/auth/logout",admin,null,200);
        call("GET","/admin/stats",admin,null,401);
    }
    @Test void concurrentRegistration() throws Exception {
        Callable<Integer> submit=()->mvc.perform(post("/api/v1/auth/register").contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(Map.of("email",email("new"),"displayName","甲","password",password))))
            .andReturn().getResponse().getStatus();
        var pool=Executors.newFixedThreadPool(2);
        try {
            var x=pool.submit(submit); var y=pool.submit(submit);
            assertThat(List.of(x.get(),y.get())).containsExactlyInAnyOrder(200,409);
        } finally { pool.shutdownNow(); }
    }
    @Test void resumes() throws Exception {
        var r=call("POST","/resumes",a,Map.of("title","简历"),200);
        var path="/resumes/"+r.get("id").asText();
        var v=r.get("current");
        var vid=v.get("id").asText();
        var content=(com.fasterxml.jackson.databind.node.ObjectNode)v.get("content");
        ((com.fasterxml.jackson.databind.node.ObjectNode)content.get("basics")).put("name","甲").put("role","研发");
        var save=Map.of("baseRevision",1,"content",content);
        var changed=call("POST",path+"/versions",a,save,200);
        assertThat(changed.path("revision").asInt()).isEqualTo(2);
        assertThat(changed.at("/current/no").asInt()).isEqualTo(changed.path("revision").asInt());
        call("POST",path+"/versions",a,save,409);
        call("GET","/templates",a,null,200);
        call("GET","/dashboard",a,null,200);
        assertThat(call("GET",path+"/versions",a,null,200).path("items").get(0).path("no").asInt()).isEqualTo(2);
        call("POST",path+"/versions",b,save,404);
        call("GET",path,b,null,404);
        call("GET",path+"/versions/"+vid,b,null,404);
        call("POST",path+"/copy",b,null,404);
        call("POST",path+"/copy",a,null,200);
        call("PUT",path+"/primary",a,null,200);
        var restored=call("POST",path+"/restore",a,Map.of("baseRevision",changed.path("revision").asInt(),"versionId",vid),200);
        assertThat(restored.path("revision").asInt()).isEqualTo(3);
        assertThat(restored.at("/current/id").asText()).isNotEqualTo(vid);
        assertThat(call("GET",path+"/versions",a,null,200).path("total").asInt()).isEqualTo(3);
        assertThat(call("GET","/resumes",b,null,200).path("total").asInt()).isZero();
        call("DELETE",path+"?baseRevision=3",b,null,404);
        call("DELETE",path+"?baseRevision=3",a,null,200);
        call("GET",path,a,null,404);
    }
    @Test void uploads() throws Exception {
        var bytes=new ByteArrayOutputStream();
        try (var pdf=new org.apache.pdfbox.pdmodel.PDDocument()) {
            pdf.addPage(new org.apache.pdfbox.pdmodel.PDPage());
            pdf.save(bytes);
        }
        var payload=bytes.toByteArray();
        String url="/api/v1/resumes/upload";
        for (String name:List.of("fake.docx","x.txt"))
            check(multipart(url).file(new MockMultipartFile("file",name,null,payload)),a,415);
        check(multipart(url).file(new MockMultipartFile("file","x.pdf",null,new byte[0])),a,400);
        check(multipart(url).file(new MockMultipartFile("file","x.pdf",null,new byte[(10<<20)+1])),a,413);
        var r=check(multipart(url).file(new MockMultipartFile("file","简历.pdf",null,payload)),a,200);
        String path="/resumes/"+r.get("id").asText();
        call("GET",path+"/file",b,null,404);
        var res=mvc.perform(get("/api/v1"+path+"/file").header("Authorization","Bearer "+a)).andReturn().getResponse();
        assertThat(res.getContentAsByteArray()).isEqualTo(payload);
        call("DELETE",path+"?baseRevision=1",a,null,200);
        call("GET",path+"/file",a,null,404);
        bytes.reset();
        javax.imageio.ImageIO.write(new java.awt.image.BufferedImage(10,10,1),"png",bytes);
        check(multipart("/api/v1/me/avatar").file(new MockMultipartFile("file","a.png",null,bytes.toByteArray())),a,200);
        call("GET","/me/avatar",b,null,404);
    }
    @Test void legacyJobsAreHidden() throws Exception {
        db.update("INSERT INTO jobs(demo_key,visibility,title,description,status) VALUES('sr-demo-old','PUBLIC','旧演示岗位','旧数据','PUBLISHED')");
        var id=db.queryForObject("SELECT id FROM jobs WHERE demo_key='sr-demo-old'",Long.class);
        assertThat(call("GET","/jobs?keyword=旧演示岗位",a,null,200).path("total").asInt()).isZero();
        call("GET","/jobs/"+id,a,null,404);
        call("PUT","/jobs/"+id+"/favorite",a,null,404);
        call("PUT","/jobs/"+id+"/tracking",a,Map.of("stage","SAVED"),404);
    }
    @Test void jobsAndDictionary() throws Exception {
        var skill=Map.of("canonicalName","Java","aliases",List.of("jdk"),"category","语言","enabled",true);
        call("POST","/admin/skills",admin,skill,200);
        call("POST","/admin/skills",admin,Map.of("canonicalName","冲突","aliases",List.of("JDK"),"category","语言","enabled",true),409);
        call("GET","/admin/skills",admin,null,200);
        var job=Map.of("title","研发","description","技术研发","city","杭州","skills",List.of("JDK"));
        var id=call("POST","/admin/jobs",admin,job,200).get("id").asText();
        call("GET","/jobs/"+id,a,null,404);
        call("PUT","/admin/jobs/"+id+"/status",admin,Map.of("revision",1,"status","PUBLISHED"),200);
        call("GET","/admin/jobs",admin,null,200);
        call("PATCH","/admin/jobs/"+id,admin,Map.of("revision",2,"title","研发","description","研发","city","杭州","skills",List.of("Java")),200);
        call("PATCH","/admin/jobs/"+id,admin,Map.of("revision",2,"title","研发","description","研发"),409);
        call("PUT","/jobs/"+id+"/favorite",a,null,200);
        assertThat(call("GET","/jobs?scope=FAVORITE&keyword=研发&city=杭州",a,null,200).path("total").asInt()).isOne();
        assertThat(call("GET","/jobs?scope=FAVORITE",b,null,200).path("total").asInt()).isZero();
        var own=call("POST","/jobs/private",a,job,200).get("id").asText();
        call("GET","/jobs/"+own,b,null,404);
        String path="/jobs/"+own+"/tracking";
        var record=Map.of("stage","CONTACTED","sourceUrl","https://www.zhipin.com/job_detail/abc-123~.html","note","等待回复");
        call("PUT",path,b,record,404);
        call("PUT",path,a,Map.of("stage","SAVED","sourceUrl","https://www.zhipin.com.evil.invalid/job_detail/a.html"),400);
        call("PUT",path,a,record,200);
        assertThat(call("GET","/tracking",b,null,200).isEmpty()).isTrue();
        assertThat(call("GET","/tracking",a,null,200).get(0).path("note").asText()).isEqualTo("等待回复");
        call("DELETE",path,b,null,200);
        call("PUT",path,a,Map.of("stage","REPLIED"),200);
        assertThat(call("GET","/tracking",a,null,200).get(0).path("stage").asText()).isEqualTo("REPLIED");
        call("DELETE",path,a,null,200);
        assertThat(call("GET","/tracking",a,null,200).isEmpty()).isTrue();
        call("PUT","/jobs/"+id+"/tracking",a,record,200);
        call("DELETE","/jobs/"+id+"/favorite",a,null,200);
        assertThat(call("GET","/tracking",a,null,200).size()).isOne();
        call("DELETE","/jobs/"+id+"/tracking",a,null,200);
        call("PATCH","/jobs/private/"+own,b,Map.of("revision",1,"title","修改","description","私人"),404);
        call("GET","/admin/jobs/"+own,admin,null,404);
        call("DELETE","/jobs/private/"+own+"?revision=1",b,null,404);
        call("DELETE","/jobs/private/"+own+"?revision=1",a,null,200);
        call("PUT","/admin/jobs/"+id+"/status",admin,Map.of("revision",3,"status","ARCHIVED"),200);
        call("GET","/jobs/"+id,a,null,404);
        call("GET","/jobs?size=101",a,null,400);
        assertThat(db.queryForObject("SELECT COUNT(*) FROM activity_logs WHERE kind='ADMIN' AND target_type='JOB'",Integer.class)).isGreaterThanOrEqualTo(3);
    }
}
