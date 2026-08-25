-- LawCloud Database Initialization
-- Executed on first MySQL container startup
-- Note: The database and user are already created via MYSQL_* env vars in docker-compose.yml

USE lawcloud;

-- Ensure utf8mb4 character set
ALTER DATABASE lawcloud CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
