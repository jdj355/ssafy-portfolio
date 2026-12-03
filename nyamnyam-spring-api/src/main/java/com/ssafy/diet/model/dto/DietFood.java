package com.ssafy.diet.model.dto;

import io.swagger.v3.oas.annotations.media.Schema;


/** 입력: foodId와 amountG. 조회: 음식 이름/영양소가 추가되며 Service에서 섭취량에 맞게 환산합니다. */
public class DietFood {
    @Schema(example = "1")
    private Long foodId;
    private String name;
    private Double referenceAmountG;
    private Boolean referenceAmountAssumed;
    @Schema(example = "100")
    private Double amountG;
    private Double calories;
    private Double protein;
    private Double carbs;
    private Double fat;

    public DietFood() {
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

    public Boolean getReferenceAmountAssumed() {
        return referenceAmountAssumed;
    }

    public void setReferenceAmountAssumed(Boolean referenceAmountAssumed) {
        this.referenceAmountAssumed = referenceAmountAssumed;
    }

    public Double getAmountG() {
        return amountG;
    }

    public void setAmountG(Double amountG) {
        this.amountG = amountG;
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
}
