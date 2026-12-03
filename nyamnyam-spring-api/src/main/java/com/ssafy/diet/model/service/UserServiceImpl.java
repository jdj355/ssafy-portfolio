package com.ssafy.diet.model.service;

import java.util.List;
import com.ssafy.diet.model.dao.UserDao;
import com.ssafy.diet.model.dto.User;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UserServiceImpl implements UserService {
    private final UserDao userDao;

    public UserServiceImpl(UserDao userDao) {
        this.userDao = userDao;
    }

    @Override
    @Transactional
    public void signup(User user) {
        userDao.insert(user);
        for (String disease : user.getDiseaseList()) {
            userDao.insertDisease(user.getUserId(), disease);
        }
    }

    @Override
    public User getUser(String userId) {
        User user = userDao.select(userId);
        if (user != null) {
            user.setDiseaseList(userDao.diseases(userId));
            user.setPassword(null);
        }
        return user;
    }

    @Override
    @Transactional
    public void update(User user) {
        // 비밀번호를 비워 보내면 기존 비밀번호를 유지합니다.
        if (user.getPassword() == null || user.getPassword().isEmpty()) {
            User saved = userDao.select(user.getUserId());
            user.setPassword(saved.getPassword());
        }
        userDao.update(user);
        userDao.deleteDiseases(user.getUserId());
        for (String disease : user.getDiseaseList()) {
            userDao.insertDisease(user.getUserId(), disease);
        }
    }

    @Override
    public void delete(String userId) {
        userDao.delete(userId);
        // DB의 ON DELETE CASCADE가 연결된 식단과 질환도 삭제합니다.
    }

    @Override
    public User login(User input) {
        User saved = userDao.select(input.getUserId());
        if (saved == null || !saved.getPassword().equals(input.getPassword())) {
            return null;
        }
        return getUser(saved.getUserId());
    }

    @Override
    public List<String> getDiseaseNames() {
        return userDao.diseaseOptions();
    }
}
