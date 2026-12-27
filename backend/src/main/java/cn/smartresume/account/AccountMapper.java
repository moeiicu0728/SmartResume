package cn.smartresume.account;

import org.apache.ibatis.annotations.*;

@Mapper
public interface AccountMapper {
    @Select("SELECT role FROM users WHERE id=#{id} AND token_version=#{version} AND status='ACTIVE'")
    String activeRole(long id,long version);
}
