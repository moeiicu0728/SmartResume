package cn.smartresume.resume;

import cn.smartresume.common.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import javax.imageio.ImageIO;
import javax.imageio.stream.MemoryCacheImageInputStream;
import javax.xml.stream.*;
import org.apache.pdfbox.Loader;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
public class Uploads {
    private final Business b;
    public Uploads(Business b) { this.b=b; }
    public record Source(byte[] bytes,String format) {}

    private static Problem unsupported() {
        return new Problem(415,"UNSUPPORTED_MEDIA_TYPE","文件格式无效、加密或内容与扩展名不符");
    }
    private static byte[] bytes(MultipartFile file,int max) throws IOException {
        if (file.isEmpty()) throw Problem.invalid();
        if (file.getSize()>max) throw new Problem(413,"FILE_TOO_LARGE","文件超过大小限制");
        return file.getBytes();
    }
    public String store(byte[] bytes) {
        String key=UUID.randomUUID().toString();
        b.db.update("INSERT INTO private_files VALUES(?,?,?)",key,Business.uid(),bytes);
        return key;
    }
    public byte[] avatar(MultipartFile file) {
        try (var stream=new MemoryCacheImageInputStream(new ByteArrayInputStream(bytes(file,2<<20)))) {
            var reader=ImageIO.getImageReaders(stream).next();
            try {
                String type=reader.getFormatName().toLowerCase(Locale.ROOT);
                if (!Set.of("png","jpeg").contains(type)) throw unsupported();
                reader.setInput(stream);
                if (reader.getWidth(0)>2048 || reader.getHeight(0)>2048) throw unsupported();
                var image=reader.read(0);
                var out=new ByteArrayOutputStream();
                if (!ImageIO.write(image,"png",out) || out.size()>(10<<20)) throw unsupported();
                return out.toByteArray();
            } finally { reader.dispose(); }
        } catch (Problem p) { throw p; }
        catch (Exception e) { throw unsupported(); }
    }
    public Source source(MultipartFile file) {
        try {
            var data=bytes(file,10<<20);
            String name=Objects.toString(file.getOriginalFilename(),"").toLowerCase(Locale.ROOT);
            if (name.endsWith(".pdf") && new String(data,0,5,StandardCharsets.US_ASCII).equals("%PDF-")) {
                try (var pdf=Loader.loadPDF(data)) {
                    if (pdf.isEncrypted() || pdf.getNumberOfPages()<1) throw unsupported();
                    pdf.getPage(0);
                }
                return new Source(data,"PDF");
            }
            if (name.endsWith(".docx") && docx(data)) return new Source(data,"DOCX");
            throw unsupported();
        } catch (Problem p) { throw p; }
        catch (Exception e) { throw unsupported(); }
    }
    // 不解压到磁盘，限制条目数量、总展开量并检查 OOXML 主文档。
    private boolean docx(byte[] data) throws Exception {
        Set<String> names=new HashSet<>();
        boolean document=false,types=false;
        int remaining=32<<20;
        try (var zip=new ZipInputStream(new ByteArrayInputStream(data))) {
            ZipEntry entry;
            while ((entry=zip.getNextEntry())!=null) {
                String name=entry.getName();
                if (!names.add(name) || names.size()>1024 || name.endsWith("vbaProject.bin")) return false;
                var output=new ByteArrayOutputStream();
                byte[] buf=new byte[8192];
                for (int n;(n=zip.read(buf))!=-1;) {
                    if ((remaining-=n)<0) return false;
                    if (name.equals("word/document.xml") || name.equals("[Content_Types].xml")) output.write(buf,0,n);
                }
                if (output.size()==0) continue;
                var factory=XMLInputFactory.newFactory();
                factory.setProperty(XMLInputFactory.SUPPORT_DTD,false);
                factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,false);
                var xml=factory.createXMLStreamReader(new ByteArrayInputStream(output.toByteArray()));
                int depth=0;
                while (xml.hasNext()) {
                    int event=xml.next();
                    if (event==XMLStreamConstants.END_ELEMENT) depth--;
                    if (event!=XMLStreamConstants.START_ELEMENT) continue;
                    if (++depth>128) return false;
                    if (name.equals("word/document.xml")) {
                        if (depth==1 && (!"document".equals(xml.getLocalName()) ||
                            !Set.of("http://schemas.openxmlformats.org/wordprocessingml/2006/main",
                                    "http://purl.oclc.org/ooxml/wordprocessingml/main").contains(xml.getNamespaceURI()))) return false;
                        if (depth==2 && "body".equals(xml.getLocalName())) document=true;
                    } else if ("Override".equals(xml.getLocalName()) &&
                            "/word/document.xml".equals(xml.getAttributeValue(null,"PartName")) &&
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
                                .equals(xml.getAttributeValue(null,"ContentType"))) types=true;
                }
                xml.close();
            }
        }
        return document && types && names.contains("_rels/.rels");
    }
}
