package com.ssafy.diet.model.dao;

import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import com.ssafy.diet.model.dto.*;

/** MyBatis가 구현체를 만들어 주며, 같은 메서드 이름의 XML SQL과 연결됩니다. */
@Mapper
public interface DietDao {
    List<Diet> list(String userId);
    Diet select(@Param("id") long id, @Param("userId") String userId);
    List<DietFood> foods(long id);
    int insert(Diet diet);
    int update(Diet diet);
    int delete(@Param("id") long id, @Param("userId") String userId);
    int deleteFoods(long id);
    int insertFood(@Param("id") long id, @Param("food") DietFood food);
}
