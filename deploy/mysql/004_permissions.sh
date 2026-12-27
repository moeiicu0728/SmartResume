#!/bin/bash
# 仅在官方镜像初始化空卷时运行。业务账号不需要 DDL、授权或管理权限。
if [[ ! "$MYSQL_DATABASE" =~ ^[a-z][a-z0-9_]{0,62}$ || ! "$MYSQL_USER" =~ ^[a-z][a-z0-9_]{0,31}$ ]]; then
    echo '数据库名和用户请使用小写英文、数字和下划线' >&2
    exit 1
fi
MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot <<SQL
REVOKE ALL PRIVILEGES, GRANT OPTION FROM '$MYSQL_USER'@'%';
GRANT SELECT, INSERT, UPDATE, DELETE ON \`${MYSQL_DATABASE//_/\\_}\`.* TO '$MYSQL_USER'@'%';
SQL
