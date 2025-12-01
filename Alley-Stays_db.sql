ALTER TABLE bookings
ADD COLUMN payment_status ENUM('pending','paid') DEFAULT 'pending',
ADD COLUMN payment_method VARCHAR(50) DEFAULT NULL,
ADD COLUMN amount DECIMAL(10,2) DEFAULT 0,
ADD COLUMN transaction_id VARCHAR(255) DEFAULT NULL;









