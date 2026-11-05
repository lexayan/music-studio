-- Миграция существующей базы: личный кабинет клиента и онлайн-запись.
-- Новая база получает то же самое сразу из schema.sql.

ALTER TABLE users DROP CONSTRAINT users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
    CHECK (role IN ('admin', 'manager', 'engineer', 'client'));
ALTER TABLE users ADD COLUMN client_id integer UNIQUE REFERENCES clients (id) ON DELETE CASCADE;
ALTER TABLE users ADD CONSTRAINT user_client_link CHECK ((role = 'client') = (client_id IS NOT NULL));

ALTER TABLE bookings ADD COLUMN source varchar(10) NOT NULL DEFAULT 'staff'
    CHECK (source IN ('staff', 'client'));

DROP VIEW v_bookings;
CREATE VIEW v_bookings AS
SELECT b.*,
       json_build_object('id', c.id, 'full_name', c.full_name, 'stage_name', c.stage_name) AS client,
       json_build_object('id', r.id, 'name', r.name) AS room,
       CASE WHEN e.id IS NULL THEN NULL ELSE json_build_object('id', e.id, 'full_name', e.full_name) END AS engineer,
       CASE WHEN s.id IS NULL THEN NULL ELSE json_build_object('id', s.id, 'name', s.name) END AS service,
       CASE WHEN p.id IS NULL THEN NULL ELSE json_build_object('id', p.id, 'title', p.title) END AS project
  FROM bookings b
  JOIN clients c ON c.id = b.client_id
  JOIN rooms r ON r.id = b.room_id
  LEFT JOIN engineers e ON e.id = b.engineer_id
  LEFT JOIN services s ON s.id = b.service_id
  LEFT JOIN projects p ON p.id = b.project_id;

-- Клиент с логином личного кабинета.
CREATE VIEW v_clients AS
SELECT c.*, u.username AS portal_login
  FROM clients c
  LEFT JOIN users u ON u.client_id = c.id;
