package com.ssafy.diet.model.service;

import java.util.List;
import com.ssafy.diet.model.dto.User;

public interface UserService {
    void signup(User user);
    User getUser(String userId);
    void update(User user);
    void delete(String userId);
    User login(User user);
    List<String> getDiseaseNames();
}
