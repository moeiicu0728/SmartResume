package cn.smartresume.system;
import cn.smartresume.common.Problem;
import static cn.smartresume.system.PersonalModels.*;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PersonalModelsTests {
    @Test void encryptionBoundToUserAndProvider() {
        var store=new PersonalModels(null,java.util.UUID.randomUUID().toString().repeat(2));
        var input=new Connection(Provider.DEEPSEEK,"example",java.util.UUID.randomUUID().toString());
        var bytes=store.encrypt(1,input);
        assertFalse(input.toString().contains(input.apiKey()));
        assertEquals(input.apiKey(),store.decrypt(1,input.provider(),bytes));
        assertThrows(Problem.class,()->store.decrypt(2,input.provider(),bytes));
        assertThrows(Problem.class,()->store.decrypt(1,Provider.OPENAI,bytes));
        bytes[0]^=1;
        assertThrows(Problem.class,()->store.decrypt(1,input.provider(),bytes));
    }
    @Test void validatesBeforeRequest() {
        assertThrows(Problem.class,()->new Connection(Provider.QWEN,"sk-secret","invalidkey"));
        assertThrows(Problem.class,()->new Connection(Provider.QWEN,"example","broken\nheader"));
    }
}
