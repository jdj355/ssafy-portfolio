package com.ssafy.diet.controller;

import java.util.List;
import com.ssafy.diet.model.dto.Food;
import com.ssafy.diet.model.service.DietService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/foods")
@Tag(name = "음식")
public class FoodRestController {
    private final DietService dietService;

    public FoodRestController(DietService dietService) {
        this.dietService = dietService;
    }

    @GetMapping
    @Operation(summary = "음식 검색", description = "검색어가 없으면 앞의 30건을 보여줍니다.")
    public List<Food> search(@RequestParam(defaultValue = "") String keyword) {
        return dietService.searchFoods(keyword);
    }

    @GetMapping("/{id}")
    @Operation(summary = "음식 상세")
    public Food detail(@PathVariable long id) {
        return dietService.getFood(id);
    }
}
