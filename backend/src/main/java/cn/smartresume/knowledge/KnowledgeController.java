package cn.smartresume.knowledge;

import cn.smartresume.common.*;
import cn.smartresume.system.AiClient;
import cn.smartresume.resume.Uploads;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.io.IOException;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Problem.*;

@RestController
@RequestMapping("/api/v1/admin/knowledge")
public class KnowledgeController {
    static final List<String> CATEGORIES=List.of("简历写作规范","STAR法则","项目经历写作技巧","Java岗位技能要求",
        "Python岗位技能要求","前端岗位技能要求","数据分析岗位技能要求","应届毕业生求职建议","简历常见问题","面试准备知识");
    private final Business b;
    private final AiClient ai;
    private final TransactionTemplate tx;
    private final Uploads files;
    private final KnowledgeSearch search;
    public KnowledgeController(Business b,AiClient ai,TransactionTemplate tx,Uploads files,KnowledgeSearch search) {
        this.search=search;
        this.b=b;this.ai=ai;this.tx=tx;this.files=files;
    }
    record Search(@NotBlank @Size(max=240) String query,@Min(1) @Max(10) Integer topK,
                  @DecimalMin("0") @DecimalMax("1") Double threshold,String category,boolean generate) {}
    record Reindex(@Positive int revision,@Min(64) @Max(480) Integer chunkSize,@Min(0) @Max(479) Integer chunkOverlap) {}

    @GetMapping
    public ApiResponse<?> list() {
        var rows=b.db.queryForList("""
            SELECT CAST(d.id AS CHAR) id,title,category,source_uri sourceUri,license_note licenseNote,
             file_format format,embedding_model model,revision,index_key sourceId,index_status status,
             chunk_size chunkSize,chunk_overlap chunkOverlap,
             DATE_FORMAT(d.updated_at,'%Y-%m-%dT%H:%i:%s.%fZ') updatedAt,
             (SELECT COUNT(*) FROM knowledge_chunks k WHERE k.document_id=d.id AND k.revision=d.revision) chunks
             FROM knowledge_documents d ORDER BY updated_at DESC,id DESC
            """);
        return ok(Map.of("items",rows,"categories",CATEGORIES));
    }

    @PostMapping("/search")
    public ApiResponse<?> search(@Valid @RequestBody Search input) {
        String category=Objects.toString(input.category,"");
        require(category.isEmpty() || CATEGORIES.contains(category));
        return ok(search.find(category,input.query,input.topK,input.threshold,input.generate));
    }

    @PostMapping
    public ApiResponse<?> upload(@RequestParam MultipartFile file,@RequestParam String category,
            @RequestParam String licenseNote,@RequestParam boolean approved,
            @RequestParam(required=false) Integer chunkSize,@RequestParam(required=false) Integer chunkOverlap,
            @RequestParam(required=false) Long replaceId,@RequestParam(required=false) Integer revision)
            throws IOException {
        String name=Objects.toString(file.getOriginalFilename(),"");
        require(approved && CATEGORIES.contains(category) && !licenseNote.isBlank() && licenseNote.length()<=255);
        require(!file.isEmpty() && file.getSize()<=10485760 && name.length()<=200 && name.lastIndexOf('.')>0
                && name.chars().noneMatch(ch->ch<32||ch=='/'||ch==92));
        String format=name.substring(name.lastIndexOf('.')+1).toUpperCase(Locale.ROOT);
        if(!Set.of("MD","TXT","PDF","DOCX").contains(format))
            throw new Problem(415,"FILE_FORMAT","仅支持 Markdown、TXT、PDF、DOCX");
        byte[] bytes=Set.of("PDF","DOCX").contains(format)?files.source(file).bytes():file.getBytes();
        var prior=replaceId==null?null:current(replaceId,revision);
        return publish(prior,bytes,name,format,category,licenseNote,chunkSize,chunkOverlap);
    }

    private Map<String,Object> current(long id,Integer revision) {
        var row=b.one("SELECT * FROM knowledge_documents WHERE id=?",id);
        if(revision==null || ((Number)row.get("revision")).intValue()!=revision) throw stale();
        return row;
    }
    @PostMapping("/{id}/reindex")
    public ApiResponse<?> reindex(@PathVariable long id,@Valid @RequestBody Reindex input) {
        var row=current(id,input.revision);
        var bytes=(byte[])b.one("SELECT payload FROM private_files WHERE storage_key=?",row.get("storage_key")).get("payload");
        return publish(row,bytes,(String)row.get("title"),(String)row.get("file_format"),(String)row.get("category"),
            (String)row.get("license_note"),input.chunkSize!=null?input.chunkSize:((Number)row.get("chunk_size")).intValue(),
            input.chunkOverlap!=null?input.chunkOverlap:((Number)row.get("chunk_overlap")).intValue());
    }

