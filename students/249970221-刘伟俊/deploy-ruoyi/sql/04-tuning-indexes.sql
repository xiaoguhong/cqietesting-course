-- RuoYi-Cloud 业务库索引优化脚本（幂等，可重复执行）
-- 依据慢查询与 EXPLAIN 全表扫描结果补充高频过滤/关联列索引

DELIMITER $$

DROP PROCEDURE IF EXISTS ry_tune_add_index $$
CREATE PROCEDURE ry_tune_add_index(
  IN p_db VARCHAR(64),
  IN p_table VARCHAR(64),
  IN p_index VARCHAR(64),
  IN p_cols VARCHAR(255)
)
BEGIN
  DECLARE v_exists INT DEFAULT 0;
  SELECT COUNT(*) INTO v_exists
  FROM information_schema.STATISTICS
  WHERE TABLE_SCHEMA = p_db AND TABLE_NAME = p_table AND INDEX_NAME = p_index;
  IF v_exists = 0 THEN
    SET @ddl = CONCAT('CREATE INDEX `', p_index, '` ON `', p_db, '`.`', p_table, '` (', p_cols, ')');
    PREPARE stmt FROM @ddl;
    EXECUTE stmt;
    DEALLOCATE PREPARE stmt;
  END IF;
END $$

DELIMITER ;

-- 登录与用户管理：按用户名、手机号、部门、状态过滤
CALL ry_tune_add_index('ry-cloud', 'sys_user', 'idx_user_name', 'user_name');
CALL ry_tune_add_index('ry-cloud', 'sys_user', 'idx_user_phone', 'phonenumber');
CALL ry_tune_add_index('ry-cloud', 'sys_user', 'idx_user_dept', 'dept_id');
CALL ry_tune_add_index('ry-cloud', 'sys_user', 'idx_user_status', 'status');

-- 字典与参数：按类型 / config_key 精确查询
CALL ry_tune_add_index('ry-cloud', 'sys_dict_data', 'idx_dict_type_label', 'dict_type,dict_label');
CALL ry_tune_add_index('ry-cloud', 'sys_config', 'idx_config_key', 'config_key');

-- 菜单树与公告、定时任务日志
CALL ry_tune_add_index('ry-cloud', 'sys_menu', 'idx_menu_parent', 'parent_id');
CALL ry_tune_add_index('ry-cloud', 'sys_notice', 'idx_notice_type_time', 'notice_type,create_time');
CALL ry_tune_add_index('ry-cloud', 'sys_job_log', 'idx_job_name_time', 'job_name,create_time');

-- 登录日志与操作日志：按用户 / IP / 时间范围检索
CALL ry_tune_add_index('ry-cloud', 'sys_logininfor', 'idx_login_user_time', 'user_name,access_time');
CALL ry_tune_add_index('ry-cloud', 'sys_logininfor', 'idx_login_ip_time', 'ipaddr,access_time');
CALL ry_tune_add_index('ry-cloud', 'sys_oper_log', 'idx_oper_name_time', 'oper_name,oper_time');
CALL ry_tune_add_index('ry-cloud', 'sys_oper_log', 'idx_oper_title_time', 'title,oper_time');

-- 反向关联查询
CALL ry_tune_add_index('ry-cloud', 'sys_role_menu', 'idx_role_menu_menu', 'menu_id');
CALL ry_tune_add_index('ry-cloud', 'sys_user_role', 'idx_user_role_role', 'role_id');

DROP PROCEDURE IF EXISTS ry_tune_add_index;
ANALYZE TABLE `ry-cloud`.sys_user, `ry-cloud`.sys_dict_data, `ry-cloud`.sys_config,
  `ry-cloud`.sys_menu, `ry-cloud`.sys_notice, `ry-cloud`.sys_job_log,
  `ry-cloud`.sys_logininfor, `ry-cloud`.sys_oper_log;
