package com.ssafy.diet.model.dao;

import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import com.ssafy.diet.model.dto.*;

/** MyBatis가 구현체를 만들어 주며, 같은 메서드 이름의 XML SQL과 연결됩니다. */
@Mapper
public interface FoodDao {
    Food select(long foodId);
    List<Food> search(String keyword);
}
