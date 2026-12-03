package com.ssafy.diet.model.dto;

import java.util.List;
import java.util.ArrayList;
import io.swagger.v3.oas.annotations.media.Schema;

/** 회원 입력/출력에 공통으로 사용하는 DTO. */
public class User {
    @Schema(example = "ssafy01")
    private String userId;
    @Schema(example = "study1234")
    private String password;
    @Schema(example = "김싸피")
    private String name;
    @Schema(example = "25")
    private Integer age;
    @Schema(example = "170")
    private Double height;
    @Schema(example = "65")
    private Double weight;
    @Schema(example = "N")
    private String smoking;
    @Schema(example = "N")
    private String drinking;
    @Schema(example = "[\"고혈압\"]")
    private List<String> diseaseList = new ArrayList<>();
    @Schema(example = "010-1234-5678")
    private String phoneNumber;
    @Schema(example = "study@example.com")
    private String email;
    @Schema(example = "서울")
    private String address;

    public User() {
    }

    public String getUserId() {
        return userId;
    }

    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getPassword() {
        return password;
    }

    public void setPassword(String password) {
        this.password = password;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }

    public Double getHeight() {
        return height;
    }

    public void setHeight(Double height) {
        this.height = height;
    }

    public Double getWeight() {
        return weight;
    }

    public void setWeight(Double weight) {
        this.weight = weight;
    }

    public String getSmoking() {
        return smoking;
    }

    public void setSmoking(String smoking) {
        this.smoking = smoking;
    }

    public String getDrinking() {
        return drinking;
    }

    public void setDrinking(String drinking) {
        this.drinking = drinking;
    }

    public List<String> getDiseaseList() {
        return diseaseList;
    }

    public void setDiseaseList(List<String> diseaseList) {
        this.diseaseList = diseaseList;
    }

    public String getPhoneNumber() {
        return phoneNumber;
    }

    public void setPhoneNumber(String phoneNumber) {
        this.phoneNumber = phoneNumber;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getAddress() {
        return address;
    }

    public void setAddress(String address) {
        this.address = address;
    }
}
