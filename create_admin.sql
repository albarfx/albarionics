-- Create admin role
INSERT INTO roles (id, name, display_name, description, permissions, is_system_role, is_active) 
VALUES ('b59b144c-3154-49a3-838e-ed6df54a5ed2', 'admin', 'Administrator', 'System administrator with full access', '["*"]', true, true);

-- Create admin user
INSERT INTO users (id, email, username, password_hash, salt, first_name, last_name, full_name, status, is_active, is_verified, is_superuser, failed_login_attempts, two_factor_enabled) 
VALUES ('4a0a84ff-e7a7-4ff2-9499-f05e14c829a0', 'admin@trading-system.com', 'admin', '$2b$12$LUIpW6VGU8QmK1kfk4n0se4UQhk3XVkY8S0ndHTcFTg/v6iSvPN0q', '65339cbbdc3d1deadcdfa3d262c085f1', 'Admin', 'User', 'Admin User', 'ACTIVE', true, true, true, 0, false);

-- Link admin user to admin role
INSERT INTO user_roles (user_id, role_id) 
VALUES ('4a0a84ff-e7a7-4ff2-9499-f05e14c829a0', 'b59b144c-3154-49a3-838e-ed6df54a5ed2');
