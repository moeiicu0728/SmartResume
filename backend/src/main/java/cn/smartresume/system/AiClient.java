package cn.smartresume.system;

import cn.smartresume.common.ApiResponse;
import cn.smartresume.config.AppProperties;
import java.time.Duration;
import org.slf4j.MDC;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class AiClient {
    private final RestClient client;
    private final RestClient worker;
    private final com.fasterxml.jackson.databind.ObjectMapper json;
    private static final java.util.Set<String> EVENTS=java.util.Set.of("accepted","progress","tool_started",
            "usage","tool_finished","checkpoint","task_started","plan_created","tool_completed","review_started","text_delta","task_completed","error","artifact","delta","needs_input","completed","failed","cancelled");

    public AiClient(RestClient.Builder builder, AppProperties config,com.fasterxml.jackson.databind.ObjectMapper json) {
        this.json=json;
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(1));
        factory.setReadTimeout(Duration.ofSeconds(2));
        client = builder.baseUrl(config.aiBaseUrl())
                .requestFactory(factory)
                .defaultHeader("X-Internal-Token", config.internalToken())
                .build();
        var streamFactory=new SimpleClientHttpRequestFactory();
        streamFactory.setConnectTimeout(Duration.ofSeconds(2));
        streamFactory.setReadTimeout(Duration.ofSeconds(25));
        worker=client.mutate().requestFactory(streamFactory).build();
    }

    private static cn.smartresume.common.Problem unavailable() {
        return new cn.smartresume.common.Problem(502,"AI_UNAVAILABLE","AI 服务暂不可用");
    }
    private String trace() {
        String id=MDC.get("traceId");
        return id==null ? java.util.UUID.randomUUID().toString() : id;
    }
    public com.fasterxml.jackson.databind.JsonNode runtime() {
        String trace=trace();
        try {
            var res=client.get().uri("/internal/v1/runtime").header("X-Trace-Id",trace).retrieve()
                .body(new ParameterizedTypeReference<ApiResponse<com.fasterxml.jackson.databind.JsonNode>>(){});
            if(res==null || !"OK".equals(res.code()) || !trace.equals(res.traceId()) || res.data()==null)
                throw unavailable();
            var safe=json.createObjectNode();
            for(String key:java.util.List.of("mode","chat","configured","embedding","local","localInstalled"))
                if(res.data().path(key).isValueNode()) safe.set(key,res.data().path(key));
            return safe;
        } catch (org.springframework.web.client.RestClientException e) { throw unavailable(); }
    }
    public com.fasterxml.jackson.databind.JsonNode knowledge(String operation,Object input) {
        if(!java.util.Set.of("index","search","delete").contains(operation)) throw new IllegalArgumentException();
        return postAnalysis("knowledge/"+operation,input);
    }
    public com.fasterxml.jackson.databind.JsonNode match(Object input) {
        return postAnalysis("match",input);
    }
    public com.fasterxml.jackson.databind.JsonNode resume(String operation,Object input) {
        if (!java.util.Set.of("parse","review","export","rank").contains(operation)) throw new IllegalArgumentException();
        return postAnalysis("resume/"+operation,input);
    }
    private com.fasterxml.jackson.databind.JsonNode postAnalysis(String operation,Object input) {
        String trace=trace();
        try {
            var res=worker.post().uri("/internal/v1/"+operation)
                .header("X-Trace-Id",trace).body(input).retrieve()
                .body(new ParameterizedTypeReference<ApiResponse<com.fasterxml.jackson.databind.JsonNode>>(){});
            if(res==null || !"OK".equals(res.code()) || !trace.equals(res.traceId()) || res.data()==null)
                throw unavailable();
            return res.data();
        } catch(org.springframework.web.client.HttpClientErrorException e) {
            if(e.getStatusCode().value()==422 || e.getStatusCode().value()==400) {
                var reason=switch(operation) {
                    case "match","resume/rank" -> "请检查岗位、简历和本地向量模型";
                    case "resume/parse" -> "无法提取有效正文，请检查文档格式、页数或改为手动填写。扫描件请先转为可复制的文字。";
                    case "resume/review" -> "请核对简历、岗位、润色参数或本地向量模型";
                    case "resume/export" -> "请检查非空正文与模板，导出上限为 24000 字或 40 页";
                    default -> "请检查文件、分块参数和模型配置";
                };
                throw new cn.smartresume.common.Problem(422,operation.startsWith("resume/")?"RESUME_INVALID":
                        operation.equals("match")?"MATCH_INVALID":"KNOWLEDGE_INVALID",reason);
            }
            throw unavailable();
        } catch(org.springframework.web.client.RestClientException e) { throw unavailable(); }
    }

    public com.fasterxml.jackson.databind.JsonNode testModel(PersonalModels.Connection connection) {
        return postAnalysis("chat/test",connection);
    }

    public void cancel(long runId) {
        var trace=trace();
        try {
            var res=worker.post().uri("/internal/v1/runs/{id}/cancel",runId).header("X-Trace-Id",trace)
                    .retrieve().body(ApiResponse.class);
            if (res==null || !"OK".equals(res.code()) || !trace.equals(res.traceId())) throw unavailable();
        } catch (org.springframework.web.client.RestClientException e) { throw unavailable(); }
    }

    /** 由业务层完成归属检查和脱敏后调用。只转发当前任务的白名单事件与公开字段。 */
    public void forward(long runId,Object authorizedInput,java.io.OutputStream output) {
        forward(runId,authorizedInput,output,(event,data)->{});
    }
    public interface Observer {
        void accept(String event, com.fasterxml.jackson.databind.node.ObjectNode data);
    }
    public void forward(long runId,Object authorizedInput,java.io.OutputStream output,Observer observer) {
        forward(runId,authorizedInput,output,null,observer);
    }
    public void forward(long runId,Object authorizedInput,java.io.OutputStream output,PersonalModels.Connection personal,Observer observer) {
        var payload=new java.util.HashMap<String,Object>();
        payload.put("runId",Long.toString(runId));
        payload.put("input",authorizedInput);
        if(personal!=null) payload.put("personal",personal);
        String trace=trace();
        try {
            worker.post().uri("/internal/v1/runs/stream").header("X-Trace-Id",trace)
                .accept(org.springframework.http.MediaType.TEXT_EVENT_STREAM).body(payload)
                .exchange((req,res)->{
                    var type=res.getHeaders().getContentType();
                    if (!res.getStatusCode().is2xxSuccessful() || type==null ||
                            !type.isCompatibleWith(org.springframework.http.MediaType.TEXT_EVENT_STREAM)) throw unavailable();
                    relay(runId,trace,res.getBody(),output,observer);
                    return null;
                });
        } catch (org.springframework.web.client.RestClientException e) { throw unavailable(); }
    }
    void relay(long runId,String trace,java.io.InputStream input,java.io.OutputStream output,Observer observer) throws java.io.IOException {
        var reader=new java.io.BufferedReader(new java.io.InputStreamReader(input,java.nio.charset.StandardCharsets.UTF_8));
        long deadline=System.nanoTime()+Duration.ofMinutes(3).toNanos();
        String event="",id="";
        var data=new StringBuilder();
        long last=-1;
        boolean connected=true;
        var line=new StringBuilder();
        for (int c;(c=reader.read())!=-1;) {
            if (System.nanoTime()>deadline || line.length()+data.length()>65536) throw unavailable();
            if (c=='\r') continue;
            if (c!='\n') { line.append((char)c); continue; }
            String s=line.toString();
            line.setLength(0);
            if (s.startsWith("id:")) id=s.substring(3).strip();
            else if (s.startsWith("event:")) event=s.substring(6).strip();
            else if (s.startsWith("data:")) data.append(s.substring(5)).append('\n');
            else if (s.isEmpty() && !data.isEmpty()) {
                var envelope=json.readTree(data.toString());
                var fields=envelope.path("data");
                long seq=fields.path("seq").asLong(-1);
                if (!EVENTS.contains(event) || !trace.equals(envelope.path("traceId").asText()) ||
                        !Long.toString(runId).equals(fields.path("runId").asText()) || seq<=last ||
                        !Long.toString(seq).equals(id)) throw unavailable();
                var safe=json.createObjectNode();
                for (String key:java.util.List.of("runId","seq","status","tool","summary","delta","resultRef","mode","retries","durationMs"))
                    if (fields.path(key).isValueNode()) safe.set(key,fields.path(key));
                if(event.equals("usage")) {
                    for(String key:java.util.List.of("operation","resultCode","modelName","inputTokens","outputTokens"))
                        if(fields.path(key).isValueNode()) safe.set(key,fields.path(key));
                    observer.accept(event,safe);
                    last=seq;
                    event=id="";
                    data.setLength(0);
                    continue;
                }
                if (event.equals("artifact") || event.equals("checkpoint")) {
                    if(event.equals("checkpoint")) safe.set("checkpoint",fields.path("checkpoint"));
                    else safe.put("chunk",fields.path("chunk").asText());
                    observer.accept(event,safe);
                    last=seq;
                    event=id="";
                    data.setLength(0);
                    continue;
                }
                observer.accept(event,safe);
                boolean failed=event.equals("failed") || event.equals("error");
                var body=new ApiResponse<>(failed?"AI_FAILED":"OK",failed?"任务失败":"成功",safe,trace);
                String frame="id: "+seq+"\nevent: "+event+"\ndata: "+json.writeValueAsString(body)+"\n\n";
                if (connected) {
                    try {
                        output.write(frame.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                        output.flush();
                    } catch(java.io.IOException disconnected) {
                        // 浏览器掉线时继续消费同一次上游请求，允许重新鉴权后读取终态。
                        connected=false;
                    }
                }
                if (failed || event.equals("task_completed") || event.equals("completed") || event.equals("cancelled")) return;
                last=seq;
                event=id="";
                data.setLength(0);
            }
        }
        throw unavailable();
    }

    public boolean healthy() {
        String trace = trace();
        var response = client.get().uri("/internal/v1/health")
                .header("X-Trace-Id", trace)
                .retrieve()
                .body(new ParameterizedTypeReference<ApiResponse<AiHealth>>() {});
        return response != null && "OK".equals(response.code()) && response.data() != null
                && "UP".equals(response.data().status()) && trace.equals(response.traceId());
    }

    private record AiHealth(String status) {}
}
