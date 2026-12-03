package com.ssafy.diet.controller;

import java.util.List;
import java.util.Map;
import com.ssafy.diet.model.dto.Diet;
import com.ssafy.diet.model.service.DietService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/diets")
@Tag(name = "식단")
public class DietRestController {
    private final DietService dietService;

    public DietRestController(DietService dietService) {
        this.dietService = dietService;
    }

    @GetMapping
    @Operation(summary = "내 식단 목록")
    public ResponseEntity<List<Diet>> list(HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        return ResponseEntity.ok(dietService.list(userId));
    }

    @GetMapping("/{id}")
    @Operation(summary = "식단 상세")
    public ResponseEntity<Diet> detail(@PathVariable long id, HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        Diet diet = dietService.detail(id, userId);
        if (diet == null) return ResponseEntity.notFound().build();
        return ResponseEntity.ok(diet);
    }

    @PostMapping
    @Operation(summary = "식단 작성", description = "date, type, foods만 입력하세요. 음식에는 foodId, amountG만 필요합니다.")
    public ResponseEntity<Diet> create(@RequestBody Diet diet, HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        diet.setUserId(userId);
        dietService.create(diet);
        return ResponseEntity.status(201).body(dietService.detail(diet.getId(), userId));
    }

    @PutMapping("/{id}")
    @Operation(summary = "식단 수정", description = "날짜, 유형, 음식 목록 전체를 입력하세요.")
    public ResponseEntity<Diet> update(@PathVariable long id, @RequestBody Diet diet, HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        if (dietService.detail(id, userId) == null) return ResponseEntity.notFound().build();
        diet.setId(id);
        diet.setUserId(userId);
        dietService.update(diet);
        return ResponseEntity.ok(dietService.detail(id, userId));
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "식단 삭제")
    public ResponseEntity<Void> delete(@PathVariable long id, HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        if (dietService.detail(id, userId) == null) return ResponseEntity.notFound().build();
        dietService.delete(id, userId);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/{id}/analysis")
    @Operation(summary = "식단 분석")
    public ResponseEntity<Map<String, Object>> analyze(@PathVariable long id, HttpSession session) {
        String userId = (String) session.getAttribute("loginUserId");
        if (userId == null) return ResponseEntity.status(401).build();
        Map<String, Object> result = dietService.analyze(id, userId);
        if (result == null) return ResponseEntity.notFound().build();
        return ResponseEntity.ok(result);
    }
}
