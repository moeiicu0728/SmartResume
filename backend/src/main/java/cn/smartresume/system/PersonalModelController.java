package cn.smartresume.system;

import cn.smartresume.common.ApiResponse;
import cn.smartresume.common.Problem;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.web.bind.annotation.*;
import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.system.PersonalModels.*;

@RestController
@RequestMapping("/api/v1/me/chat-model")
public class PersonalModelController {
    private final PersonalModels models;
    private final ModelPolicy policy;
    private final AiClient ai;
    PersonalModelController(PersonalModels models,ModelPolicy policy,AiClient ai) {
        this.models=models; this.policy=policy; this.ai=ai;
    }
    record Form(@NotNull Provider provider,@NotBlank @Size(max=128) String model,
                @Size(max=512) String apiKey,@NotNull Boolean authorized) {
        @Override public String toString(){return "Form[redacted]";}
    }
    private Connection resolve(Form form) {
        var key=form.apiKey;
        if(key==null || key.isEmpty()) {
            var old=models.current();
            if(old==null || old.provider()!=form.provider)
                throw new Problem(400,"KEY_REQUIRED","请填写该服务商的 API Key");
            key=old.apiKey();
        }
        return new Connection(form.provider,form.model,key);
    }
    @GetMapping
    public ApiResponse<?> status() {
        var result=models.status();
        result.put("enabled",policy.config().enabled());
        return ok(result);
    }
    @PutMapping
    public ApiResponse<?> save(@RequestBody @Valid Form form) {
        models.save(resolve(form),form.authorized);
        return status();
    }
    @DeleteMapping
    public ApiResponse<?> remove() { models.delete(); return status(); }

    @PostMapping("/test")
    public ApiResponse<?> test(@RequestBody @Valid Form form) {
        if(!form.authorized || !policy.config().enabled())
            throw new Problem(403,"MODEL_DISABLED","连接测试需要外部模型授权和管理员许可");
        var result=ai.testModel(resolve(form));
        if(!result.path("connected").asBoolean(false))
            throw new Problem(422,"MODEL_UNAVAILABLE","连接失败，请检查网络、模型名称、额度和 API Key");
        return ok(java.util.Map.of("connected",true));
    }
}
