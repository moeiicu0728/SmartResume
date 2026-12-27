package cn.smartresume.account;

import cn.smartresume.common.Problem;
import cn.smartresume.config.AppProperties;
import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.*;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.*;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;

@Service
public class Credentials {
    private final AppProperties config;
    private final BCryptPasswordEncoder encoder = new BCryptPasswordEncoder(11);
    private final String dummy = encoder.encode(UUID.randomUUID().toString());
    private final Map<String,Integer> attempts = new HashMap<>();
    private long minute;

    public Credentials(AppProperties config) { this.config=config; }

    synchronized void limit(String ip) {
        long now = System.currentTimeMillis()/60000;
        if (now != minute) { minute=now; attempts.clear(); }
        if (attempts.size() >= 50000 || attempts.merge(ip,1,Integer::sum)>10)
            throw new Problem(429,"RATE_LIMITED","请求过于频繁，请稍后重试");
    }
    private void validate(String value) {
        int n=value.getBytes(StandardCharsets.UTF_8).length;
        Problem.require(n >= 8 && n <= 72 && !value.isBlank());
    }
    public String hash(String password) { validate(password); return encoder.encode(password); }
    boolean matches(String password, String hash) {
        validate(password);
        return encoder.matches(password,hash==null ? dummy : hash) && hash!=null;
    }
    Map<String,Object> issue(String subject,String role,int version,Object user) {
        Instant now=Instant.now(), expiry=now.plusSeconds(1800);
        var claims=new JWTClaimsSet.Builder().subject(subject).issuer(config.jwtIssuer())
                .issueTime(Date.from(now)).expirationTime(Date.from(expiry)).jwtID(UUID.randomUUID().toString())
                .claim("roles",List.of(role)).claim("tokenVersion",version).build();
        var jwt=new SignedJWT(new JWSHeader(JWSAlgorithm.HS256),claims);
        try { jwt.sign(new MACSigner(config.jwtSecret())); }
        catch (JOSEException e) { throw new IllegalStateException(); }
        return Map.of("accessToken",jwt.serialize(),"expiresAt",expiry,"user",user);
    }
}
