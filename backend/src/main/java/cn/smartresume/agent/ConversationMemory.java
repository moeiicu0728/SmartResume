package cn.smartresume.agent;

import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.stereotype.Component;
import static cn.smartresume.common.Business.uid;
import static cn.smartresume.common.Problem.require;

/** 检查点只存当前会话的最新投影。用户行串行化开始、清除与撤回授权。 */
@Component
public class ConversationMemory {
    private final Business b;
    public ConversationMemory(Business b) { this.b=b; }

    public void lockUser(){
        b.one("SELECT id FROM users WHERE id=? FOR UPDATE",uid());
        b.db.update("""
            UPDATE agent_runs SET status='FAILED',error_code='INTERRUPTED',finished_at=NOW(3)
            WHERE user_id=? AND task_type='CHAT' AND status='RUNNING' AND created_at<NOW()-INTERVAL 4 MINUTE
            """,uid());
    }
    public ObjectNode read(Object raw) {
        if(raw!=null && raw.toString().startsWith("{") && b.decode(raw) instanceof ObjectNode n) return n;
        return JsonNodeFactory.instance.objectNode();
    }
    public ObjectNode lockChat(long chat) {
        var row=b.one("SELECT summary FROM conversations WHERE id=? AND user_id=? FOR UPDATE",chat,uid());
        if(b.db.queryForObject("SELECT COUNT(*) FROM agent_runs WHERE user_id=? AND conversation_id=? AND status='RUNNING'",Integer.class,uid(),chat)>0)
            throw new Problem(409,"RUNNING","当前会话仍在处理，请先停止任务");
        var saved=read(row.get("summary"));
        if(row.get("summary")==null) saved.put("legacy",true);
        return saved;
    }
    public void clearAll(){
        lockUser();
        if(b.db.queryForObject("SELECT COUNT(*) FROM agent_runs WHERE user_id=? AND status='RUNNING' AND task_type='CHAT'",Integer.class,uid())>0)
            throw new Problem(409,"RUNNING","请先停止正在运行的助手任务");
        // 保留用户可查看的历史，不允许从旧消息重新构造已清除的上下文。
        b.db.update("UPDATE conversations SET summary='{}',updated_at=updated_at WHERE user_id=?",uid());
    }
    public void checkpoint(long chat,long run,JsonNode checkpoint){
        require(checkpoint.isObject() && (uid()+":"+chat).equals(checkpoint.path("thread_id").asText())
                && checkpoint.path("memory").isObject() && checkpoint.path("version").asLong()>0);
        String serialized=b.encode(checkpoint);
        require(serialized.length()<=12000);
        if(b.db.update("""
            UPDATE conversations c JOIN agent_runs a ON a.conversation_id=c.id AND a.user_id=c.user_id
            SET c.summary=JSON_SET(c.summary,'$.checkpoint',CAST(? AS JSON))
            WHERE c.id=? AND c.user_id=? AND a.id=? AND a.status='RUNNING'
              AND COALESCE(JSON_EXTRACT(c.summary,'$.checkpoint.version')+0,0)<?
            """,serialized,chat,uid(),run,checkpoint.path("version").asLong())!=1) throw Problem.stale();
    }
}
