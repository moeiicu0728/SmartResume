package cn.smartresume.system;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface SchemaMapper {
    @Select("SELECT COUNT(*) FROM schema_versions WHERE version = 5")
    int baselineInstalled();
}
