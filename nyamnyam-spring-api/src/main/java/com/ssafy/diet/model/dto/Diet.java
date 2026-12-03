package com.ssafy.diet.model.dto;

import java.util.List;
import java.util.ArrayList;
import io.swagger.v3.oas.annotations.media.Schema;


/** 식단 입력과 출력에 공통으로 사용하는 DTO. */
public class Diet {
    private List<DietFood> foods = new ArrayList<>();

    private Long id;
    private String userId;
    @Schema(example = "2026-11-13")
    private String date;
    @Schema(example = "점심")
    private String type;

    public Diet() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getDate() {
        return date;
    }

    public void setDate(String date) {
        this.date = date;
    }

    public String getType() {
        return type;
    }

    public void setType(String type) {
        this.type = type;
    }
    public List<DietFood> getFoods() {
        return foods;
    }

    public void setFoods(List<DietFood> foods) {
        this.foods = foods;
    }
}
