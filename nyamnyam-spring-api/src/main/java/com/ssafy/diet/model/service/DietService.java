package com.ssafy.diet.model.service;

import java.util.List;
import java.util.Map;
import com.ssafy.diet.model.dto.*;

public interface DietService {
    List<Diet> list(String userId);
    Diet detail(long id, String userId);
    void create(Diet diet);
    void update(Diet diet);
    void delete(long id, String userId);
    Map<String, Object> analyze(long id, String userId);
    List<Food> searchFoods(String keyword);
    Food getFood(long id);
}
