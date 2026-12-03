package com.ssafy.diet.controller;

import java.util.List;
import com.ssafy.diet.model.dto.User;
import com.ssafy.diet.model.service.UserService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
@Tag(name = "회원")
public class UserRestController {
    private final UserService userService;

    public UserRestController(UserService userService) {
        this.userService = userService;
    }

    @PostMapping("/users")
    @Operation(summary = "회원가입")
    public ResponseEntity<User> signup(@RequestBody User user) {
        userService.signup(user);
        return ResponseEntity.status(201).body(userService.getUser(user.getUserId()));
    }

    @PostMapping("/users/login")
    @Operation(summary = "로그인", description = "userId와 password만 입력하세요.")
    public ResponseEntity<User> login(@RequestBody User user, HttpSession session) {
        User loginUser = userService.login(user);
        if (loginUser == null) return ResponseEntity.status(401).build();
        session.setAttribute("loginUserId", loginUser.getUserId());
        return ResponseEntity.ok(loginUser);
    }

    @PostMapping("/users/logout")
    @Operation(summary = "로그아웃")
    public ResponseEntity<Void> logout(HttpSession session) {
        session.invalidate();
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/users/me")
    @Operation(summary = "내 정보 조회")
    public ResponseEntity<User> me(HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        return ResponseEntity.ok(userService.getUser(userId));
    }

    @PutMapping("/users/me")
    @Operation(summary = "내 정보 수정", description = "프로필 전체를 입력하세요. 빈 비밀번호는 유지됩니다.")
    public ResponseEntity<User> update(@RequestBody User user, HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        user.setUserId(userId);
        userService.update(user);
        return ResponseEntity.ok(userService.getUser(userId));
    }

    @DeleteMapping("/users/me")
    @Operation(summary = "회원탈퇴")
    public ResponseEntity<Void> delete(HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        userService.delete(userId);
        session.invalidate();
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/diseases")
    @Operation(summary = "질환 목록")
    public List<String> diseases() {
        return userService.getDiseaseNames();
    }
}
