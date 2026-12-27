package cn.smartresume.common;

import org.slf4j.MDC;

public record ApiResponse<T>(String code, String message, T data, String traceId) {
    public static <T> ApiResponse<T> of(String code, String message, T data) {
        return new ApiResponse<>(code, message, data, MDC.get("traceId"));
    }

    public static <T> ApiResponse<T> ok(T data) {
        return of("OK", "成功", data);
    }
}
