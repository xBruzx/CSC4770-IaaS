CREATE TABLE `environments` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL
    `enpoint_cluster` VARCHAR(255) NOT NULL, 
    status VARCHAR(255) NOT NULL,
    `time_created` DATETIME NOT NULL,
    `time_updated` DATETIME NOT NULL
) ;

CREATE TABLE `deployments` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `environment_id`
    `artifact_version`
    `status`
    `triggered_by`
    `started_at`
    `finished_at`
    
);