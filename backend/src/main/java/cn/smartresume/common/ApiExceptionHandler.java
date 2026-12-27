package cn.smartresume.common;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.ErrorResponse;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.http.converter.HttpMessageNotReadableException;

@RestControllerAdvice
public class ApiExceptionHandler {
    private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiResponse<Void>> handle(Exception ex) {
        if (ex instanceof Problem p)
            return ResponseEntity.status(p.status).body(ApiResponse.of(p.code,p.getMessage(),null));
        if (ex instanceof org.springframework.web.bind.MethodArgumentNotValidException)
            return ResponseEntity.badRequest().body(ApiResponse.of("INVALID_REQUEST","请检查输入内容及长度",null));
        if (ex instanceof org.springframework.dao.DuplicateKeyException)
            return ResponseEntity.status(409).body(ApiResponse.of("DUPLICATE","邮箱、名称或别名已被使用",null));
        if (ex instanceof org.springframework.dao.TransientDataAccessException ||
                ex instanceof org.springframework.jdbc.CannotGetJdbcConnectionException)
            return ResponseEntity.status(503).body(ApiResponse.of("BUSY","服务繁忙，请稍后重试",null));
        int status = ex instanceof ErrorResponse e ? e.getStatusCode().value() : 500;
        if (ex instanceof HttpMessageNotReadableException || ex instanceof org.springframework.beans.TypeMismatchException
                || ex instanceof org.springframework.web.multipart.MultipartException && status != 413) {
            status = 400;
        }
        String code = switch (status) {
            case 400 -> "INVALID_REQUEST";
            case 404 -> "NOT_FOUND";
            case 405 -> "METHOD_NOT_ALLOWED";
            case 413 -> "FILE_TOO_LARGE";
            case 415 -> "UNSUPPORTED_MEDIA_TYPE";
            default -> status >= 500 ? "INTERNAL_ERROR" : "INVALID_REQUEST";
        };
        if (status >= HttpStatus.INTERNAL_SERVER_ERROR.value()) {
            log.error("请求处理失败 traceId={} type={}", MDC.get("traceId"), ex.getClass().getSimpleName());
        }
        return ResponseEntity.status(status).body(ApiResponse.of(code,
                status >= 500 ? "服务异常，请稍后重试" : "请求无效或资源不存在", null));
    }
}
