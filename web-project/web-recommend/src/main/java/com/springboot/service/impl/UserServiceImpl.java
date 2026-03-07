package com.springboot.service.impl;

import com.springboot.mapper.UserMapper;
import com.springboot.pojo.Admin;
import com.springboot.pojo.LoginRequest;
import com.springboot.pojo.LoginUserVO;
import com.springboot.pojo.RegisterRequest;
import com.springboot.pojo.User;
import com.springboot.service.UserService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class UserServiceImpl implements UserService {

    @Autowired
    private UserMapper userMapper;

    @Override
    public LoginUserVO login(LoginRequest loginRequest) {
        if ("admin".equals(loginRequest.getRole())) {
            Admin admin = userMapper.findAdminByAccountAndPassword(loginRequest.getAccount(), loginRequest.getPassword());
            if (admin == null) {
                return null;
            }
            return new LoginUserVO(
                    admin.getAdminId(),
                    admin.getAdminName(),
                    admin.getAdminAccount(),
                    "admin",
                    UUID.randomUUID().toString().replace("-", "")
            );
        }

        User user = userMapper.findUserByAccountAndPassword(loginRequest.getAccount(), loginRequest.getPassword());
        if (user == null) {
            return null;
        }
        return new LoginUserVO(
                user.getUserId(),
                user.getUserName(),
                user.getUserAccount(),
                "user",
                UUID.randomUUID().toString().replace("-", "")
        );
    }

    @Override
    public String register(RegisterRequest registerRequest) {
        if ("admin".equals(registerRequest.getRole())) {
            if (userMapper.countAdminByAccount(registerRequest.getAccount()) > 0) {
                return "管理员账号已存在";
            }
            if (userMapper.countAdminByName(registerRequest.getName()) > 0) {
                return "管理员名称已存在";
            }

            Long adminId = userMapper.maxAdminId() + 1;
            Admin admin = new Admin();
            admin.setAdminId(adminId);
            admin.setAdminName(registerRequest.getName());
            admin.setAdminAccount(registerRequest.getAccount());
            admin.setPassword(registerRequest.getPassword());
            userMapper.insertAdmin(admin);
            return null;
        }

        if (userMapper.countUserByAccount(registerRequest.getAccount()) > 0) {
            return "用户账号已存在";
        }
        if (userMapper.countUserByName(registerRequest.getName()) > 0) {
            return "用户名已存在";
        }

        Long userId = userMapper.maxUserId() + 1;
        User user = new User();
        user.setUserId(userId);
        user.setUserName(registerRequest.getName());
        user.setUserAccount(registerRequest.getAccount());
        user.setIntroduction(registerRequest.getIntroduction());
        user.setPassword(registerRequest.getPassword());
        userMapper.insertUser(user);
        return null;
    }
}
