-- Create Database if not exists
CREATE DATABASE IF NOT EXISTS attendance_db;
USE attendance_db;

-- Drop tables if they exist to start fresh
DROP TABLE IF EXISTS token_blocklist;
DROP TABLE IF EXISTS otp_tokens;
DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS attendance;
DROP TABLE IF EXISTS timetable;
DROP TABLE IF EXISTS student_subjects;
DROP TABLE IF EXISTS teacher_subjects;
DROP TABLE IF EXISTS subjects;
DROP TABLE IF EXISTS students;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS departments;

-- 1. departments
CREATE TABLE departments (
    dept_id     INT PRIMARY KEY AUTO_INCREMENT,
    name        VARCHAR(100) NOT NULL UNIQUE,
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. users (admin, teacher, student all in one table)
CREATE TABLE users (
    user_id       INT PRIMARY KEY AUTO_INCREMENT,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('admin','teacher','student') NOT NULL,
    dept_id       INT,
    is_active     BOOLEAN DEFAULT TRUE,
    session_version INT NOT NULL DEFAULT 1,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

-- 3. students (extends users for student-specific fields)
CREATE TABLE students (
    student_id  INT PRIMARY KEY AUTO_INCREMENT,
    user_id     INT UNIQUE NOT NULL,
    roll_number VARCHAR(20) UNIQUE NOT NULL,
    semester    INT NOT NULL,
    is_active   BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 4. subjects
CREATE TABLE subjects (
    subject_id   INT PRIMARY KEY AUTO_INCREMENT,
    subject_code VARCHAR(20) UNIQUE NOT NULL,
    subject_name VARCHAR(100) NOT NULL,
    dept_id      INT,
    semester     INT,
    total_weeks  INT DEFAULT 16,
    is_active    BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

-- 5. teacher_subjects (junction table)
CREATE TABLE teacher_subjects (
    id         INT PRIMARY KEY AUTO_INCREMENT,
    teacher_id INT NOT NULL,
    subject_id INT NOT NULL,
    is_active  BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (teacher_id) REFERENCES users(user_id),
    FOREIGN KEY (subject_id) REFERENCES subjects(subject_id),
    UNIQUE KEY unique_teacher_subject (teacher_id, subject_id)
);

-- 6. student_subjects (semester registration junction table)
CREATE TABLE student_subjects (
    id         INT PRIMARY KEY AUTO_INCREMENT,
    student_id INT NOT NULL,
    subject_id INT NOT NULL,
    is_active  BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (subject_id) REFERENCES subjects(subject_id),
    UNIQUE KEY unique_student_subject (student_id, subject_id)
);

-- 7. timetable (links subject to a day/time slot)
CREATE TABLE timetable (
    slot_id     INT PRIMARY KEY AUTO_INCREMENT,
    subject_id  INT NOT NULL,
    day_of_week ENUM('Mon','Tue','Wed','Thu','Fri','Sat') NOT NULL,
    start_time  TIME NOT NULL,
    end_time    TIME NOT NULL,
    is_active   BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (subject_id) REFERENCES subjects(subject_id)
);

-- 8. attendance
CREATE TABLE attendance (
    attendance_id INT PRIMARY KEY AUTO_INCREMENT,
    student_id    INT NOT NULL,
    subject_id    INT NOT NULL,
    slot_id       INT,
    date          DATE NOT NULL,
    status        ENUM('PRESENT','ABSENT','LEAVE') NOT NULL DEFAULT 'ABSENT',
    marked_by     INT NOT NULL,
    marked_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_attendance (student_id, subject_id, date),
    KEY idx_subject_date (subject_id, date),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (subject_id) REFERENCES subjects(subject_id),
    FOREIGN KEY (marked_by)  REFERENCES users(user_id)
);

-- 9. audit_log (immutable)
CREATE TABLE audit_log (
    log_id      INT PRIMARY KEY AUTO_INCREMENT,
    user_id     INT,
    action      VARCHAR(100) NOT NULL,
    table_name  VARCHAR(50),
    record_id   INT,
    old_value   TEXT,
    new_value   TEXT,
    detail      TEXT,
    ip_address  VARCHAR(45),
    timestamp   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    KEY idx_audit_timestamp (timestamp),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 10. otp_tokens (for forgot-password flow)
CREATE TABLE otp_tokens (
    token_id    INT PRIMARY KEY AUTO_INCREMENT,
    user_id     INT NOT NULL,
    otp_code    VARCHAR(10) NOT NULL,
    expires_at  TIMESTAMP NOT NULL,
    used        BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

-- 11. token_blocklist (for JWT logout revocation)
CREATE TABLE IF NOT EXISTS token_blocklist (
    id INT PRIMARY KEY AUTO_INCREMENT,
    jti VARCHAR(36) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_jti (jti)
);

-- Seed Data
-- Password hashes (generated via bcrypt with salt rounds 12 for password 'password123')
-- Hash: $2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW

-- 1. Departments
INSERT INTO departments (dept_id, name) VALUES 
(1, 'Computer Science and Engineering'),
(2, 'Electronics and Communication Engineering');

-- 2. Users (Admin, Teachers, Students)
-- Admin
INSERT INTO users (user_id, name, email, password_hash, role, dept_id) VALUES 
(1, 'System Administrator', 'admin@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'admin', NULL);

-- Teachers
INSERT INTO users (user_id, name, email, password_hash, role, dept_id) VALUES 
(2, 'Dr. Alan Turing', 'alan@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'teacher', 1),
(3, 'Prof. Claude Shannon', 'claude@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'teacher', 2);

-- Students (10 students)
-- CSE Students (dept_id = 1)
INSERT INTO users (user_id, name, email, password_hash, role, dept_id) VALUES 
(4, 'Student One', 's1@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 1),
(5, 'Student Two', 's2@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 1),
(6, 'Student Three', 's3@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 1),
(7, 'Student Four', 's4@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 1),
(8, 'Student Five', 's5@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 1);

-- ECE Students (dept_id = 2)
INSERT INTO users (user_id, name, email, password_hash, role, dept_id) VALUES 
(9, 'Student Six', 's6@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 2),
(10, 'Student Seven', 's7@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 2),
(11, 'Student Eight', 's8@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 2),
(12, 'Student Nine', 's9@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 2),
(13, 'Student Ten', 's10@college.com', '$2b$12$R9h/lIPzMRuG3t5E5Z0J.OOA.xW/5G3aY8nC5mHuxuO8/QxT6R.yW', 'student', 2);

-- 3. Student details (roll number, semester)
INSERT INTO students (student_id, user_id, roll_number, semester) VALUES 
(1, 4, 'CSE2024001', 3),
(2, 5, 'CSE2024002', 3),
(3, 6, 'CSE2024003', 3),
(4, 7, 'CSE2024004', 3),
(5, 8, 'CSE2024005', 3),
(6, 9, 'ECE2024001', 3),
(7, 10, 'ECE2024002', 3),
(8, 11, 'ECE2024003', 3),
(9, 12, 'ECE2024004', 3),
(10, 13, 'ECE2024005', 3);

-- 4. Subjects
-- CSE subjects (dept_id = 1, sem = 3)
INSERT INTO subjects (subject_id, subject_code, subject_name, dept_id, semester, total_weeks) VALUES 
(1, 'CS-301', 'Data Structures', 1, 3, 16),
(2, 'CS-302', 'Computer Organization', 1, 3, 16);

-- ECE subjects (dept_id = 2, sem = 3)
INSERT INTO subjects (subject_id, subject_code, subject_name, dept_id, semester, total_weeks) VALUES 
(3, 'EC-301', 'Analog Electronics', 2, 3, 16),
(4, 'EC-302', 'Signals and Systems', 2, 3, 16);

-- 5. Teacher assignments
INSERT INTO teacher_subjects (teacher_id, subject_id) VALUES 
(2, 1), -- Alan Turing -> Data Structures
(2, 2), -- Alan Turing -> Computer Organization
(3, 3), -- Claude Shannon -> Analog Electronics
(3, 4); -- Claude Shannon -> Signals and Systems

-- 6. Student subject registration (Student registration)
-- CSE Students registered to CS-301 and CS-302
INSERT INTO student_subjects (student_id, subject_id) VALUES 
(1, 1), (1, 2),
(2, 1), (2, 2),
(3, 1), (3, 2),
(4, 1), (4, 2),
(5, 1), (5, 2);

-- ECE Students registered to EC-301 and EC-302
INSERT INTO student_subjects (student_id, subject_id) VALUES 
(6, 3), (6, 4),
(7, 3), (7, 4),
(8, 3), (8, 4),
(9, 3), (9, 4),
(10, 3), (10, 4);

-- 7. Timetable Slots
-- CS-301: Mon 09:00 - 10:00, Wed 09:00 - 10:00 (2 slots/week)
INSERT INTO timetable (subject_id, day_of_week, start_time, end_time) VALUES 
(1, 'Mon', '09:00:00', '10:00:00'),
(1, 'Wed', '09:00:00', '10:00:00');

-- CS-302: Tue 10:00 - 11:00, Thu 10:00 - 11:00 (2 slots/week)
INSERT INTO timetable (subject_id, day_of_week, start_time, end_time) VALUES 
(2, 'Tue', '10:00:00', '11:00:00'),
(2, 'Thu', '10:00:00', '11:00:00');

-- EC-301: Mon 11:00 - 12:00, Wed 11:00 - 12:00 (2 slots/week)
INSERT INTO timetable (subject_id, day_of_week, start_time, end_time) VALUES 
(3, 'Mon', '11:00:00', '12:00:00'),
(3, 'Wed', '11:00:00', '12:00:00');

-- EC-302: Tue 09:00 - 10:00, Fri 09:00 - 10:00 (2 slots/week)
INSERT INTO timetable (subject_id, day_of_week, start_time, end_time) VALUES 
(4, 'Tue', '09:00:00', '10:00:00'),
(4, 'Fri', '09:00:00', '10:00:00');
