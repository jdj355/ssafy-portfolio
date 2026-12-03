package com.ssafy.diet.model.dao;

import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import com.ssafy.diet.model.dto.*;

/** MyBatis가 구현체를 만들어 주며, 같은 메서드 이름의 XML SQL과 연결됩니다. */
@Mapper
public interface UserDao {
    User select(String userId);
    int insert(User user);
    int update(User user);
    int delete(String userId);
    List<String> diseases(String userId);
    List<String> diseaseOptions();
    int deleteDiseases(String userId);
    int insertDisease(@Param("userId") String userId, @Param("name") String name);
}
