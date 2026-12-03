package com.ssafy.diet.model.service;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import com.ssafy.diet.model.dao.DietDao;
import com.ssafy.diet.model.dao.FoodDao;
import com.ssafy.diet.model.dto.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DietServiceImpl implements DietService {
    private final DietDao dietDao;
    private final FoodDao foodDao;

    public DietServiceImpl(DietDao dietDao, FoodDao foodDao) {
        this.dietDao = dietDao;
        this.foodDao = foodDao;
    }

    @Override
    public List<Diet> list(String userId) {
        List<Diet> diets = dietDao.list(userId);
        for (Diet diet : diets) {
            diet.setFoods(loadFoods(diet.getId()));
        }
        return diets;
    }

    @Override
    public Diet detail(long id, String userId) {
        Diet diet = dietDao.select(id, userId);
        if (diet != null) {
            diet.setFoods(loadFoods(id));
        }
        return diet;
    }

    @Override
    @Transactional
    public void create(Diet diet) {
        dietDao.insert(diet); // 생성된 번호가 diet.id에 들어갑니다.
        for (DietFood food : diet.getFoods()) {
            dietDao.insertFood(diet.getId(), food);
        }
    }

    @Override
    @Transactional
    public void update(Diet diet) {
        dietDao.update(diet);
        dietDao.deleteFoods(diet.getId());
        for (DietFood food : diet.getFoods()) {
            dietDao.insertFood(diet.getId(), food);
        }
    }

    @Override
    public void delete(long id, String userId) {
        dietDao.delete(id, userId);
    }

    @Override
    public List<Food> searchFoods(String keyword) {
        return foodDao.search(keyword);
    }

    @Override
    public Food getFood(long id) {
        return foodDao.select(id);
    }

    // DTO 복사 없이, 조회한 음식 객체의 영양소를 섭취량에 맞춰 바꿉니다.
    private List<DietFood> loadFoods(long id) {
        List<DietFood> foods = dietDao.foods(id);
        for (DietFood food : foods) {
            double ratio = food.getAmountG() / food.getReferenceAmountG();
            if (food.getCalories() != null) food.setCalories(food.getCalories() * ratio);
            if (food.getProtein() != null) food.setProtein(food.getProtein() * ratio);
            if (food.getCarbs() != null) food.setCarbs(food.getCarbs() * ratio);
            if (food.getFat() != null) food.setFat(food.getFat() * ratio);
        }
        return foods;
    }

    @Override
    public Map<String, Object> analyze(long id, String userId) {
        Diet diet = detail(id, userId);
        if (diet == null) return null;

        double calories = 0, carbs = 0, protein = 0, fat = 0;
        boolean complete = true;
        boolean assumed = false;
        for (DietFood food : diet.getFoods()) {
            if (food.getCalories() == null || food.getCarbs() == null
                    || food.getProtein() == null || food.getFat() == null) {
                complete = false;
            }
            if (Boolean.TRUE.equals(food.getReferenceAmountAssumed())) assumed = true;
            if (food.getCalories() != null) calories += food.getCalories();
            if (food.getCarbs() != null) carbs += food.getCarbs();
            if (food.getProtein() != null) protein += food.getProtein();
            if (food.getFat() != null) fat += food.getFat();
        }

        // 탄수화물/단백질은 1g당 4kcal, 지방은 9kcal입니다.
        double energy = carbs * 4 + protein * 4 + fat * 9;
        double carbsRatio = energy > 0 ? round(carbs * 4 / energy * 100) : 0;
        double proteinRatio = energy > 0 ? round(protein * 4 / energy * 100) : 0;
        double fatRatio = energy > 0 ? round(fat * 9 / energy * 100) : 0;
        double difference = Math.abs(carbsRatio - 55)
                + Math.abs(proteinRatio - 20) + Math.abs(fatRatio - 25);
        int score = energy > 0 ? (int) Math.max(0, Math.round(100 - difference)) : 0;

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("totalCalories", round(calories));
        result.put("totalCarbs", round(carbs));
        result.put("totalProtein", round(protein));
        result.put("totalFat", round(fat));
        result.put("complete", complete);
        result.put("carbsRatio", complete ? carbsRatio : null);
        result.put("proteinRatio", complete ? proteinRatio : null);
        result.put("fatRatio", complete ? fatRatio : null);
        result.put("score", complete ? score : null);
        result.put("comment", complete ? "탄55:단20:지25 기준 참고 점수" : "영양 정보가 일부 없어 점수는 계산하지 않습니다.");
        result.put("dataNote", assumed ? "기준 중량을 100g으로 가정한 음식이 포함되어 있습니다." : "DB의 기준 중량으로 계산했습니다.");
        return result;
    }

    private double round(double value) {
        return Math.round(value * 10) / 10.0;
    }
}
