package com.springboot.mapper;

import com.springboot.pojo.Admin;
import com.springboot.pojo.User;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface UserMapper {

    @Select("select userId as userId, userName as userName, userAccount as userAccount, Introduction as introduction, password from `user` where userAccount = #{account} and password = #{password} limit 1")
    User findUserByAccountAndPassword(@Param("account") String account, @Param("password") String password);

    @Select("select AdminId as adminId, AdminName as adminName, AdminAccount as adminAccount, password from admin where AdminAccount = #{account} and password = #{password} limit 1")
    Admin findAdminByAccountAndPassword(@Param("account") String account, @Param("password") String password);
}
