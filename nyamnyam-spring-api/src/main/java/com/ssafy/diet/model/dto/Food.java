package com.ssafy.diet.model.dto;

import io.swagger.v3.oas.annotations.media.Schema;

/** 기존 JSON 음식 데이터. referenceAmountAssumed=true는 기준 중량을 100g으로 가정한 데이터입니다. */
public class Food {
    @Schema(example = "1")
    private Long foodId;
    @Schema(example = "국밥_돼지머리")
    private String name;
    @Schema(example = "100")
    private Double referenceAmountG;
    @Schema(example = "137")
    private Double calories;
    @Schema(example = "6.7")
    private Double protein;
    @Schema(example = "15.94")
    private Double carbs;
    @Schema(example = "5.16")
    private Double fat;
    @Schema(example = "true")
    private Boolean referenceAmountAssumed;

    public Food() {
    }

    public Long getFoodId() {
        return foodId;
    }

    public void setFoodId(Long foodId) {
        this.foodId = foodId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Double getReferenceAmountG() {
        return referenceAmountG;
    }

    public void setReferenceAmountG(Double referenceAmountG) {
        this.referenceAmountG = referenceAmountG;
    }

    public Double getCalories() {
        return calories;
    }

    public void setCalories(Double calories) {
        this.calories = calories;
    }

    public Double getProtein() {
        return protein;
    }

    public void setProtein(Double protein) {
        this.protein = protein;
    }

    public Double getCarbs() {
        return carbs;
    }

    public void setCarbs(Double carbs) {
        this.carbs = carbs;
    }

    public Double getFat() {
        return fat;
    }

    public void setFat(Double fat) {
        this.fat = fat;
    }

    public Boolean getReferenceAmountAssumed() {
        return referenceAmountAssumed;
    }

    public void setReferenceAmountAssumed(Boolean referenceAmountAssumed) {
        this.referenceAmountAssumed = referenceAmountAssumed;
    }
}
