-- =============================================================================
-- Seed data for testing AI-based ticket assignment (feature 004)
-- Target DB: ticket_management   |   MySQL 8, root, no password
-- No code changes — pure data.
--
-- What this creates:
--   * "Support" team (the ONLY team name the AI assignment scans)
--   * 4 active Support members, each with a distinct skill profile
--   * 4 categories with needs_approval = 0 (so new tickets go straight
--     to OPEN and the AI assignment task fires on create)
--
-- Idempotent: every INSERT is guarded by NOT EXISTS, safe to re-run.
--
-- IMPORTANT: tickets must be created through the API/UI (/tickets/new) —
-- the AI task is a background task triggered by ticket create/approve.
-- Tickets inserted via raw SQL will NOT be AI-assigned.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Support team (name must be exactly "Support" — matched case-insensitively)
-- -----------------------------------------------------------------------------
INSERT INTO teams (name, description, is_active)
SELECT 'Support', 'First-line support team handled by AI ticket assignment', 1
WHERE NOT EXISTS (SELECT 1 FROM teams WHERE name = 'Support');

SET @support_team_id = (SELECT id FROM teams WHERE name = 'Support' LIMIT 1);

-- -----------------------------------------------------------------------------
-- 2. Four Support employees (password for ALL of them: Welcome@123)
--    Role must be team_member or team_leader — super_admin is never a candidate.
-- -----------------------------------------------------------------------------
INSERT INTO users (full_name, email, password_hash, role, team_id, is_active)
SELECT 'Priya Sharma', 'priya.sharma@ticket.local',
       '$argon2id$v=19$m=65536,t=3,p=4$gEoemLsVQ8AA/3uL5FOD/Q$u345Yl9kI+C9wRF0riBTErO2tjzFhPlHRr4IT9b+LMA',
       'team_member', @support_team_id, 1
WHERE NOT EXISTS (SELECT 1 FROM users WHERE email = 'priya.sharma@ticket.local');

INSERT INTO users (full_name, email, password_hash, role, team_id, is_active)
SELECT 'Rahul Verma', 'rahul.verma@ticket.local',
       '$argon2id$v=19$m=65536,t=3,p=4$gEoemLsVQ8AA/3uL5FOD/Q$u345Yl9kI+C9wRF0riBTErO2tjzFhPlHRr4IT9b+LMA',
       'team_member', @support_team_id, 1
WHERE NOT EXISTS (SELECT 1 FROM users WHERE email = 'rahul.verma@ticket.local');

INSERT INTO users (full_name, email, password_hash, role, team_id, is_active)
SELECT 'Aisha Khan', 'aisha.khan@ticket.local',
       '$argon2id$v=19$m=65536,t=3,p=4$gEoemLsVQ8AA/3uL5FOD/Q$u345Yl9kI+C9wRF0riBTErO2tjzFhPlHRr4IT9b+LMA',
       'team_member', @support_team_id, 1
WHERE NOT EXISTS (SELECT 1 FROM users WHERE email = 'aisha.khan@ticket.local');

INSERT INTO users (full_name, email, password_hash, role, team_id, is_active)
SELECT 'Dev Patel', 'dev.patel@ticket.local',
       '$argon2id$v=19$m=65536,t=3,p=4$gEoemLsVQ8AA/3uL5FOD/Q$u345Yl9kI+C9wRF0riBTErO2tjzFhPlHRr4IT9b+LMA',
       'team_leader', @support_team_id, 1
WHERE NOT EXISTS (SELECT 1 FROM users WHERE email = 'dev.patel@ticket.local');

-- -----------------------------------------------------------------------------
-- 3. Skill profiles (REQUIRED — a member without a profile is invisible to AI)
--    Skills are the strongest signal the model sees; keep them distinct.
-- -----------------------------------------------------------------------------
SET @priya_id = (SELECT id FROM users WHERE email = 'priya.sharma@ticket.local');
SET @rahul_id = (SELECT id FROM users WHERE email = 'rahul.verma@ticket.local');
SET @aisha_id = (SELECT id FROM users WHERE email = 'aisha.khan@ticket.local');
SET @dev_id   = (SELECT id FROM users WHERE email = 'dev.patel@ticket.local');

INSERT INTO skill_profiles (user_id, skills, years_experience, bio)
SELECT @priya_id,
       '["networking", "vpn", "firewall", "dns", "tcp-ip", "wifi"]', 6,
       'Network support specialist. Handles VPN connection failures, firewall '
       'rules, DNS resolution problems, Wi-Fi dropouts and office connectivity issues.'
WHERE NOT EXISTS (SELECT 1 FROM skill_profiles WHERE user_id = @priya_id);

INSERT INTO skill_profiles (user_id, skills, years_experience, bio)
SELECT @rahul_id,
       '["python", "rest-api", "sql", "database", "bug-fixing", "backend"]', 4,
       'Backend developer on support rotation. Debugs REST API errors, SQL '
       'query failures, database locks, and application bugs with stack traces.'
WHERE NOT EXISTS (SELECT 1 FROM skill_profiles WHERE user_id = @rahul_id);

INSERT INTO skill_profiles (user_id, skills, years_experience, bio)
SELECT @aisha_id,
       '["windows", "macos", "hardware", "printer", "laptop-setup", "desktop-support"]', 8,
       'Desktop and hardware support expert. Fixes laptop boot failures, '
       'printer and scanner problems, OS installs (Windows/macOS) and peripherals.'
WHERE NOT EXISTS (SELECT 1 FROM skill_profiles WHERE user_id = @aisha_id);

INSERT INTO skill_profiles (user_id, skills, years_experience, bio)
SELECT @dev_id,
       '["billing", "accounts", "invoices", "refunds", "crm", "escalation-handling"]', 9,
       'Support team lead for billing and customer accounts. Handles invoice '
       'corrections, refund disputes, subscription and payment issues, and escalations.'
WHERE NOT EXISTS (SELECT 1 FROM skill_profiles WHERE user_id = @dev_id);

-- -----------------------------------------------------------------------------
-- 4. Categories with needs_approval = 0
--    (no-approval categories => ticket is OPEN immediately => AI task fires
--    on create. Keep at least one needs_approval = 1 category around if you
--    also want to test the approval-then-AI path.)
-- -----------------------------------------------------------------------------
INSERT INTO categories (name, description, needs_approval, is_active)
SELECT 'Network Issues', 'VPN, firewall, DNS, Wi-Fi and connectivity problems', 0, 1
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Network Issues');

INSERT INTO categories (name, description, needs_approval, is_active)
SELECT 'Software Bugs', 'Application errors, REST API failures, database issues', 0, 1
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Software Bugs');

INSERT INTO categories (name, description, needs_approval, is_active)
SELECT 'Hardware & Devices', 'Laptops, printers, peripherals, OS setup', 0, 1
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Hardware & Devices');

INSERT INTO categories (name, description, needs_approval, is_active)
SELECT 'Billing & Accounts', 'Invoices, refunds, payments, subscription disputes', 0, 1
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Billing & Accounts');

-- -----------------------------------------------------------------------------
-- Verify
-- -----------------------------------------------------------------------------
SELECT u.id, u.full_name, u.email, u.role, u.is_active, t.name AS team,
       sp.skills, sp.years_experience
FROM users u
JOIN teams t ON t.id = u.team_id
LEFT JOIN skill_profiles sp ON sp.user_id = u.id
WHERE t.name = 'Support'
ORDER BY u.id;

SELECT id, name, needs_approval, is_active FROM categories ORDER BY id;
