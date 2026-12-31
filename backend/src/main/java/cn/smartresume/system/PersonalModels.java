package cn.smartresume.system;

import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.crypto.encrypt.Encryptors;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import static cn.smartresume.common.Business.uid;
import static cn.smartresume.common.Problem.require;

/** 只在发起本人授权的请求时解密。绑定账号和服务商，禁止携带旧密钥切换接收方。 */
@Service
public class PersonalModels {
    private final Business b;
    private final String secret;
    public PersonalModels(Business b,@Value("${MODEL_VAULT_SECRET:${smart-resume.jwt-secret}}") String secret) {
        if(secret.length()<43) throw new IllegalArgumentException("个人模型加密配置不完整");
        this.b=b;
        this.secret=secret;
    }
    public enum Provider { DEEPSEEK, OPENAI, QWEN, SILICONFLOW }
    public record Connection(Provider provider,String model,String apiKey) {
        public Connection {
            require(provider!=null && model!=null && model.matches("[A-Za-z0-9][A-Za-z0-9_./:-]{0,127}")
                    && !model.toLowerCase(Locale.ROOT).startsWith("sk-"));
            require(apiKey!=null && apiKey.matches("[!-~]{8,512}") && !model.equals(apiKey));
        }
        @Override public String toString(){return "Connection[redacted]";}
    }

    private org.springframework.security.crypto.encrypt.BytesEncryptor cipher(long user,Provider provider) {
        String salt="smartresume:chat:v1:"+user+":"+provider;
        return Encryptors.stronger(secret,HexFormat.of().formatHex(salt.getBytes(StandardCharsets.UTF_8)));
    }
    byte[] encrypt(long user,Connection c) {
        return cipher(user,c.provider).encrypt(c.apiKey.getBytes(StandardCharsets.UTF_8));
    }
    String decrypt(long user,Provider provider,byte[] value) {
        try { return new String(cipher(user,provider).decrypt(value),StandardCharsets.UTF_8); }
        catch (RuntimeException e) { throw new Problem(409,"KEY_INVALID","请重新填写 API Key 并保存"); }
    }
    public Map<String,Object> status() {
        var rows=b.db.queryForList("SELECT provider,model_name FROM users WHERE id=? AND encrypted_key IS NOT NULL",uid());
        var out=new HashMap<String,Object>();
        out.put("configured",!rows.isEmpty());
        if(!rows.isEmpty()) {
            out.put("provider",rows.get(0).get("provider"));
            out.put("model",rows.get(0).get("model_name"));
        }
        out.put("authorized",Boolean.TRUE.equals(b.db.queryForObject(
                "SELECT EXISTS(SELECT 1 FROM users WHERE id=? AND external_ai_enabled=1)",Boolean.class,uid())));
        return out;
    }
    public Connection current() {
        var rows=b.db.queryForList("SELECT provider,model_name,encrypted_key FROM users WHERE id=? AND encrypted_key IS NOT NULL",uid());
        if(rows.isEmpty()) return null;
        var row=rows.get(0);
        Provider provider=Provider.valueOf((String)row.get("provider"));
        return new Connection(provider,(String)row.get("model_name"),decrypt(uid(),provider,(byte[])row.get("encrypted_key")));
    }
    @Transactional
    public void save(Connection c,boolean authorized) {
        b.db.update("""
            UPDATE users SET external_ai_enabled=?,provider=?,model_name=?,encrypted_key=? WHERE id=?
            """,authorized,c.provider.name(),c.model,encrypt(uid(),c),uid());
    }
    @Transactional
    public void delete() {
        b.db.update("UPDATE users SET external_ai_enabled=0,provider=NULL,model_name=NULL,encrypted_key=NULL WHERE id=?",uid());
    }
}