    private String digest(byte[] bytes) {
        try {return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));}
        catch(NoSuchAlgorithmException e){throw new IllegalStateException(e);}
    }
    private void retire(String key) {
        if(key==null) return;
        try { ai.knowledge("delete",Map.of("key",key)); }
        catch(Problem e) {
            org.slf4j.LoggerFactory.getLogger(getClass()).warn("未发布的派生索引待清理 key={}",key);
        }
    }

    // 先构建唯一候选索引，再以版本条件原子切换白名单。事务内不调用模型。
    private ApiResponse<?> publish(Map<String,Object> prior,byte[] bytes,String name,String format,String category,
                                   String license,Integer size,Integer overlap) {
        require(size==null || size>=64 && size<=480);
        require(overlap==null || overlap>=0 && overlap<(size==null?480:size));
        int version=prior==null?1:((Number)prior.get("revision")).intValue()+1;
        String key=UUID.randomUUID().toString();
        String hash=digest(bytes);
        if(prior==null && b.db.queryForObject("SELECT COUNT(*) FROM knowledge_documents WHERE content_hash=?",Integer.class,hash)>0)
            throw new Problem(409,"DUPLICATE_DOCUMENT","该文档内容已存在");
        var args=new HashMap<String,Object>();
        args.put("name",name);args.put("file",Base64.getEncoder().encodeToString(bytes));
        args.put("revision",version);args.put("category",category);args.put("key",key);
        args.put("format",format);args.put("chunk_size",size);args.put("chunk_overlap",overlap);
        long id;
        try {
            var result=ai.knowledge("index",args);
            var chunks=result.path("chunks");
            require(chunks.isArray() && !chunks.isEmpty() && chunks.size()<=512);
            String model=result.path("model").asText();
            int block=result.path("chunkSize").asInt(),shared=result.path("chunkOverlap").asInt();
            id=Objects.requireNonNull(tx.execute(t->{
                long doc;
                String storage=files.store(bytes);
                if(prior==null) {
                    doc=b.insert("""
                        INSERT INTO knowledge_documents(title,source_uri,license_note,storage_key,content_hash,category,
                           file_format,embedding_model,chunk_size,chunk_overlap,index_status,index_key)
                        VALUES(?,?,?,?,?,?,?,?,?,?,'READY',?)
                        """,name,"upload:"+name,license,storage,hash,category,format,model,block,shared,key);
                } else {
                    doc=((Number)prior.get("id")).longValue();
                    if(b.db.update("""
                        UPDATE knowledge_documents SET title=?,source_uri=?,license_note=?,storage_key=?,content_hash=?,
                        category=?,file_format=?,embedding_model=?,chunk_size=?,chunk_overlap=?,revision=?,index_key=?,index_status='READY'
                        WHERE id=? AND revision=? AND index_status!='DISABLED'
                        """,name,"upload:"+name,license,storage,hash,category,format,model,block,shared,version,key,doc,version-1)!=1)
                        throw stale();
                    b.db.update("DELETE FROM knowledge_chunks WHERE document_id=?",doc);
                    b.db.update("DELETE FROM private_files WHERE storage_key=?",prior.get("storage_key"));
                }
                int n=0;
                for(var chunk:chunks) {
                    String vector=chunk.path("vectorKey").asText();
                    require(vector.equals(key+"-"+(++n)));
                    b.db.update("""
                        INSERT INTO knowledge_chunks(document_id,revision,ordinal_no,locator,vector_key)
                        VALUES(?,?,?,?,?)
                        """,doc,version,n,chunk.path("locator").asText(),vector);
                }
                b.audit(version==1?"PUBLISH":"REINDEX","KNOWLEDGE",doc);
                return doc;
            }));
        } catch(RuntimeException ex) {
            retire(key);
            throw ex;
        }
        if(prior!=null) retire((String)prior.get("index_key"));
        return ok(Map.of("id",Long.toString(id),"sourceId",key,"revision",version));
    }

    @DeleteMapping("/{id}")
    public ApiResponse<?> remove(@PathVariable long id,@RequestParam int revision) {
        var row=current(id,revision);
        tx.executeWithoutResult(t->{
            if(b.db.update("UPDATE knowledge_documents SET index_status='DISABLED' WHERE id=? AND revision=?",id,revision)!=1)
                throw stale();
            b.audit("DISABLE","KNOWLEDGE",id);
        });
        if(row.get("index_key")!=null) ai.knowledge("delete",Map.of("key",row.get("index_key")));
        tx.executeWithoutResult(t->{
            b.db.update("DELETE FROM knowledge_chunks WHERE document_id=?",id);
            if(b.db.update("DELETE FROM knowledge_documents WHERE id=? AND revision=? AND index_status='DISABLED'",id,revision)!=1)
                throw stale();
            b.db.update("DELETE FROM private_files WHERE storage_key=?",row.get("storage_key"));
            b.audit("DELETE","KNOWLEDGE",id);
        });
        return ok(null);
    }
}
