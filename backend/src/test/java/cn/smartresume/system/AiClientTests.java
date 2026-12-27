package cn.smartresume.system;

import cn.smartresume.common.Problem;
import cn.smartresume.config.AppProperties;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import java.io.*;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.web.client.RestClient;
import static org.assertj.core.api.Assertions.*;

class AiClientTests {
    private String frame(String trace,String id,String type) {
        return """
            id: 1
            event: %s
            data: {"traceId":"%s","data":{"seq":1,"runId":"%s","summary":"完成","privateInput":"hidden"}}

            """.formatted(type,trace,id);
    }
    @Test void disconnectedReaderStillCommitsTerminalEvent() throws Exception {
        var secret=UUID.randomUUID().toString();
        var trace=UUID.randomUUID().toString();
        var client=new AiClient(RestClient.builder(),new AppProperties("http://localhost",secret,secret,"test"),new ObjectMapper());
        String input=frame(trace,"4","task_started")+
            frame(trace,"4","usage").replace("id: 1","id: 2").replace("\"seq\":1","\"seq\":2")+
            frame(trace,"4","task_completed").replace("id: 1","id: 3").replace("\"seq\":1","\"seq\":3");
        var events=new java.util.ArrayList<String>();
        var disconnected=new OutputStream(){ public void write(int value) throws IOException { throw new IOException(); } };
        client.relay(4,trace,new ByteArrayInputStream(input.getBytes(StandardCharsets.UTF_8)),disconnected,(event,data)->events.add(event));
        assertThat(events).containsExactly("task_started","usage","task_completed");
        var out=new ByteArrayOutputStream();
        client.relay(4,trace,new ByteArrayInputStream(input.getBytes(StandardCharsets.UTF_8)),out,(e,d)->{});
        assertThat(out.toString(StandardCharsets.UTF_8)).contains("task_completed").doesNotContain("usage","privateInput");
    }
    @Test void streamOverAuthenticatedHttp() throws Exception {
        String token=UUID.randomUUID().toString(),trace=UUID.randomUUID().toString();
        var server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        server.createContext("/internal/v1/runs/stream",ex->{
            try (ex) {
                if (!token.equals(ex.getRequestHeaders().getFirst("X-Internal-Token")) ||
                    !trace.equals(ex.getRequestHeaders().getFirst("X-Trace-Id"))) {
                    ex.sendResponseHeaders(403,-1); return;
                }
                ex.getRequestBody().readAllBytes();
                var bytes=frame(trace,"2","completed").getBytes(StandardCharsets.UTF_8);
                ex.getResponseHeaders().add("Content-Type","text/event-stream");
                ex.sendResponseHeaders(200,bytes.length);
                ex.getResponseBody().write(bytes);
            }
        });
        server.start();
        try (var ignored=MDC.putCloseable("traceId",trace)) {
            var config=new AppProperties("http://127.0.0.1:"+server.getAddress().getPort(),token,token,"test");
            var client=new AiClient(RestClient.builder(),config,new ObjectMapper());
            var out=new ByteArrayOutputStream();
            client.forward(2,"safe",out);
            assertThat(out.toString(StandardCharsets.UTF_8)).contains("event: completed","完成",trace).doesNotContain("hidden");
            assertThatThrownBy(()->client.forward(3,"safe",out)).isInstanceOf(Problem.class);
            assertThatThrownBy(()->client.cancel(2)).isInstanceOf(Problem.class);
        } finally { server.stop(0); }
    }
}
