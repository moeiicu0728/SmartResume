package cn.smartresume.resume;

import cn.smartresume.common.Problem;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.zip.*;
import org.springframework.mock.web.MockMultipartFile;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.*;

class UploadsTests {
    private MockMultipartFile docx(String root) throws Exception {
        var bytes=new ByteArrayOutputStream();
        try (var zip=new ZipOutputStream(bytes)) {
            zip.putNextEntry(new ZipEntry("_rels/.rels"));
            zip.write("<Relationships/>".getBytes(StandardCharsets.UTF_8));
            zip.putNextEntry(new ZipEntry("[Content_Types].xml"));
            zip.write("""
                <Types><Override PartName="/word/document.xml"
                ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>
                """.getBytes(StandardCharsets.UTF_8));
            zip.putNextEntry(new ZipEntry("word/document.xml"));
            zip.write(root.getBytes(StandardCharsets.UTF_8));
        }
        return new MockMultipartFile("file","简历.docx","application/zip",bytes.toByteArray());
    }
    @Test void verifyDocumentStructure() throws Exception {
        var files=new Uploads(null);
        assertThat(files.source(docx("""
            <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:body><w:p><w:r><w:t>中文简历</w:t></w:r></w:p></w:body></w:document>
            """)).format()).isEqualTo("DOCX");
        assertThatThrownBy(()->files.source(docx("<fake/>"))).isInstanceOf(Problem.class);
        assertThatThrownBy(()->files.avatar(docx("<fake/>"))).isInstanceOf(Problem.class);
    }
}
