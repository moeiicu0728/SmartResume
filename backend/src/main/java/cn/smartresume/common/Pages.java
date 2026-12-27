package cn.smartresume.common;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import java.util.*;

public class Pages {
    public static Page<Map<String,Object>> page(int page,int size) {
        Problem.require(page > 0 && page <= 1000000 && size > 0 && size <= 100);
        return new Page<>(page,size);
    }
    public static ApiResponse<?> result(Page<Map<String,Object>> page) {
        return ApiResponse.ok(Map.of("page",page.getCurrent(),"size",page.getSize(),
                "total",page.getTotal(),"items",page.getRecords()));
    }
}
