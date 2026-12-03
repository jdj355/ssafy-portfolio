-- MySQL 8.x / 독립된 학습용 DB. 기존 nyamnyam DB에는 영향을 주지 않습니다.
CREATE DATABASE IF NOT EXISTS nyamnyam_framework CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE nyamnyam_framework;

CREATE TABLE IF NOT EXISTS `user` (
    user_id VARCHAR(20) PRIMARY KEY,
    password VARCHAR(128) NOT NULL,
    name VARCHAR(50) NOT NULL,
    age SMALLINT NOT NULL,
    height DECIMAL(5,2) NOT NULL,
    weight DECIMAL(5,2) NOT NULL,
    smoking CHAR(1) NOT NULL DEFAULT 'N',
    drinking CHAR(1) NOT NULL DEFAULT 'N',
    phone_number VARCHAR(20), email VARCHAR(254), address VARCHAR(255),
    del CHAR(1) NOT NULL DEFAULT 'N',
    reg_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    mod_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS disease (
    disease_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    disease_name VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS diseaseList (
    user_id VARCHAR(20) NOT NULL,
    disease_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (user_id, disease_name),
    FOREIGN KEY (user_id) REFERENCES `user`(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS food (
    food_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    food_name VARCHAR(255) NOT NULL,
    reference_amount_g DECIMAL(10,2) NOT NULL DEFAULT 100,
    reference_amount_assumed BOOLEAN NOT NULL DEFAULT TRUE,
    calories DOUBLE, protein DOUBLE, carbs DOUBLE, fat DOUBLE,
    CHECK (reference_amount_g > 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS diet (
    diet_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(20) NOT NULL,
    diet_date DATE NOT NULL,
    meal_type VARCHAR(10) NOT NULL,
    reg_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    mod_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_diet_user_date (user_id, diet_date),
    FOREIGN KEY (user_id) REFERENCES `user`(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS diet_food (
    diet_food_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    diet_id BIGINT NOT NULL,
    food_id BIGINT NOT NULL,
    amount_g DECIMAL(8,2) NOT NULL,
    UNIQUE KEY uk_diet_food (diet_id, food_id),
    CHECK (amount_g > 0),
    FOREIGN KEY (diet_id) REFERENCES diet(diet_id) ON DELETE CASCADE,
    FOREIGN KEY (food_id) REFERENCES food(food_id)
) ENGINE=InnoDB;

INSERT IGNORE INTO disease (disease_id, disease_name) VALUES
(1, '고혈압'), (2, '당뇨병'), (3, '이상지질혈증'), (4, '비만');
