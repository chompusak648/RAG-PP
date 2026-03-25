-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================
-- Vector store table for RAG document chunks
-- ============================================================
CREATE TABLE IF NOT EXISTS doc_chunks (
    chunk_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_id      TEXT NOT NULL,
    chunk_index INT NOT NULL,
    content     TEXT NOT NULL,
    metadata    JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding   vector(768) NOT NULL
);

-- HNSW index for fast cosine similarity search
CREATE INDEX IF NOT EXISTS idx_doc_chunks_embedding
    ON doc_chunks USING hnsw (embedding vector_cosine_ops);

-- ============================================================
-- Sales database tables for SQL RAG demos
-- ============================================================
CREATE TABLE IF NOT EXISTS customers (
    customer_id   SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    email         TEXT,
    region        TEXT,
    created_at    TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS products (
    product_id    SERIAL PRIMARY KEY,
    name          TEXT NOT NULL,
    category      TEXT,
    price         NUMERIC(10,2) NOT NULL,
    stock         INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    order_id      SERIAL PRIMARY KEY,
    customer_id   INT REFERENCES customers(customer_id),
    order_date    DATE NOT NULL DEFAULT CURRENT_DATE,
    total_amount  NUMERIC(12,2) NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id       SERIAL PRIMARY KEY,
    order_id      INT REFERENCES orders(order_id),
    product_id    INT REFERENCES products(product_id),
    quantity      INT NOT NULL,
    unit_price    NUMERIC(10,2) NOT NULL,
    line_total    NUMERIC(12,2) GENERATED ALWAYS AS (quantity * unit_price) STORED
);

-- ============================================================
-- Computer Engineering (CE) tables
-- ============================================================
CREATE TABLE IF NOT EXISTS ce_teachers (
    teacher_id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    advisory_room TEXT,
    email TEXT
);

-- สร้างตารางนักศึกษา
CREATE TABLE IF NOT EXISTS ce_students (
    student_id SERIAL PRIMARY KEY,
    room TEXT NOT NULL,
    sequence INT,
    student_code TEXT UNIQUE,
    name TEXT NOT NULL,
    gender TEXT,
    status TEXT
);

-- เพิ่มข้อมูลนักศึกษา
INSERT INTO ce_students (room, sequence, student_code, name, gender, status) VALUES
('CE6541', 1, '651540005001-0', 'นายปัณณวิชญ์ โคตรบรรเทา', 'ชาย', 'กำลังศึกษา'),
('CE6541', 3, '651540005004-4', 'นางสาวกิตติภรณ์ คำนาดี', 'หญิง', 'กำลังศึกษา'),
('CE6541', 4, '651540005006-9', 'นายกอบลาภ แก้ววงษา', 'ชาย', 'กำลังศึกษา'),
('CE6641', 4, '661540005009-1', 'นางสาวสลินทิพย์ จันทะวงษ์', 'หญิง', 'กำลังศึกษา'),
('CE6641', 5, '661540005010-9', 'นางสาวสโรชา จันทะวงษ์', 'หญิง', 'กำลังศึกษา'),
('CE6641', 6, '661540005012-5', 'นายพชร ม่วงมูลตรี', 'ชาย', 'กำลังศึกษา'),
('CE6741', 11, '671540005019-8', 'นางสาวภัทรประภา วงศ์เมืองกลาง', 'หญิง', 'กำลังศึกษา'),
('CE6741', 12, '671540005020-6', 'นางสาวกาญจนสุดา โยธพล', 'หญิง', 'กำลังศึกษา'),
('CE6841', 1, '681540005001-4', 'นายทรงยศ กองชา', 'ชาย', 'กำลังศึกษา'),
('CE6841', 14, '681540005017-0', 'นางสาวธันยารัตน์ บุญรอด', 'หญิง', 'กำลังศึกษา');
-- (หมายเหตุ: ผมย่อข้อมูลให้สั้นลงเพื่อความรวดเร็ว คุณสามารถเอาข้อมูลเต็มๆ จากไฟล์ seed.sql มาใส่ได้เลยครับ แค่ให้ชัวร์ว่ามีคำว่า 'ชาย'/'หญิง' แทรกอยู่)