SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS categories (
	id INTEGER NOT NULL AUTO_INCREMENT,
	slug VARCHAR(40) NOT NULL,
	name VARCHAR(120) NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (slug)
);

CREATE TABLE IF NOT EXISTS users (
	id INTEGER NOT NULL AUTO_INCREMENT,
	email VARCHAR(200) NOT NULL,
	name VARCHAR(100) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	`role` VARCHAR(12) NOT NULL,
	active BOOL NOT NULL,
	token_version INTEGER NOT NULL,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (email)
);

CREATE TABLE IF NOT EXISTS detections (
	id INTEGER NOT NULL AUTO_INCREMENT,
	user_id INTEGER NOT NULL,
	source VARCHAR(12) NOT NULL,
	filename VARCHAR(255) NOT NULL,
	mode VARCHAR(12) NOT NULL,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_detections_owner_date ON detections (user_id, created_at);

CREATE TABLE IF NOT EXISTS traffic_signs (
	id INTEGER NOT NULL AUTO_INCREMENT,
	category_id INTEGER NOT NULL,
	code VARCHAR(32) NOT NULL,
	yolo_name VARCHAR(48) NOT NULL,
	name VARCHAR(160) NOT NULL,
	meaning TEXT NOT NULL,
	class_id INTEGER,
	active BOOL NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(category_id) REFERENCES categories (id),
	UNIQUE (yolo_name),
	UNIQUE (class_id)
);

CREATE INDEX ix_traffic_signs_category_id ON traffic_signs (category_id);

CREATE INDEX ix_traffic_signs_code ON traffic_signs (code);

CREATE TABLE IF NOT EXISTS traffic_sign_images (
	sign_id INTEGER NOT NULL,
	content MEDIUMBLOB NOT NULL,
	PRIMARY KEY (sign_id),
	FOREIGN KEY(sign_id) REFERENCES traffic_signs (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detection_details (
	id INTEGER NOT NULL AUTO_INCREMENT,
	detection_id INTEGER NOT NULL,
	sign_id INTEGER,
	code VARCHAR(48) NOT NULL,
	name VARCHAR(160) NOT NULL,
	score FLOAT NOT NULL,
	box JSON NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(detection_id) REFERENCES detections (id) ON DELETE CASCADE,
	FOREIGN KEY(sign_id) REFERENCES traffic_signs (id) ON DELETE SET NULL
);

CREATE INDEX ix_detection_details_detection_id ON detection_details (detection_id);
