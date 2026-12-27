package cn.smartresume.common;

public class Problem extends RuntimeException {
    public final int status;
    public final String code;
    public Problem(int status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }
    public static Problem invalid() { return new Problem(400,"INVALID_REQUEST","请检查输入内容及长度"); }
    public static Problem missing() { return new Problem(404,"NOT_FOUND","资源不存在或已归档"); }
    public static Problem stale() { return new Problem(409,"VERSION_CONFLICT","内容已更新，请刷新后重试"); }
    public static void require(boolean ok) { if (!ok) throw invalid(); }
}
