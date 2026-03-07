package com.springboot.service;

import com.springboot.pojo.LoginRequest;
import com.springboot.pojo.LoginUserVO;
import com.springboot.pojo.RegisterRequest;

public interface UserService {
    LoginUserVO login(LoginRequest loginRequest);

    String register(RegisterRequest registerRequest);
}
