package com.springboot.service.impl;

import com.springboot.mapper.UserMapper;
import com.springboot.pojo.Admin;
import com.springboot.pojo.LoginRequest;
import com.springboot.pojo.LoginUserVO;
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
}
