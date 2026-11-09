CREATE TABLE `templates` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `name` VARCHAR(255) NOT NULL,
    `vcpus` INT NOT NULL,
    `memory_mb` INT NOT NULL,
    `disk_gb` INT NOT NULL,
    `base_image` VARCHAR(255) NOT NULL,
    `active` BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE `hosts` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `hostname` VARCHAR(255) NOT NULL UNIQUE,
    `libvirt_uri` VARCHAR(255) NOT NULL,
    `cpus` INT NOT NULL,
    `memory_mb` INT NOT NULL,
    `storage_path` VARCHAR(255),
    `status` ENUM('online', 'offline', 'maintenance') NOT NULL DEFAULT 'online',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE `users` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `username` VARCHAR(64) NOT NULL UNIQUE,
    `password_hash` VARCHAR(255) NOT NULL,
    `is_admin` BOOLEAN NOT NULL DEFAULT FALSE,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP

);

CREATE TABLE `ssh_keys` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `user_id` VARCHAR(36) NOT NULL,
    `label` VARCHAR(64) NOT NULL,
    `public_key` TEXT NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`user_id`) REFERENCES `users`(`id`) ON DELETE CASCADE 
);

CREATE TABLE `vms` (
    `id` VARCHAR(36) NOT NULL PRIMARY KEY,
    `name` VARCHAR(32) NOT NULL,
    `status` ENUM('provisioning', 'running', 'stopped', 'terminating', 'terminated', 'error') NOT NULL,
    `template_id` VARCHAR(32) NOT NULL,
    `host_id` VARCHAR(36) NOT NULL,
    `owner_id` VARCHAR(36) NULL,
    `vcpus` INT NOT NULL,
    `memory_mb` INT NOT NULL,
    `disk_gb` INT NOT NULL,
    `ip_address` VARCHAR(45) NULL,
    `mac_address` VARCHAR(17) NULL,
    `ssh_user` VARCHAR(32) NOT NULL DEFAULT 'ubuntu', 
    `ssh_key_id` VARCHAR(36) NULL,
    `disk_path` VARCHAR(512) NULL,
    `seed_iso_path` VARCHAR(512) NULL,
    `error_message` TEXT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `terminated_at` DATETIME NULL,
    FOREIGN KEY (`template_id`) REFERENCES `templates`(`id`),
    FOREIGN KEY (`host_id`)     REFERENCES `hosts`(`id`),
    FOREIGN KEY (`owner_id`)    REFERENCES `users`(`id`) ON DELETE SET NULL,
    FOREIGN KEY (`ssh_key_id`)  REFERENCES `ssh_keys`(`id`) ON DELETE SET NULL,
    INDEX (`status`)
);

CREATE TABLE `vm_events` (
    `id` BIGINT AUTO_INCREMENT PRIMARY KEY,
    `vm_id` VARCHAR(36) NOT NULL,
    `event` VARCHAR(32) NOT NULL,
    `details` TEXT NULL,
    `user_id` VARCHAR(36) NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (`vm_id`) REFERENCES `vms`(`id`) ON DELETE CASCADE
);

INSERT INTO `templates` (id, name, vcpus, memory_mb, disk_gb, base_image) VALUES
  ('small',  'Ubuntu Server (small)',  1, 1024, 10, 'ubuntu-24.04-server-cloudimg-amd64.img'),
  ('medium', 'Ubuntu Server (medium)', 2, 2048, 20, 'ubuntu-24.04-server-cloudimg-amd64.img');
