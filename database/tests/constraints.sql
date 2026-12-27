-- 仅限独立测试库。需要 CREATE ROUTINE 权限。测试行将回滚，自增编号会前进。
SET NAMES utf8mb4;
DELIMITER $$
CREATE PROCEDURE verify_baseline_v1()
BEGIN
    DECLARE uid1, uid2, rid1, vid1, run1 BIGINT UNSIGNED;
    DECLARE caught INT DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;
    IF (SELECT COUNT(*) FROM matching_policies WHERE active=1 AND skill_weight=40
        AND project_weight=25 AND experience_weight=15 AND education_weight=10 AND major_weight=10) <> 1
        THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='评分基线缺失'; END IF;
    START TRANSACTION;
    INSERT INTO users(email,password_hash,display_name) VALUES (CONCAT(UUID(),'@example.invalid'),UUID(),'甲');
    SET uid1=LAST_INSERT_ID();
    INSERT INTO users(email,password_hash,display_name) VALUES (CONCAT(UUID(),'@example.invalid'),UUID(),'乙');
    SET uid2=LAST_INSERT_ID();
    INSERT INTO resumes(user_id,title) VALUES(uid1,'约束测试');
    SET rid1=LAST_INSERT_ID();
    INSERT INTO resume_versions(user_id,resume_id,version_no,source,content) VALUES(uid1,rid1,1,'EDIT',JSON_OBJECT());
    SET vid1=LAST_INSERT_ID();
    INSERT INTO agent_runs(user_id,version_id,request_key,request_hash,trace_id,task_type,input_snapshot)
        VALUES(uid1,vid1,UUID(),REPEAT('a',64),UUID(),'DIAGNOSIS',JSON_OBJECT());
    SET run1=LAST_INSERT_ID();

    BEGIN
        DECLARE CONTINUE HANDLER FOR 1452 SET caught=caught+1;
        INSERT INTO resume_versions(user_id,resume_id,version_no,source,content) VALUES(uid2,rid1,2,'EDIT',JSON_OBJECT());
        INSERT INTO agent_runs(user_id,version_id,request_key,request_hash,trace_id,task_type,input_snapshot)
            VALUES(uid2,vid1,UUID(),REPEAT('b',64),UUID(),'DIAGNOSIS',JSON_OBJECT());
        INSERT INTO analysis_reports(user_id,run_id,report_type,details) VALUES(uid2,run1,'DIAGNOSIS',JSON_OBJECT());
    END;
    IF caught<>3 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='跨用户约束缺失'; END IF;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 1062 SET caught=caught+1;
        INSERT INTO resume_versions(user_id,resume_id,version_no,source,content) VALUES(uid1,rid1,1,'EDIT',JSON_OBJECT());
        INSERT INTO matching_policies(version,skill_weight,project_weight,experience_weight,education_weight,major_weight,active)
            VALUES(2,40,25,15,10,10,TRUE);
    END;
    IF caught<>5 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='唯一性约束缺失'; END IF;
    BEGIN
        DECLARE CONTINUE HANDLER FOR 3819 SET caught=caught+1;
        INSERT INTO matching_policies(version,skill_weight,project_weight,experience_weight,education_weight,major_weight)
            VALUES(3,40,25,15,10,11);
        INSERT INTO matching_policies(version,skill_weight,project_weight,experience_weight,education_weight,major_weight)
            VALUES(4,-1,66,15,10,10);
        INSERT INTO jobs(visibility,title,description) VALUES('PRIVATE','缺少所有者','测试');
        INSERT INTO analysis_reports(user_id,run_id,report_type,total_score,details)
            VALUES(uid1,run1,'DIAGNOSIS',101,JSON_OBJECT());
    END;
    IF caught<>9 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='检查约束缺失'; END IF;
    ROLLBACK;
    SELECT caught AS rejected_invalid_writes, 'PASS' AS result;
END$$
DELIMITER ;
CALL verify_baseline_v1();
DROP PROCEDURE verify_baseline_v1;
